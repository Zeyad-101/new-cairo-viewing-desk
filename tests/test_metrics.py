import pytest

from evals.metrics import accuracy, score


def test_abstentions_count():
    assert accuracy(["ready", "ask", "review", "ready"],
                    ["ready", None, "review", "ready"]) == 0.75


def test_exact_agreement():
    assert accuracy([None, 1, False], [10, True, False]) == 0.5
    with pytest.raises(ValueError):
        accuracy(["ready"], [])
    with pytest.raises(ValueError):
        accuracy([None], [None])


def sample():
    cases = [{"id": "a", "language": "ar", "turns": ["x"] * 20}]
    pair = {"installment_max": 300000, "cadence": "quarterly"}
    gold = {"a": {"action": "ready", "turns": [
        {"fields": pair | {"price_max": None, "down_max": 1000000}},
        {"fields": pair}, {"fields": {"installment_max": 50000, "cadence": None}},
        *[{"fields": {}} for _ in range(17)]
    ]}}
    turns = [{"fields": {}, "elapsed_ms": i, "tokens": None, "error": None} for i in range(1, 21)]
    turns[0]["fields"] = pair | {"price_max": 99}
    turns[1]["error"] = "timeout"
    turns[2]["fields"] = {"installment_max": 50000, "cadence": "monthly"}
    return cases, gold, [{"id": "a", "turns": turns, "action": None}]


def test_score_turns_and_conversations_separately():
    result = score(*sample())
    assert result["pairs"] == [1, 2]
    assert result["routes"] == [0, 1]
    assert result["confusion"]["ar"]["ready"]["abstain"] == 1
    assert result["invented"]["price_max"] == 1
    assert result["invented"]["cadence"] == 1
    assert result["timeouts"] == 1
    assert result["median"] == 10.5 and result["p95"] == 19
    assert result["tokens"] is None
    assert "a" in result["failures"]


def test_no_pair_denominator_and_measured_usage():
    cases, gold, rows = sample()
    for item in gold["a"]["turns"]:
        item["fields"] = {}
    for turn in rows[0]["turns"]:
        turn["tokens"] = 5
    assert score(cases, gold, rows)["pairs"] == [0, 0]
    assert score(cases, gold, rows)["tokens"] == 100


def test_incomplete_or_duplicate_predictions_rejected():
    cases, gold, rows = sample()
    for invalid in [[], rows * 2, [rows[0] | {"turns": []}]]:
        with pytest.raises(ValueError):
            score(cases, gold, invalid)
