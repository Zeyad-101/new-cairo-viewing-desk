"""Validate selective backtesting with no provider access."""

import json

import pytest


@pytest.fixture
def sample(monkeypatch, tmp_path):
    from evals import selective_run as runner

    cases = [{"id": "sample", "language": "en", "turns": ["private text", "delete my number"]}]
    labels = {"sample": {"action": "stopped", "turns": [{"fields": {}}, {"fields": {}}]}}
    monkeypatch.setattr(runner, "REPORTS", tmp_path)
    monkeypatch.setattr(runner, "load", lambda _: (cases, labels))
    monkeypatch.setattr(runner, "digest", lambda path: path.name)
    monkeypatch.setenv("MODEL_ID", runner.MODEL)
    monkeypatch.setenv("MODEL_URL", runner.capture.ENDPOINT)
    monkeypatch.setenv("MODEL_API_KEY", "dummy")
    return runner


def test_capture_resume_and_stop_suppression(sample, monkeypatch):
    calls = []

    def fake(text, prior, usage, *, semantic=False):
        calls.append((text, semantic))
        return {"facts": [], "unresolved": True}

    monkeypatch.setattr(sample.extract, "_live", fake)
    sample.main(["capture", "--prompt", "standard"])
    with pytest.raises(SystemExit, match="Incomplete capture"):
        sample.main(["report"])
    for _ in range(2):
        sample.main(["capture", "--workers", "1"])
    assert calls == [("private text", False), ("private text", True)]
    assert len(list((sample.REPORTS / ".captures" / "selective").rglob("*.jsonl"))) == 2


def test_avoided_reviews_are_scored_independently_of_net_reduction(sample):
    names = ("a", "b", "c", "d", "e")
    gold = dict(zip(names, [{"action": a} for a in ("ask", "nurture", "review", "review", "ask")]))
    controls = {k: "review" if k != "e" else "ask" for k in names}
    rows = [dict(id=k, action=a) for k, a in zip(names, ("ask", "ask", "review", "ask", "review"))]
    assert sample.review_outcomes(rows, controls, gold) == {
        "avoided_correct": 1, "avoided_incorrect": 2, "added": 1, "required_review": [1, 2],
    }


def test_charges_secondary_only_for_adaptive(sample, monkeypatch):
    def fake(text, prior, usage, *, semantic=False):
        usage["total_tokens"] = 200 if semantic else 100
        if semantic:
            return {"facts": [], "issues": [], "resolutions": []}
        return {"facts": [], "unresolved": True}

    monkeypatch.setattr(sample.extract, "_live", fake)
    sample.main(["capture"])
    sample.main(["report"])
    raw = (sample.REPORTS / "selective.json").read_text("utf8")
    assert "private" not in raw
    result = json.loads(raw)
    assert result["attempts"] == {"standard": 1, "semantic": 1}
    for mode, metrics in result["metrics"].items():
        expected = {"baseline": (0, 0), "phase19": (2, 300)}.get(mode, (1, 100))
        assert (metrics["calls"], metrics["tokens"]) == expected
    assert result["metrics"]["phase19"]["fallback_tokens"] == 200
    assert result["metrics"]["phase19"]["fallback"] == 1
    assert "Phase 20 hybrid" in sample.render(result)


def test_local_and_context_replies_cost_no_model_calls(sample, monkeypatch):
    cases = [{"id": "local", "language": "en", "turns": ["Fifth Settlement"]},
             {"id": "clarify", "language": "en", "turns": ["2 or 3 bedrooms", "3"]}]
    labels = {
        "local": {"action": "ask", "turns": [{"fields": {"district": "fifth_settlement"}}]},
        "clarify": {"action": "ask", "turns": [{"fields": {}}, {"fields": {"bedrooms": 3}}]},
    }
    monkeypatch.setattr(sample, "load", lambda _: (cases, labels))

    def fake(text, prior, usage, *, semantic=False):
        usage["total_tokens"] = 300
        return {"facts": [], "issues": [], "resolutions": []} if semantic else {
            "facts": [], "unresolved": True}

    monkeypatch.setattr(sample.extract, "_live", fake)
    sample.main(["capture"])
    sample.main(["report"])
    report = json.loads((sample.REPORTS / "selective.json").read_text("utf8"))
    assert report["metrics"]["live"]["calls"] == 3
    metrics = report["metrics"]["hybrid"]
    assert metrics["calls"] == metrics["tokens"] == metrics["requests"] == 0
    assert metrics["clarifications"] == 1 and metrics["clarified"] == [1, 1]
    assert metrics["routes"] == [2, 2]


