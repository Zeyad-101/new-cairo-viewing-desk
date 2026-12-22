from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest


def test_retry(client, db, event):
    first = client.post("/internal/events", json=event)
    again = client.post("/internal/events", json=event)
    assert first.status_code == again.status_code == 202
    assert first.json() == again.json() == {"event_id": "e1", "conversation_id": "c1", "sequence": 1}
    assert db.execute("SELECT count(*) FROM events").fetchone()[0] == 1
    assert db.execute("SELECT revision FROM conversations").fetchall() == [(1,)]
    assert db.execute("SELECT text, receipt, state FROM events").fetchone() == (
        event["text"], first.json(), "queued"
    )


@pytest.mark.parametrize("change", [{"text": "different"}, {"conversation_id": "c2"}])
def test_conflicting_retry(client, db, event, change):
    assert client.post("/internal/events", json=event).status_code == 202
    assert client.post("/internal/events", json=event | change).status_code == 409
    assert db.execute("SELECT id, revision FROM conversations").fetchall() == [("c1", 1)]


@pytest.mark.parametrize("field", ["text", "event_id", "conversation_id"])
def test_blank_input(client, db, event, field):
    assert client.post("/internal/events", json=event | {field: "  \t"}).status_code == 422
    assert db.execute("SELECT count(*) FROM events").fetchone() == (0,)


@pytest.mark.parametrize("change", [{"text": "bad\x00text"}, {"sequence": 42}])
def test_invalid_envelope(client, event, change):
    assert client.post("/internal/events", json=event | change).status_code == 422


def test_requires_token(client, db, event):
    del client.headers["X-Internal-Token"]
    assert client.post("/internal/events", json=event).status_code == 401
    client.headers["X-Internal-Token"] = "wrong"
    assert client.post("/internal/events", json=event).status_code == 401
    assert db.execute("SELECT count(*) FROM events").fetchone() == (0,)


def race(client, payloads):
    barrier = Barrier(len(payloads))

    def post(payload):
        barrier.wait(timeout=5)
        return client.post("/internal/events", json=payload)

    with ThreadPoolExecutor(max_workers=len(payloads)) as pool:
        return list(pool.map(post, payloads))


def test_concurrent_duplicates(client, db, event):
    responses = race(client, [event] * 4)
    assert all(r.status_code == 202 and r.json() == responses[0].json() for r in responses)
    assert db.execute("SELECT sequence FROM events").fetchall() == [(1,)]
    assert db.execute("SELECT revision FROM conversations").fetchall() == [(1,)]


def test_concurrent_conflict(client, db, event):
    responses = race(client, [event, event | {"conversation_id": "c2"}])
    assert sorted(r.status_code for r in responses) == [202, 409]
    assert db.execute("SELECT count(*) FROM conversations").fetchone() == (1,)


def test_concurrent_sequence(client, db, event):
    responses = race(client, [event | {"event_id": str(i)} for i in range(4)])
    assert sorted(r.json()["sequence"] for r in responses) == [1, 2, 3, 4]
    assert db.execute("SELECT revision FROM conversations").fetchall() == [(4,)]
    other = client.post("/internal/events", json=event | {"conversation_id": "c2"})
    assert other.json()["sequence"] == 1


def test_health(client, db, monkeypatch):
    del client.headers["X-Internal-Token"]
    assert client.get("/health").status_code == 200
    db.execute("ALTER TABLE facts RENAME TO hidden")
    try:
        assert client.get("/health").status_code == 503
    finally:
        db.execute("ALTER TABLE hidden RENAME TO facts")
    monkeypatch.delenv("DATABASE_URL")
    assert client.get("/health").status_code == 503
