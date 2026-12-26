"""Verify paired captures and independently rescore public Phase 19 predictions."""

import json

import pytest


@pytest.fixture
def sample(monkeypatch, tmp_path):
    from evals import adaptive_run as runner

    cases = [{"id": "sample", "language": "en", "turns": ["private text", "delete my number"]}]
    labels = {"sample": {"action": "stopped", "turns": [{"fields": {}}, {"fields": {}}]}}
    monkeypatch.setattr(runner, "REPORTS", tmp_path)
    monkeypatch.setattr(runner, "load", lambda _: (cases, labels))
    monkeypatch.setattr(runner, "digest", lambda path: path.name)
    monkeypatch.setenv("MODEL_ID", runner.MODEL)
    monkeypatch.setenv("MODEL_URL", runner.capture.ENDPOINT)
    monkeypatch.setenv("MODEL_API_KEY", "dummy")
    return runner


def test_two_prompt_checkpoints_resume_without_repeating_requests(sample, monkeypatch):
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
    assert len(list((sample.REPORTS / ".captures" / "adaptive").rglob("*.jsonl"))) == 2


def test_confidence_scores_include_only_predicted_primary_turns(sample):
    rows = [{"id": "buyer", "turns": [
        dict(primary_band="complete", primary_confidence=0.8, primary_fields={"bedrooms": 2}),
        dict(primary_band=None, primary_confidence=None, primary_fields={}),
        dict(primary_band="partial", primary_confidence=0.4, primary_fields={"bedrooms": 2}),
        dict(primary_band="partial", primary_confidence=0.4, primary_fields={"price_max": 9000000}),
    ]}]
    fields = [{"bedrooms": 2}, {"bedrooms": 2, "price_max": 10000000},
              {"bedrooms": 2, "price_max": 10000000}, {"bedrooms": 2, "price_max": 8000000}]
    labels = {"buyer": {"turns": [{"fields": item} for item in fields]}}
    result = sample.calibration_scores(rows, labels, constant=0.5)
    assert result["n"] == 3
    assert result["brier"] == pytest.approx((0.04 + 0.36 + 0.16) / 3)
    assert result["constant_brier"] == pytest.approx(0.25)
    assert result["ece"] == pytest.approx((0.2 + 2 * 0.1) / 3)
    assert result["bands"]["partial"]["hits"] == 1
    empty = sample.calibration_scores([], {}, constant=0.5)
    assert empty["n"] == 0 and empty["brier"] is empty["ece"] is None


def test_public_report_hides_raw_provider_text(sample, monkeypatch):
    def fake(text, prior, usage, *, semantic=False):
        usage["total_tokens"] = 109 if not semantic else 203
        return {"unexpected": "private response"}

    monkeypatch.setattr(sample.extract, "_live", fake)
    sample.main(["capture"])
    sample.main(["report"])
    raw = (sample.REPORTS / "adaptive.json").read_text("utf8")
    record = json.loads(raw)
    assert "private" not in raw
    assert record["attempts"] == {"standard": 1, "semantic": 1}
    assert record["metrics"]["phase18"]["tokens"] == 203
    assert record["metrics"]["phase17"]["tokens"] == 109
    assert "Phase 19 hybrid" in sample.render(record)


def test_two_calls_on_one_turn_charge_both_even_if_fallback_rejected(sample, monkeypatch):
    def fake(text, prior, usage, *, semantic=False):
        usage["total_tokens"] = 109 if not semantic else 203
        if semantic:
            return {"facts": [], "issues": [], "resolutions": []}
        return {"facts": [], "unresolved": True}

    monkeypatch.setattr(sample.extract, "_live", fake)
    sample.main(["capture"])
    sample.main(["report"])
    record = json.loads((sample.REPORTS / "adaptive.json").read_text("utf8"))
    metrics = record["metrics"]["hybrid"]
    assert metrics["requests"] == metrics["fallback"] == 1
    assert metrics["fallback_used"] == 0
    assert metrics["tokens"] == 312
    assert metrics["fallback_tokens"] == 203


