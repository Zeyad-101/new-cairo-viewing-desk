"""Recompute the public Phase 13 scores without credentials or private captures."""

import json

from desk.match import load_units
from desk.route import decide
from evals.capture import prefixes
from evals.dataset import _check_overlap, load
from evals.dialogue_run import (
    QUALIFICATION, REPORTS, ROOT, common_review, qualification_names, render, summarize,
    followup, single_model_scores,
)
from evals.grouped import plan


def test_frozen_qualification_corpus():
    cases, gold = load(QUALIFICATION)
    earlier = [c for folder in ("", "challenge", "recovery", "dialogue")
               for c in load(ROOT / "evals" / folder)[0]]
    combined = {c["id"]: c for c in earlier + cases}
    assert len(combined) == 540 and len(cases) == 60
    _check_overlap(combined)
    units = list(load_units(ROOT / "data/units.json").values())
    for label in gold.values():
        if label["action"] not in {"review", "stopped"}:
            assert decide(label["turns"][-1]["fields"], units)["action"] == label["action"]


def test_published_qualification_results():
    cases, gold = load(QUALIFICATION)
    record = json.loads((REPORTS / "qualification.json").read_text("utf8"))
    assert record["versions"] == {
        "code": "acf0d59f1ecda96fba5b03a7f0ccf94368e1bc0fe9539d4411debec8c285cb6a",
        **json.loads((QUALIFICATION / "hashes.json").read_text("utf8")),
    }
    assert not record.get("excluded")
    assert record["prefixes"] == record["grouped"]["histories"] == len(
        set(prefixes(cases, legacy_stop=False))
    )
    assert record["grouped"]["groups"] == 8
    assert record["retries"] == record["grouped"]["attempts"] - 8
    results = record["results"]
    _, groups, _ = plan(record["grouped"]["models"][0], original=record["grouped"].get("original_layout"))
    if "followup" in record:
        assert record["followup"] == followup(cases, gold, results)
    for case, row in zip(cases, results["live"], strict=True):
        for i, turn in enumerate(row["turns"], 1):
            if turn["provider_requested"]:
                assert tuple(case["turns"][:i]) in groups[turn["group"] - 1]
    assert record["single_model"] == single_model_scores(results, gold, record["grouped"]["models"])
    assert results.keys() == record["metrics"].keys() == qualification_names().keys()
    assert record["common_review"] == common_review(results, gold)
    assert record["metrics"]["live"]["responses"] == record["prefixes"]
    for mode, rows in results.items():
        assert [row["id"] for row in rows] == [case["id"] for case in cases]
        metrics = summarize(cases, gold, rows)
        if mode == "baseline":
            metrics["tokens"] = 0
        assert metrics == record["metrics"][mode]
        for row, live in zip(rows, results["live"], strict=True):
            assert row["action"] == row["turns"][-1]["action"]
            for t, reference in zip(row["turns"], live["turns"], strict=True):
                if t["provider_requested"]:
                    assert t["grouped"] and reference["provider_response"]
                    assert t["tokens"] is None and t["elapsed_ms"] is None
                assert "proposal" not in t and "text" not in t
    assert (REPORTS / "qualification.md").read_text("utf8") == render(record)


def test_original_run_is_preserved_before_development_split():
    cases, gold = load(QUALIFICATION)
    initial = json.loads((REPORTS / "qualification-initial.json").read_text("utf8"))
    assert initial["prefixes"] == 143
    assert initial["metrics"]["hybrid"]["routes"] == [15, 60]
    assert initial["metrics"]["hybrid"]["ready_hits"] == [0, 15]
    for mode, rows in initial["results"].items():
        metrics = summarize(cases, gold, rows)
        if mode == "baseline":
            metrics["tokens"] = 0
        assert metrics == initial["metrics"][mode]
    assert (REPORTS / "qualification-initial.md").read_text("utf8") == render(initial)