def test_selective_corpus_is_independent():
    from desk.match import load_units
    from desk.route import decide
    from evals.dataset import _check_overlap, load
    from evals.selective_run import DATA, ROOT

    earlier = ("", "challenge", "recovery", "dialogue", "qualification", "generalization",
               "transfer", "risk", "clarification", "reasoning", "semantic", "adaptive")
    combined = {case["id"]: case for name in earlier for case in load(ROOT / "evals" / name)[0]}
    cases, gold = load(DATA)
    combined.update({case["id"]: case for case in cases})
    assert len(cases) == 60 and len(combined) == 1020
    _check_overlap(combined)
    units = list(load_units(ROOT / "data/units.json").values())
    for label in gold.values():
        if label["action"] not in {"review", "stopped"}:
            assert decide(label["turns"][-1]["fields"], units)["action"] == label["action"]


def test_published_selective_scores():
    """Verify both the reported scores and exact membership of avoided-review cohorts."""
    from desk import calibration
    from evals import selective_run as runner
    from evals.dataset import _CHECKS
    from evals.run import ACTIONS

    cases, gold = runner.load(runner.DATA)
    record = json.loads((runner.REPORTS / "selective.json").read_text("utf8"))
    assert record["model"] == runner.MODEL
    assert record["versions"] == {
        "code": "ecb511c21c23af3ffe7e3d33ab8c59ccae9adf8e7a25e92f63e95375cacb7244",
        "data/calibration.json": runner.digest(calibration.ARTIFACT),
        **json.loads((runner.DATA / "hashes.json").read_text("utf8")),
        **{f"prompts/{p.name}": runner.digest(p) for p in runner.PROMPTS.values()},
    }
    eligible = set(runner.capture.prefixes(cases, legacy_stop=False))
    assert record["prefixes"] == len(eligible)
    assert record["attempts"].keys() == runner.PROMPTS.keys()
    assert all(len(eligible) <= n <= 4 * len(eligible) for n in record["attempts"].values())
    results = record["results"]
    assert results.keys() == runner.NAMES.keys() == record["metrics"].keys()
    assert runner.common_review(results, gold) == record["common_review"]
    prior = {r["id"] for r in results["phase17"] if r["action"] == "review"}
    required = {k for k, v in gold.items() if v["action"] == "review"}
    keys = {"action", "fields", "question", "contextual", "clarification", "incomplete",
            "elapsed_ms", "tokens", "error", "provider_response", "provider_requested", "grounded"}
    extras = {"primary_band", "primary_confidence", "primary_fields", "fallback", "fallback_used",
              "fallback_tokens"}
    for mode, rows in results.items():
        metrics = runner.summarize(cases, gold, rows)
        turns = [t for r in rows for t in r["turns"]]
        held = {r["id"] for r in rows if r["action"] == "review"}
        correct = {r["id"] for r in rows if r["action"] == gold[r["id"]]["action"]}
        metrics.update(
            avoided_correct=len((prior - held) & correct),
            avoided_incorrect=len((prior - held) - correct),
            added=len(held - prior), required_review=[len(held & required), len(required)],
            grounded=sum(t["grounded"] for t in turns), clarified=runner.clarified(rows, gold),
            clarifications=sum(t["clarification"] for t in turns if t["action"] == "ask"),
            calls=sum(t["provider_requested"] + t.get("fallback", False) for t in turns),
        )
        if mode == "baseline":
            assert not metrics["requests"]
            metrics["tokens"] = 0
        if mode == "phase19":
            for key in ("fallback", "fallback_used"):
                metrics[key] = sum(t[key] for t in turns)
            costs = [t["fallback_tokens"] for t in turns if t["fallback"]]
            metrics["fallback_tokens"] = None if None in costs else sum(costs)
        assert metrics == record["metrics"][mode]
        requested = set()
        for case, row, strict in zip(cases, rows, results["live"], strict=True):
            assert row.keys() == {"id", "action", "turns"}
            assert row["id"] == case["id"] and row["action"] == row["turns"][-1]["action"]
            assert len(row["turns"]) == len(case["turns"])
            for i, turn in enumerate(row["turns"], 1):
                assert turn.keys() == (keys | extras if mode == "phase19" else keys)
                assert turn["action"] in ACTIONS and turn["error"] in (*runner.ERRORS, "extraction rejected")
                assert turn["question"] is None or turn["question"] in _CHECKS
                assert all(_CHECKS[k](v) for k, v in turn["fields"].items())
                if turn["provider_requested"]:
                    requested.add(tuple(case["turns"][:i]))
                    standard = strict["turns"][i-1]
                    assert turn["provider_response"] == standard["provider_response"]
                    costs = (standard["tokens"], turn.get("fallback_tokens", 0))
                    assert turn["tokens"] == (None if None in costs else sum(costs))
                elif mode == "hybrid":
                    assert not turn["provider_response"] and turn["tokens"] in (0, None)
                if mode == "phase19":
                    assert not turn["fallback_used"] or turn["fallback"]
                    assert not turn["fallback"] or turn["provider_requested"]
                    assert all(_CHECKS[k](v) for k, v in turn["primary_fields"].items())
        assert requested <= eligible
        if mode == "live":
            assert requested == eligible
    assert (runner.REPORTS / "selective.md").read_text("utf8") == runner.render(record)