def test_adaptive_corpus_is_independent():
    from desk.match import load_units
    from desk.route import decide
    from evals.adaptive_run import DATA, ROOT
    from evals.dataset import _check_overlap, load

    earlier = ("", "challenge", "recovery", "dialogue", "qualification", "generalization",
               "transfer", "risk", "clarification", "reasoning", "semantic")
    combined = {case["id"]: case for name in earlier for case in load(ROOT / "evals" / name)[0]}
    cases, gold = load(DATA)
    combined.update({case["id"]: case for case in cases})
    assert len(cases) == 60 and len(combined) == 960
    _check_overlap(combined)
    units = list(load_units(ROOT / "data/units.json").values())
    for label in gold.values():
        if label["action"] not in {"review", "stopped"}:
            assert decide(label["turns"][-1]["fields"], units)["action"] == label["action"]


def test_published_adaptive_scores():
    """Reproduce release metrics without the model, raw replies, or credentials."""
    from desk import calibration
    from evals import adaptive_run as runner
    from evals.dataset import _CHECKS
    from evals.run import ACTIONS

    cases, gold = runner.load(runner.DATA)
    record = json.loads((runner.REPORTS / "adaptive.json").read_text("utf8"))
    assert record["model"] == runner.MODEL
    assert record["versions"] == {
        "code": "0eb7d827b8e38c1278e90677a9954fae982c0546854787be937c752e52f63517",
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
    assert runner.calibration_scores(results["hybrid"], gold, calibration.base_rate()) == record["calibration"]
    keys = {"action", "fields", "question", "contextual", "clarification", "incomplete",
            "elapsed_ms", "tokens", "error", "provider_response", "provider_requested", "grounded"}
    extras = {"primary_band", "primary_confidence", "primary_fields", "fallback", "fallback_used",
              "fallback_tokens"}
    for mode, rows in results.items():
        metrics = runner.summarize(cases, gold, rows)
        metrics["clarified"] = runner.clarified(rows, gold)
        turns = [t for r in rows for t in r["turns"]]
        metrics["grounded"] = sum(t["grounded"] for t in turns)
        if mode == "baseline":
            assert not metrics["requests"]
            metrics["tokens"] = 0
        if mode == "hybrid":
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
                assert turn.keys() == (keys | extras if mode == "hybrid" else keys)
                assert turn["action"] in ACTIONS and turn["error"] in (*runner.ERRORS, "extraction rejected")
                assert turn["question"] is None or turn["question"] in _CHECKS
                assert all(_CHECKS[k](v) for k, v in turn["fields"].items())
                if turn["provider_requested"]:
                    requested.add(tuple(case["turns"][:i]))
                    standard = strict["turns"][i - 1]
                    if mode == "phase17":
                        assert turn["provider_response"] == standard["provider_response"]
                        assert turn["tokens"] == standard["tokens"]
                    elif mode == "hybrid":
                        costs = (standard["tokens"], turn["fallback_tokens"])
                        assert turn["tokens"] == (None if None in costs else sum(costs))
                if mode == "hybrid":
                    if turn["primary_band"] is not None:
                        assert turn["provider_requested"]
                        assert turn["primary_confidence"] == calibration.confidence(turn["primary_band"])
                        assert all(_CHECKS[k](v) for k, v in turn["primary_fields"].items())
                    else:
                        assert turn["primary_confidence"] is None and not turn["primary_fields"]
                    assert not turn["fallback_used"] or turn["fallback"]
                    if turn["fallback"]:
                        assert turn["primary_band"] is not None
                        assert turn["fallback_tokens"] is None or turn["fallback_tokens"] >= 0
                    else:
                        assert turn["fallback_tokens"] == 0
        assert requested <= eligible
        if mode == "live":
            assert requested == eligible
    assert (runner.REPORTS / "adaptive.md").read_text("utf8") == runner.render(record)
