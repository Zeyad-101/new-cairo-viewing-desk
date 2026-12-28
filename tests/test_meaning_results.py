"""Reconstruct the release comparison using only the published synthetic records."""

import csv
import json

from evals.fieldwise_run import PAYMENT, REPORTS, load
from evals.run import ACTIONS


def _rows(stem):
    return json.loads((REPORTS / f"{stem}.json").read_text("utf8"))["results"]


def _check_promotion(row, label):
    if label["action"] in {"review", "stopped"}:
        assert row["action"] == label["action"], row["id"]
    for turn, expected in zip(row["turns"], label["turns"], strict=True):
        if turn["action"] == "ready":
            assert turn["fields"] == expected["fields"], row["id"]
            assert expected["fields"]["wants_visit"] is True
    if row["action"] == "ready":
        assert label["action"] == "ready", row["id"]


def test_payment_replay_recovers_buyers_with_unchanged_controls():
    _, gold = load(PAYMENT)
    old, new = _rows("payment"), _rows("payment_meaning_replay")
    for mode in ("baseline", "live", "phase21"):
        for original, replay in zip(old[mode], new[mode], strict=True):
            assert original["id"] == replay["id"]
            for a, b in zip(original["turns"], replay["turns"], strict=True):
                assert a["fields"] == b["fields"]
                assert a["action"] == b["action"]
    newly_ready = set()
    for a, b in zip(old["hybrid"], new["hybrid"], strict=True):
        assert a["id"] == b["id"]
        _check_promotion(b, gold[b["id"]])
        if a["action"] == "ready":
            assert b["action"] == "ready", b["id"]
        elif a["action"] == "review" and b["action"] == "ready":
            newly_ready.add(b["id"])
    assert newly_ready


def test_every_fresh_decision_is_paired_and_ready_profiles_are_supported():
    from evals.fieldwise_run import MEANING

    cases, gold = load(MEANING)
    results = _rows("meaning")
    with (REPORTS / "meaning_actions.csv").open(encoding="utf8") as file:
        comparisons = list(csv.DictReader(file))
    assert len(comparisons) == 100
    for i, (case, pair) in enumerate(zip(cases, comparisons, strict=True)):
        key = case["id"]
        assert pair["id"] == key and pair["expected"] == gold[key]["action"]
        assert pair["02b9610"] in ACTIONS
        for column, mode in (("baseline", "baseline"), ("live", "live"),
                             ("phase21", "phase21"), ("current", "hybrid")):
            row = results[mode][i]
            assert row["id"] == key and pair[column] == row["action"]
        _check_promotion(results["hybrid"][i], gold[key])
        for turn, label in zip(results["hybrid"][i]["turns"], gold[key]["turns"], strict=True):
            for field, value in turn["fields"].items():
                assert label["fields"][field] == value, (key, field)
