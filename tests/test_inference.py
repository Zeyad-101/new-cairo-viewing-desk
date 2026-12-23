import json

import httpx
import pytest


def test_baseline_cumulative_aliases_and_inventory():
    from evals.inference import predict

    first = "غرفتين في التجمع، ميزانيتي ١٠ مليون، مقدم ٩٩٠ ألف"
    second = "٢٨٠k quarterly. قبل ٢٠٢٩. Can I visit Saturday?"
    result = predict([first, second], "baseline")
    start, end = result["turns"]
    assert start["fields"] == {
        "bedrooms": 2, "district": "fifth_settlement",
        "price_max": 10_000_000, "down_max": 990_000,
    }
    assert end["fields"] == start["fields"] | {
        "installment_max": 280_000, "cadence": "quarterly",
        "handover_by": "2028-12-31", "wants_visit": True, "visit_preference": "saturday",
    }
    assert end["elapsed_ms"] > 0
    assert end["error"] is None
    assert result["action"] == "ready"
    assert predict([first, second, "Actually 250k quarterly"], "baseline")["action"] == "no_match"
    assert predict([second], "baseline")["action"] == "ask"


@pytest.mark.parametrize("first,second", [
    ("down 1m", "down 2m"),
    ("installment 100k", "monthly"),
    ("budget 8m", "maybe budget 9m"),
])
def test_review_preserves_confirmed_history(first, second):
    from evals.inference import predict

    result = predict([first, second, "three bedrooms"], "baseline")
    assert result["action"] == "review"
    start, conflict, after = result["turns"]
    assert start["fields"] and start["fields"] == conflict["fields"] == after["fields"]


def test_replay_mode_rejected():
    from evals.inference import predict

    with pytest.raises(ValueError):
        predict(["budget 8m"], "replay")


@pytest.fixture
def provider(monkeypatch):
    monkeypatch.setenv("MODEL_URL", "https://example.invalid/chat")
    monkeypatch.setenv("MODEL_API_KEY", "test")
    monkeypatch.setenv("MODEL_ID", "fake")
    monkeypatch.setenv("EXTRACT_MODE", "replay")
    incoming = []

    def respond(request):
        buyer = json.loads(json.loads(request.content)["messages"][-1]["content"])
        incoming.append(buyer)
        if buyer["current"] == "timeout":
            raise httpx.ReadTimeout("private provider detail")
        proposal = {"facts": [{"field": "price_max", "value": 7100000, "quote": "7.1m"}]}
        return httpx.Response(200, json={
            "choices": [{"finish_reason": "stop", "message": {
                "role": "assistant", "content": json.dumps(proposal),
            }}],
            "usage": {"total_tokens": 197},
        })

    client = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **kw: client(
        transport=httpx.MockTransport(respond), **kw
    ))
    return incoming


def test_live_stop_prevents_future_calls(provider):
    from evals.inference import predict

    result = predict(["budget 7.1m", "Stop", "budget 8m"], "live")
    assert result["action"] == "stopped"
    assert [turn["tokens"] for turn in result["turns"]] == [197, 0, 0]
    assert [turn["provider_response"] for turn in result["turns"]] == [True, False, False]
    assert [turn["provider_requested"] for turn in result["turns"]] == [True, False, False]
    assert result["turns"][-1]["fields"] == {"price_max": 7100000}
    assert provider == [{"history": [], "current": "budget 7.1m"}]


def test_live_timeout_records_error_without_fallback(provider):
    from evals.inference import predict

    result = predict(["budget 7.1m", "timeout"], "live")
    assert result["action"] == "review"
    assert result["turns"][-1]["error"] == "timeout"
    assert result["turns"][-1]["tokens"] is None
    assert provider[-1] == {"history": ["budget 7.1m"], "current": "timeout"}


def test_live_unsupported_evidence_rejected_but_usage_retained(provider):
    from evals.inference import predict

    result = predict(["budget 8m"], "live")
    assert result["action"] == "review"
    assert result["turns"][0]["fields"] == {}
    assert result["turns"][0]["tokens"] == 197
