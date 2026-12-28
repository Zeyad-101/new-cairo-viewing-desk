"""Check shared proposal replay, recovery cohorts and public scores offline."""

import json

import pytest


def test_accepts_small_cohort_quotas_for_stateful(tmp_path):
    from evals.dataset import load
    from evals.run import ROOT

    target = tmp_path / "stateful"
    target.mkdir()
    for name in ("cases.jsonl", "gold.jsonl", "hashes.json"):
        (target / name).write_bytes((ROOT / "evals/selective" / name).read_bytes())
    assert len(load(target)[0]) == 60


@pytest.fixture
def sample(monkeypatch, tmp_path):
    from evals import stateful_run as runner

    cases = [{"id": "sample", "language": "en", "turns": ["private text", "delete my number"]}]
    labels = {"sample": {"action": "stopped", "turns": [{"fields": {}}, {"fields": {}}]}}
    monkeypatch.setattr(runner, "REPORTS", tmp_path)
    monkeypatch.setattr(runner, "load", lambda _: (cases, labels))
    monkeypatch.setattr(runner, "digest", lambda path: path.name)
    monkeypatch.setenv("MODEL_ID", runner.MODEL)
    monkeypatch.setenv("MODEL_URL", runner.capture.ENDPOINT)
    monkeypatch.setenv("MODEL_API_KEY", "dummy")
    return runner


def test_one_capture_resumes_without_sending_opt_out(sample, monkeypatch):
    calls = []

    def fake(text, prior, usage):
        calls.append((text, prior))
        usage["total_tokens"] = 170
        return {"facts": [], "unresolved": True}

    monkeypatch.setattr(sample.extract, "_live", fake)
    with pytest.raises(SystemExit, match="Incomplete capture"):
        sample.main(["report"])
    for _ in range(2):
        sample.main(["capture", "--workers", "1"])
    assert calls == [("private text", [])]
    assert len(list((sample.REPORTS / ".captures" / "stateful").rglob("*.jsonl"))) == 1


def test_partial_report_excludes_entire_unfinished_case(sample, monkeypatch):
    cases, gold = sample.load(None)
    cases.append({"id": "unfinished", "language": "ar", "turns": ["first", "second"]})
    completed = {("private text",): {"attempts": 1, "error": None},
                 ("first",): {"attempts": 1, "error": None}}
    monkeypatch.setattr(sample.capture, "checkpoints", lambda *a, **k: (range(3), completed))
    with pytest.raises(SystemExit, match="Incomplete capture"):
        sample.main(["report"])
    seen = []
    monkeypatch.setattr(sample, "write_report", lambda *a, **k: seen.append((a, k)))
    sample.main(["report", "--complete-only"])
    assert seen == [(([cases[0]], gold, {("private text",): completed[("private text",)]}),
                     {"population": 2})]


def test_replaying_redacted_scores_shares_one_standard_capture(sample, monkeypatch):
    def fake(text, prior, usage):
        usage["total_tokens"] = 170
        return {"facts": [], "unresolved": True}

    monkeypatch.setattr(sample.extract, "_live", fake)
    sample.main(["capture"])
    sample.main(["report"])
    raw = (sample.REPORTS / "stateful.json").read_text("utf8")
    assert "private" not in raw
    record = json.loads(raw)
    assert record["attempts"] == record["prefixes"] == 1
    assert set(record["metrics"]) == {"baseline", "live", "phase17", "phase20", "hybrid"}
    for mode, metrics in record["metrics"].items():
        assert (metrics["calls"], metrics["tokens"]) == ((0, 0) if mode == "baseline" else (1, 170))
        assert metrics["opt_out_recall"] == [1, 1]
    assert "Phase 21 hybrid" in sample.render(record)


def test_stateful_replay_can_resolve_an_interrupted_question_locally(sample, monkeypatch):
    texts = ["Not sure about my budget", "Two bedrooms", "Budget 10m"]
    cases = [{"id": "one", "language": "en", "turns": texts}]
    gold = {"one": {"action": "ask", "turns": [
        {"fields": {}}, {"fields": {"bedrooms": 2}},
        {"fields": {"bedrooms": 2, "price_max": 10000000}},
    ]}}
    monkeypatch.setattr(sample, "load", lambda _: (cases, gold))

    def fake(text, prior, usage):
        usage["total_tokens"] = 100
        return {"facts": [], "unresolved": True}

    monkeypatch.setattr(sample.extract, "_live", fake)
    sample.main(["capture"])
    sample.main(["report"])
    metrics = json.loads((sample.REPORTS / "stateful.json").read_text("utf8"))["metrics"]
    assert metrics["live"]["calls"] == 3
    assert metrics["phase20"]["reviews"] == 1
    assert metrics["hybrid"]["calls"] == metrics["hybrid"]["tokens"] == 0
    assert metrics["hybrid"]["exits"] == {"correct": 1, "incorrect": 0, "held": 0}
    assert metrics["hybrid"]["vs_phase20"]["avoided_correct"] == 1


def test_exits_count_each_conversation_once_even_after_late_or_repeated_review(sample):
    labels = ["ask", "ready", "review", "ask", "stopped", "nurture"]
    actions = [
        ["ask", "review", "review", "ask"],  # late, repeated hold resolved
        ["review", "nurture"],                # wrong final action
        ["review", "ready"],                  # bypassed required review
        ["review", "ask", "review"],          # back in review
        ["review", "stopped"],                # suppression, not recovery
        ["ask", "nurture"],                   # never reviewed
    ]
    rows = [{"id": i, "action": trace[-1], "turns": [{"action": a} for a in trace]}
            for i, trace in enumerate(actions)]
    gold = {i: {"action": action} for i, action in enumerate(labels)}
    assert sample.exits(rows, gold) == {"correct": 1, "incorrect": 2, "held": 1}


