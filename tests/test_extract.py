import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread
from uuid import uuid4

import httpx
import pytest


@pytest.fixture
def desk(client, db, monkeypatch):
    monkeypatch.setenv("EXTRACT_MODE", "replay")

    def deny_network(*args, **kwargs):
        pytest.fail("Replay attempted outbound HTTP")

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", deny_network)

    class Desk:
        def send(self, text):
            event = {"event_id": uuid4().hex, "conversation_id": "c1", "text": text}
            assert client.post("/internal/events", json=event).status_code == 202
            response = client.post("/internal/drain", json={"limit": 1})
            assert response.status_code == 200
            assert response.json()["processed"] == 1
            return db.execute("SELECT status FROM conversations WHERE id='c1'").fetchone()[0]

        def buyer_messages(self):
            return [row[0] for row in db.execute("SELECT body FROM messages ORDER BY created_at")]

    return Desk()


def test_unknown_replay(desk):
    assert desk.send("Unrecorded example 934") == "review"
    assert desk.buyer_messages() == []


@pytest.mark.parametrize("limit", [0, -1, 21, True, "2", 1.5, None])
def test_drain_validates_limit(client, limit):
    assert client.post("/internal/drain", json={"limit": limit}).status_code == 422


def test_internal_only(client):
    del client.headers["X-Internal-Token"]
    assert client.post("/internal/drain", json={"limit": 1}).status_code == 401


REPLAYS = json.loads((Path(__file__).parents[1] / "data/replays.json").read_text(encoding="utf8"))


@pytest.mark.parametrize("index", [1, 3, 5], ids=["arabic", "english", "mixed"])
def test_replay_qualification(desk, db, client, index):
    first, second = REPLAYS[index]["turns"]
    assert desk.send(first) == "ask"
    assert len(desk.buyer_messages()) == 1
    assert db.execute("SELECT due_at IS NOT NULL FROM conversations").fetchone()[0]
    assert desk.send(second) == "ready"
    assert db.execute("SELECT due_at FROM conversations").fetchone()[0] is None
    assert db.execute("SELECT DISTINCT extractor_mode FROM events").fetchall() == [("replay",)]
    assert db.execute("SELECT count(*) FROM facts").fetchone()[0] == 9
    if index == 1:
        assert desk.send("actually 250k quarterly") == "no_match"
    assert client.post("/internal/drain", json={"limit": 20}).json() == {"processed": 0, "review": 0}
    assert len(desk.buyer_messages()) == 1


def test_replay_needs_exact_prior_turns(desk):
    assert desk.send("280k quarterly") == "review"
    assert desk.buyer_messages() == []


def test_live_adapter_over_loopback(client, db, monkeypatch):
    """Use the real HTTP client and an isolated provider simulator."""
    received = []
    text = "Budget EGP 8750000"

    class Provider(BaseHTTPRequestHandler):
        def do_POST(self):
            received.append((self.path, json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
            content = json.dumps({"facts": [
                {"field": "price_max", "value": 8750000, "quote": "8750000"}
            ]})
            payload = {"choices": [{"finish_reason": "stop", "message": {
                "role": "assistant", "content": content,
            }}]}
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(payload).encode())

    with HTTPServer(("127.0.0.1", 0), Provider) as server:
        monkeypatch.setenv("MODEL_URL", f"http://127.0.0.1:{server.server_port}/v1/chat/completions")
        monkeypatch.setenv("MODEL_ID", "local-simulator")
        monkeypatch.setenv("MODEL_API_KEY", "synthetic-test-key")
        monkeypatch.setenv("EXTRACT_MODE", "live")
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            event = {"event_id": "synthetic", "conversation_id": "buyer", "text": text}
            assert client.post("/internal/events", json=event).status_code == 202
            assert client.post("/internal/drain", json={"limit": 1}).json() == {"processed": 1, "review": 0}
        finally:
            server.shutdown()
            thread.join()
    assert len(received) == 1 and received[0][0] == "/v1/chat/completions"
    assert text in json.dumps(received[0][1])
    assert db.execute("SELECT extractor_mode FROM events").fetchone() == ("live",)
    assert db.execute("SELECT field, value FROM facts").fetchone() == ("price_max", 8750000)


def test_live_smoke():
    if os.getenv("RUN_LIVE_SMOKE") != "1":
        pytest.skip("Real model unverified. Opt in with RUN_LIVE_SMOKE=1 and live credentials.")
    from desk.extract import extract

    assert os.environ["EXTRACT_MODE"] == "live"
    text = "Budget 9350000 EGP"
    facts = extract(text, [], "live")
    assert any(f.field == "price_max" and f.value == 9350000 and f.quote in text for f in facts)
