"""Release checks on the public paired decisions without access to provider replies."""

import csv
import json

from evals.fieldwise_run import EGYPTIAN, REPORTS, load
from evals.run import ACTIONS


def _results(stem):
    return json.loads((REPORTS / f"{stem}.json").read_text("utf8"))["results"]


def _check_decision(row, label):
    if label["action"] in {"review", "stopped"}:
        assert row["action"] == label["action"], row["id"]
    if row["action"] == "ready":
        assert label["action"] == "ready", row["id"]
        assert row["turns"][-1]["fields"] == label["turns"][-1]["fields"], row["id"]


def test_payment_replay_recovers_both_buyers_without_losing_other_correct_decisions():
    _, gold = load(EGYPTIAN)
    original = _results("egyptian")
    replay = _results("egyptian_payment_replay")
    for mode in ("baseline", "live"):
        # Offline replay measures local processing time again.
        for results in (original, replay):
            for row in results[mode]:
                for turn in row["turns"]:
                    turn.pop("elapsed_ms")
        assert original[mode] == replay[mode]
    recovered = set()
    for old, new in zip(original["hybrid"], replay["hybrid"], strict=True):
        assert old["id"] == new["id"]
        label = gold[new["id"]]
        _check_decision(new, label)
        if old["action"] == label["action"]:
            assert new["action"] == label["action"], new["id"]
        elif new["action"] == "ready":
            recovered.add(new["id"])
    assert recovered == {"egyptian-001", "egyptian-006"}


def test_payment_holdout_pairs_every_buyer_and_checks_each_promotion():
    from evals.fieldwise_run import PAYMENT

    cases, gold = load(PAYMENT)
    results = _results("payment")
    with (REPORTS / "payment_actions.csv").open(encoding="utf8") as source:
        pairs = list(csv.DictReader(source))
    assert len(pairs) == 60
    for case, pair, row in zip(cases, pairs, results["hybrid"], strict=True):
        assert pair["id"] == row["id"] == case["id"]
        assert pair["2d797b7"] in ACTIONS
        assert pair["expected"] == gold[row["id"]]["action"]
        assert pair["current"] == row["action"]
        _check_decision(row, gold[row["id"]])