def test_stateful_corpus_is_independent():
    from desk.match import load_units
    from desk.route import decide
    from evals.dataset import _check_overlap, load
    from evals.stateful_run import DATA, ROOT

    earlier = ("", "challenge", "recovery", "dialogue", "qualification", "generalization",
               "transfer", "risk", "clarification", "reasoning", "semantic", "adaptive", "selective")
    combined = {case["id"]: case for name in earlier for case in load(ROOT / "evals" / name)[0]}
    cases, gold = load(DATA)
    combined.update({case["id"]: case for case in cases})
    assert len(cases) == 60 and len(combined) == 1080
    _check_overlap(combined)
    units = list(load_units(ROOT / "data/units.json").values())
    for label in gold.values():
        if label["action"] not in {"review", "stopped"}:
            assert decide(label["turns"][-1]["fields"], units)["action"] == label["action"]


def test_published_stateful_scores():
    """Recompute metrics, paired review cohorts and retry bounds from public artifacts."""
    from evals import stateful_run as runner
    from evals.dataset import _CHECKS
    from evals.run import ACTIONS

    cases, gold = runner.load(runner.DATA)
    record = json.loads((runner.REPORTS / "stateful.json").read_text("utf8"))
    assert record["population"] == len(cases) == 60
    included = {r["id"] for r in record["results"]["live"]}
    cases = [case for case in cases if case["id"] in included]
    gold = {c["id"]: gold[c["id"]] for c in cases}
    assert len(cases) == len(included) and len(cases) in (32, 60)
    assert record["model"] == runner.MODEL
    assert record["versions"] == {
        "code": "1af67e7a3c97ac586f51f1c4812ee15fc5d77d05ead48be316f7abeca19f8f4a",
        **json.loads((runner.DATA / "hashes.json").read_text("utf8")),
        "prompts/qualify.txt": runner.digest(runner.ROOT / "prompts/qualify.txt"),
    }
    eligible = set(runner.capture.prefixes(cases, legacy_stop=False))
    assert record["prefixes"] == len(eligible)
    assert len(eligible) <= record["attempts"] <= 4 * len(eligible)
    results = record["results"]
    assert results.keys() == runner.NAMES.keys() == record["metrics"].keys()
    assert runner.common_review(results, gold) == record["common_review"]
    required = {k for k, v in gold.items() if v["action"] == "review"}
    keys = {"action", "fields", "question", "contextual", "clarification", "incomplete",
            "elapsed_ms", "tokens", "error", "provider_response", "provider_requested", "grounded"}
    for mode, rows in results.items():
        metrics = runner.summarize(cases, gold, rows)
        turns = [t for r in rows for t in r["turns"]]
        held = {r["id"] for r in rows if r["action"] == "review"}
        correct = {r["id"] for r in rows if r["action"] == gold[r["id"]]["action"]}
        earlier = {r["id"] for r in rows if gold[r["id"]]["action"] != "stopped"
                   and "review" in [t["action"] for t in r["turns"][:-1]]}
        metrics.update(
            exits={"correct": len((earlier - held) & correct), "incorrect": len(earlier - held - correct),
                   "held": len(earlier & held)},
            grounded=sum(t["grounded"] for t in turns), clarified=runner.clarified(rows, gold),
            clarifications=sum(t["clarification"] for t in turns if t["action"] == "ask"),
            calls=sum(t["provider_requested"] for t in turns),
        )
        for control in ("phase17", "phase20"):
            prior = {r["id"] for r in results[control] if r["action"] == "review"}
            comparison = {
                "avoided_correct": len((prior - held) & correct),
                "avoided_incorrect": len(prior - held - correct),
                "added": len(held - prior), "required_review": [len(held & required), len(required)],
            }
            if control == "phase17":
                metrics.update(comparison)
            else:
                metrics["vs_phase20"] = comparison
        if mode == "baseline":
            assert not metrics["requests"]
            metrics["tokens"] = 0
        assert metrics == record["metrics"][mode]
        requested = set()
        for case, row, strict in zip(cases, rows, results["live"], strict=True):
            assert row.keys() == {"id", "action", "turns"}
            assert row["id"] == case["id"] and row["action"] == row["turns"][-1]["action"]
            assert len(row["turns"]) == len(case["turns"])
            for i, turn in enumerate(row["turns"], 1):
                assert turn.keys() == keys
                assert turn["action"] in ACTIONS and turn["error"] in (*runner.ERRORS, "extraction rejected")
                assert turn["question"] is None or turn["question"] in _CHECKS
                assert all(_CHECKS[k](v) for k, v in turn["fields"].items())
                if turn["provider_requested"]:
                    requested.add(tuple(case["turns"][:i]))
                    standard = strict["turns"][i-1]
                    assert turn["provider_response"] == standard["provider_response"]
                    assert turn["tokens"] == standard["tokens"]
                elif mode == "hybrid":
                    assert not turn["provider_response"] and turn["tokens"] in (0, None)
        assert requested <= eligible
        if mode == "live":
            assert requested == eligible
    assert (runner.REPORTS / "stateful.md").read_text("utf8") == runner.render(record)
