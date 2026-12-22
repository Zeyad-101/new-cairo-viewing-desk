import httpx
import pytest
from fastapi import HTTPException
from playwright.sync_api import expect

from desk.store import Event, is_stop_request
from desk.web import ROOT, deliver, templates


def test_reminders_require_token_and_empty_body(client):
    assert client.post("/internal/reminders", json={"now": 1}).status_code == 422
    assert client.post("/internal/reminders", json={}).json() == {"emitted": 0}
    del client.headers["X-Internal-Token"]
    assert client.post("/internal/reminders", json={}).status_code == 401


@pytest.mark.parametrize("status", [202, 409, 422, 503])
def test_simulator_uses_webhook(monkeypatch, status):
    event = Event(event_id="e", conversation_id="c", text="hello")
    receipt = {"event_id": "e", "conversation_id": "c", "sequence": 1}
    monkeypatch.setenv("WEBHOOK_TOKEN", "synthetic-secret")
    monkeypatch.setenv("INTAKE_WEBHOOK", "http://n8n:5678/webhook/inquiry")

    def post(url, **kwargs):
        assert url == "http://n8n:5678/webhook/inquiry"
        assert kwargs["json"] == event.model_dump()
        assert kwargs["headers"]["X-Webhook-Token"] == "synthetic-secret"
        return httpx.Response(status, json=receipt)

    monkeypatch.setattr(httpx, "post", post)
    if status == 202:
        assert deliver(event) == receipt
    else:
        with pytest.raises(HTTPException) as exc:
            deliver(event)
        assert exc.value.status_code == status


@pytest.mark.parametrize("receipt", [
    {"event_id": "other", "conversation_id": "c", "sequence": 1},
    {"event_id": "e", "conversation_id": "other", "sequence": 1},
    {"event_id": "e", "conversation_id": "c", "sequence": 0},
    {"event_id": "e", "conversation_id": "c", "sequence": True},
    [], "invalid-json", "timeout",
])
def test_unconfirmed_receipts_are_retryable(monkeypatch, receipt):
    monkeypatch.setenv("WEBHOOK_TOKEN", "synthetic-secret")
    monkeypatch.setenv("INTAKE_WEBHOOK", "http://n8n:5678/webhook/inquiry")

    def post(url, **kwargs):
        if receipt == "timeout":
            raise httpx.ReadTimeout("No receipt")
        if receipt == "invalid-json":
            return httpx.Response(202, content=b"{")
        return httpx.Response(202, json=receipt)

    monkeypatch.setattr(httpx, "post", post)
    with pytest.raises(HTTPException) as exc:
        deliver(Event(event_id="e", conversation_id="c", text="hello"))
    assert exc.value.status_code == 503


def test_pending_buyer_can_stop_and_retry_same_event(page):
    url = "http://127.0.0.1/sim/c"
    html = templates.get_template("sim.html").render(
        cid="c", item={"status": "pending", "pending": True, "transcript": []},
        session={"role": "buyer", "subject": "c", "csrf": "test"}, mode="replay",
    )
    page.route(url, lambda route: route.fulfill(content_type="text/html", body=html))
    page.route("**/static/*", lambda route: route.fulfill(path=ROOT / route.request.url.split("/", 3)[3]))
    page.route(url + "/messages", lambda route: route.fulfill(status=503, json={"detail": "Retry"}))
    page.goto(url)
    stop = page.get_by_role("button", name="Stop contact")
    expect(stop).to_be_visible(timeout=2000)
    with page.expect_request(url + "/messages") as first:
        stop.click()
    expect(page.get_by_role("alert")).to_contain_text("Retry")
    with page.expect_request(url + "/messages") as retry:
        stop.click()
    assert first.value.headers["x-csrf-token"] == "test"
    payload = first.value.post_data_json
    assert payload["event_id"] and is_stop_request(payload["text"])
    assert retry.value.post_data_json == payload
