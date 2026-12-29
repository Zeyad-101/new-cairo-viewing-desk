"""Reconstruct the release comparison using only the published synthetic records."""

import csv
import json

import pytest

from evals.fieldwise_run import REPORTS, load
from evals.run import ACTIONS, ROOT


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


@pytest.mark.parametrize("source,revision", [
    ("payment", "meaning"), ("meaning", "intent"), ("intent", "followup"),
])
def test_replay_recovers_buyers_with_unchanged_controls(source, revision):
    _, gold = load(ROOT / "evals" / source)
    old, new = _rows(source), _rows(f"{source}_{revision}_replay")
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


@pytest.mark.parametrize("dataset,previous", [
    ("meaning", "02b9610"), ("intent", "9b7b7b5"), ("followup", "0c2c3dd"),
])
def test_every_fresh_decision_is_paired_and_ready_profiles_are_supported(dataset, previous):
    cases, gold = load(ROOT / "evals" / dataset)
    results = _rows(dataset)
    with (REPORTS / f"{dataset}_actions.csv").open(encoding="utf8") as file:
        comparisons = list(csv.DictReader(file))
    assert len(comparisons) == 100
    for i, (case, pair) in enumerate(zip(cases, comparisons, strict=True)):
        key = case["id"]
        assert pair["id"] == key and pair["expected"] == gold[key]["action"]
        assert pair[previous] in ACTIONS
        for column, mode in (("baseline", "baseline"), ("live", "live"),
                             ("phase21", "phase21"), ("current", "hybrid")):
            row = results[mode][i]
            assert row["id"] == key and pair[column] == row["action"]
        _check_promotion(results["hybrid"][i], gold[key])
        for turn, label in zip(results["hybrid"][i]["turns"], gold[key]["turns"], strict=True):
            for field, value in turn["fields"].items():
                assert label["fields"][field] == value, (key, field)


def test_ai_led_ready_decisions_have_an_affordable_listing():
    """Independently check whole-pound limits on every ready turn."""
    units = json.loads((ROOT / "data/units.json").read_text("utf8"))
    for stem in ("meaning_intent_replay", "intent", "intent_followup_replay", "followup"):
        for row in _rows(stem)["hybrid"]:
            for turn in row["turns"]:
                if turn["action"] != "ready":
                    continue
                buyer = turn["fields"]
                assert any(
                    unit["available"] and unit["fees"] == unit["balloon"] == 0
                    and unit["schedule"] == "equal" and unit["periods"] > 0
                    and all(unit[k] == buyer[k] for k in ("district", "bedrooms", "cadence"))
                    and unit["handover"] <= buyer["handover_by"]
                    and unit["price"] <= buyer["price_max"] and unit["down"] <= buyer["down_max"]
                    and (unit["price"] - unit["down"]) % unit["periods"] == 0
                    and unit["price"] - unit["down"] <= buyer["installment_max"] * unit["periods"]
                    for unit in units
                ), row["id"]


def test_followup_turns_distinguish_review_exits_from_questions():
    """A review avoided on the first turn cannot count as a recovered hold."""
    cases, gold = load(ROOT / "evals/followup")
    predictions = _rows("followup")["hybrid"]
    with (REPORTS / "followup_actions.csv").open(encoding="utf8") as file:
        pairs = list(csv.DictReader(file))
    with (REPORTS / "followup_turns.csv").open(encoding="utf8") as file:
        turns = list(csv.DictReader(file))
    assert len(turns) == sum(len(c["turns"]) for c in cases)
    offset = 0
    for case, pair, prediction in zip(cases, pairs, predictions, strict=True):
        history = turns[offset:offset + len(case["turns"])]
        offset += len(history)
        for i, (row, current) in enumerate(zip(history, prediction["turns"], strict=True), 1):
            assert row["id"] == case["id"] and int(row["turn"]) == i
            assert row["old_action"] in ACTIONS
            assert row["old_clarification"] in {"True", "False"}
            assert row["current_action"] == current["action"]
            assert row["current_question"] == (current["question"] or "")
            assert row["current_clarification"] == str(current["clarification"])
        assert history[-1]["old_action"] == pair["0c2c3dd"]
        if any(t["current_action"] == "review" for t in history[:-1]):
            assert prediction["action"] in ("review", gold[case["id"]]["action"]), case["id"]
