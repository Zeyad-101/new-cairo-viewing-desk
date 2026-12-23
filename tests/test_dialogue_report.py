"""Offline checks for the published qualification comparison."""

import json

from desk.match import load_units
from desk.route import decide
from evals.capture import is_stop_request, prefixes
from evals.compare import _predict_case
from evals.dataset import _check_overlap, load
from evals.dialogue_run import DATA, NAMES, REPORTS, ROOT, render, summarize


def test_dialogue_set_is_independent():
    cases, gold = load(DATA)
    previous = [row for folder in ("", "challenge", "recovery")
                for row in load(ROOT / "evals" / folder)[0]]
    all_cases = {row["id"]: row for row in previous + cases}
    assert len(cases) == 120 and len(all_cases) == 480
    _check_overlap(all_cases)
    for case in cases:
        assert any(map(is_stop_request, case["turns"])) == (gold[case["id"]]["action"] == "stopped")
    units = list(load_units(ROOT / "data/units.json").values())
    for label in gold.values():
        if label["action"] not in {"review", "stopped"}:
            assert decide(label["turns"][-1]["fields"], units)["action"] == label["action"]


def test_published_dialogue_comparison():
    cases, gold = load(DATA)
    record = json.loads((REPORTS / "dialogue.json").read_text("utf8"))
    # Frozen Phase 12 release before the qualification changes.
    assert record["versions"] == {"code": "ea76ebf72a8ff84562d8c28da1bdc11635b13ac6435627169f812de7edd31a24",
                                  **json.loads((DATA / "hashes.json").read_text("utf8"))}
    if record.get("excluded"):
        assert record["captured"] < record["required"] == len(set(prefixes(cases, legacy_stop=False)))
        assert record["full_rules"]["routes"] == summarize(cases, gold, [
            _predict_case(c, "baseline", {}, False) for c in cases
        ])["routes"]
        assert set(record["excluded"]) < gold.keys()
        cases = [c for c in cases if c["id"] not in record["excluded"]]
        gold = {c["id"]: gold[c["id"]] for c in cases}
        assert record["prefixes"] <= record["captured"]
    assert record["prefixes"] == len(set(prefixes(cases, legacy_stop=False)))
    assert set(record["results"]) == set(record["metrics"]) == set(NAMES)
    assert record["metrics"]["live"]["responses"] > 0
    for mode, rows in record["results"].items():
        assert [r["id"] for r in rows] == [c["id"] for c in cases]
        metrics = summarize(cases, gold, rows)
        if mode == "baseline":
            metrics["tokens"] = 0
        assert metrics == record["metrics"][mode]
        for row, live in zip(rows, record["results"]["live"], strict=True):
            assert row["action"] == row["turns"][-1]["action"]
            for i, (a, b) in enumerate(zip(row["turns"], live["turns"], strict=True)):
                assert (a["question"] is not None) == (a["action"] == "ask")
                if a["contextual"]:
                    assert mode == "hybrid" and i and row["turns"][i-1]["question"]
                    assert not a["provider_requested"]
                if a["provider_requested"]:
                    assert b["provider_requested"] and a["tokens"] == b["tokens"]
                    assert a["provider_response"] == b["provider_response"]
    assert (REPORTS / "dialogue.md").read_text("utf8") == render(record)
