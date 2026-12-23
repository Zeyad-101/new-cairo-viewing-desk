import pytest


def run_case(turns, responses):
    from evals.compare import compare

    cases = [{"id": "buyer", "language": "en", "turns": turns}]
    return compare(cases, {"buyer": {}}, responses)


def test_missing_history_specific_capture_aborts_comparison():
    text = "budget 7.1m"
    response = {"proposal": {"facts": [
        {"field": "price_max", "value": 7100000, "quote": "7.1m"},
    ]}, "error": None, "elapsed_ms": 40, "tokens": 90}
    with pytest.raises(RuntimeError, match="Missing capture"):
        run_case([text, text], {(text,): response})


def test_modes_apply_their_own_validation_to_the_same_capture():
    text = "My budget is 8.5m"
    response = {"proposal": {"facts": [
        {"field": "price_max", "value": 8500000, "quote": "8.5m"},
    ]}, "error": None, "elapsed_ms": 5000, "tokens": 111}
    results = run_case([text], {(text,): response})
    assert results["live"][0]["action"] == "review"
    assert results["hybrid"][0]["turns"][0]["fields"] == {"price_max": 8500000}
    for mode in ("live", "hybrid"):
        turn, = results[mode][0]["turns"]
        assert turn["provider_requested"] and turn["provider_response"]
        assert turn["tokens"] == 111
        assert 5000 <= turn["elapsed_ms"] < 10000


def test_incomplete_capture_is_not_scored_as_a_failed_model_attempt():
    with pytest.raises(RuntimeError, match="Missing capture"):
        run_case(["budget 8m"], {("budget 8m",): {}})


def test_invalid_proposal_still_undergoes_validation_and_rules_run_independently():
    text = "budget 8m"
    response = {"proposal": {"facts": [
        {"field": "price_max", "value": 7100000, "quote": "7.1m"},
    ]}, "error": None, "elapsed_ms": 10000, "tokens": 87}
    results = run_case([text], {(text,): response})
    rules = results["baseline"][0]["turns"][0]
    assert rules["fields"] == {"price_max": 8000000}
    assert not rules["provider_requested"]
    assert rules["elapsed_ms"] < 10000
    live = results["live"][0]
    assert live["action"] == "review"
    turn = live["turns"][0]
    assert turn["fields"] == {}
    assert turn["provider_response"]
    assert turn["tokens"] == 87
    assert 10000 <= turn["elapsed_ms"] < 20000
    hybrid = results["hybrid"][0]["turns"][0]
    assert hybrid["fields"] == rules["fields"]
    assert not hybrid["provider_requested"]
    assert hybrid["elapsed_ms"] < 10000


@pytest.mark.parametrize("error", ["timeout", "Model request failed"])
def test_failed_request_is_shared_and_stop_needs_no_capture(error):
    text = "A place to call home"
    response = {"proposal": None, "error": error, "elapsed_ms": 12000, "tokens": None}
    results = run_case([text, "Stop", text], {(text,): response})
    for mode in ("live", "hybrid"):
        row, = results[mode]
        assert row["id"] == "buyer"
        assert row["action"] == "stopped"
        failed, stop, later = row["turns"]
        assert failed["error"] == error
        assert failed["provider_requested"] and not failed["provider_response"]
        assert failed["tokens"] is None
        assert 12000 <= failed["elapsed_ms"] < 24000
        for local in (stop, later):
            assert not local["provider_requested"]
            assert local["elapsed_ms"] < 12000


def test_unmatched_labels_abort_before_prediction():
    from evals.compare import compare

    with pytest.raises(ValueError):
        compare([{"id": "buyer", "turns": ["Stop"]}], {"another": {}}, {})
