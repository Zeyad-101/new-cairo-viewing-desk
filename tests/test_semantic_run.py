"""Paired prompt capture, offline replay and public score verification."""

import json

import pytest


@pytest.fixture
def sample(monkeypatch, tmp_path):
    from evals import semantic_run as runner

    cases = [{"id": "sample", "language": "en", "turns": ["private buyer", "delete my number"]}]
    gold = {"sample": {"action": "stopped", "turns": [{"fields": {}}, {"fields": {}}]}}
    monkeypatch.setattr(runner, "REPORTS", tmp_path)
    monkeypatch.setattr(runner, "load", lambda _: (cases, gold))
    monkeypatch.setattr(runner, "digest", lambda path: path.name)
    monkeypatch.setenv("MODEL_ID", runner.MODEL)
    monkeypatch.setenv("MODEL_URL", runner.capture.ENDPOINT)
    monkeypatch.setenv("MODEL_API_KEY", "dummy")
    return runner


def test_separate_prompt_caches_resume_without_duplicate_calls(sample, monkeypatch):
    calls = []

    def fake(text, prior, usage, *, semantic=False):
        calls.append((text, semantic))
        return {"facts": [], "unresolved": True}

    monkeypatch.setattr(sample.extract, "_live", fake)
    for _ in range(2):
        sample.main(["capture", "--workers", "1"])
    assert calls == [("private buyer", False), ("private buyer", True)]
    assert len(list(sample.REPORTS.rglob("*.jsonl"))) == 2


def test_no_partial_report(sample):
    with pytest.raises(SystemExit, match="Incomplete capture"):
        sample.main(["report"])


def test_prompt_change_invalidates_only_its_own_capture(sample, monkeypatch):
    cases, _ = sample.load(None)
    before = {k: sample.cache_path(cases, k) for k in sample.PROMPTS}
    monkeypatch.setattr(sample, "digest", lambda p: "new" if p.name == "semantic.txt" else p.name)
    assert sample.cache_path(cases, "standard") == before["standard"]
    assert sample.cache_path(cases, "semantic") != before["semantic"]


def test_distinct_inputs_without_leaking_raw_content(sample, monkeypatch):
    def fake(text, prior, usage, *, semantic=False):
        usage["total_tokens"] = 203 if semantic else 109
        return {"invalid": "private model text"}

    monkeypatch.setattr(sample.extract, "_live", fake)
    sample.main(["capture", "--prompt", "semantic"])
    with pytest.raises(SystemExit, match="Incomplete capture"):
        sample.main(["report"])
    sample.main(["capture", "--prompt", "standard"])
    sample.main(["report"])
    raw = (sample.REPORTS / "semantic.json").read_text("utf8")
    assert "private" not in raw
    record = json.loads(raw)
    assert {k: v["tokens"] for k, v in record["metrics"].items()} == {
        "baseline": 0, "live": 109, "phase17": 109, "hybrid": 203}
    assert record["metrics"]["hybrid"]["opt_out_recall"] == [1, 1]
    assert record["attempts"] == {"standard": 1, "semantic": 1}
    assert "Phase 17 hybrid | Phase 18 hybrid" in sample.render(record)


def test_semantic_corpus_is_independent():
    from desk.match import load_units
    from desk.route import decide
    from evals.dataset import _check_overlap, load
    from evals.semantic_run import DATA, ROOT

    earlier = ("", "challenge", "recovery", "dialogue", "qualification", "generalization",
               "transfer", "risk", "clarification", "reasoning")
    combined = {case["id"]: case for name in earlier for case in load(ROOT / "evals" / name)[0]}
    cases, gold = load(DATA)
    combined.update({c["id"]: c for c in cases})
    assert len(cases) == 60 and len(combined) == 900
    _check_overlap(combined)
    units = list(load_units(ROOT / "data/units.json").values())
    for label in gold.values():
        if label["action"] not in {"review", "stopped"}:
            assert decide(label["turns"][-1]["fields"], units)["action"] == label["action"]


def test_published_semantic_scores():
    """Recompute all metrics from redacted turn predictions without private captures."""
    from evals import semantic_run as runner
    from evals.dataset import _CHECKS
    from evals.run import ACTIONS

    cases, gold = runner.load(runner.DATA)
    record = json.loads((runner.REPORTS / "semantic.json").read_text("utf8"))
    assert record["model"] == runner.MODEL
    assert record["versions"] == {
        "code": "8e48ee202ba0cef3c5ab1dbeb13fb33e63b3122ec60669097d48a33cb9e9e78f",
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
    for mode, rows in results.items():
        metrics = runner.summarize(cases, gold, rows)
        metrics["clarified"] = runner.clarified(rows, gold)
        metrics["grounded"] = sum(t["grounded"] for r in rows for t in r["turns"])
        if mode == "baseline":
            metrics["tokens"] = 0
        assert metrics == record["metrics"][mode]
        requested = set()
        for case, row, strict in zip(cases, rows, results["live"], strict=True):
            assert row.keys() == {"id", "action", "turns"}
            assert row["id"] == case["id"] and row["action"] == row["turns"][-1]["action"]
            assert len(row["turns"]) == len(case["turns"])
            for i, turn in enumerate(row["turns"], 1):
                assert turn.keys() == {
                    "action", "fields", "question", "contextual", "clarification", "incomplete",
                    "elapsed_ms", "tokens", "error", "provider_response", "provider_requested", "grounded",
                }
                assert turn["action"] in ACTIONS and turn["error"] in (*runner.ERRORS, "extraction rejected")
                assert turn["question"] is None or turn["question"] in _CHECKS
                assert all(_CHECKS[k](v) for k, v in turn["fields"].items())
                if turn["provider_requested"]:
                    requested.add(tuple(case["turns"][:i]))
                    if mode == "phase17":
                        for key in ("tokens", "provider_response"):
                            assert turn[key] == strict["turns"][i - 1][key]
                if turn["grounded"]:
                    assert mode in {"phase17", "hybrid"} and turn["provider_response"]
        assert requested <= eligible
        if mode == "baseline":
            assert not requested
        elif mode == "live":
            assert requested == eligible
    assert (runner.REPORTS / "semantic.md").read_text("utf8") == runner.render(record)
