from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from itsdangerous import URLSafeTimedSerializer

from desk.api import app
from desk.store import Event, accept
from desk.visits import approve, reserve
from desk.worker import drain


@pytest.fixture
def session(monkeypatch):
    monkeypatch.setenv("SESSION_SECRET", "test-only")
    signer = URLSafeTimedSerializer("test-only", salt="desk-browser")

    def open_session(role, subject):
        csrf = f"csrf-{subject}"
        cookie = signer.dumps({"role": role, "subject": subject, "csrf": csrf})
        return TestClient(app, cookies={"desk_session": cookie}, headers={"X-CSRF-Token": csrf})
    return open_session


@pytest.fixture
def race(session, ready, db, slot_ids):
    barrier = Barrier(2)
    offers = {}
    for cid in ("c1", "c2"):
        revision = ready(cid)
        with session("consultant", "Dina") as agent:
            response = agent.post(f"/desk/{cid}/offers", json={
                "revision": revision, "unit_id": "A", "slot_ids": slot_ids[:2],
            })
            assert response.status_code == 201
            offers[cid] = response.json()["offer_id"]

    class Race:
        def select(self, cid):
            with session("buyer", cid) as buyer:
                barrier.wait(timeout=5)
                response = buyer.post(f"/sim/{cid}/select", json={
                    "offer_id": offers[cid], "slot_id": slot_ids[0], "event_id": f"select-{cid}",
                })
                if response.status_code == 409:
                    assert response.json()["remaining_slot_ids"] == slot_ids[1:2]
                return response.status_code

        def count_bookings(self):
            return db.execute("SELECT count(*) FROM bookings").fetchone()[0]

        def count_confirmations(self):
            return db.execute("SELECT count(*) FROM messages WHERE kind='confirmation'").fetchone()[0]

    return Race()


def test_one_winner(race):
    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(race.select, ["c1", "c2"])) == [201, 409]
    assert race.count_bookings() == race.count_confirmations() == 1


def test_saturdays(db):
    db.execute("SELECT seed_viewing_slots()")
    rows = db.execute("""
        SELECT starts_at AT TIME ZONE 'Africa/Cairo' FROM slots
        WHERE unit_id='A' AND starts_at > now() ORDER BY starts_at
    """).fetchall()
    assert [dt.hour for dt, in rows] == [11, 14, 11, 14]
    assert all(dt.weekday() == 5 for dt, in rows)
    assert (rows[2][0] - rows[0][0]).days == 7


def test_health_requires_booking_migration(client, db):
    db.execute("ALTER TABLE bookings RENAME TO hidden_bookings")
    try:
        assert client.get("/health").status_code == 503
    finally:
        db.execute("ALTER TABLE hidden_bookings RENAME TO bookings")


def test_roles_csrf_and_ownership(session, client, db):
    offer = {"revision": 1, "unit_id": "A", "slot_ids": ["s"]}
    choice = {"event_id": "pick", "offer_id": "offer", "slot_id": "s"}
    assert client.post("/desk/c1/offers", json=offer).status_code == 403
    with session("buyer", "c1") as buyer:
        assert buyer.post("/desk/c1/offers", json=offer).status_code == 403
        assert buyer.post("/sim/c2/select", json=choice).status_code == 403
        buyer.headers["X-CSRF-Token"] = "wrong"
        assert buyer.post("/sim/c1/select", json=choice).status_code == 403
    with session("consultant", "Dina") as agent:
        assert agent.post("/sim/c1/select", json=choice).status_code == 403
        del agent.headers["X-CSRF-Token"]
        assert agent.post("/desk/c1/offers", json=offer).status_code == 403
    assert db.execute("SELECT count(*) FROM offers").fetchone()[0] == 0


def test_invalid_session(session, monkeypatch):
    with session("consultant", "Dina") as agent:
        payload = {"revision": 1, "unit_id": "A", "slot_ids": ["s"]}
        agent.cookies.set("desk_session", "forged")
        assert agent.post("/desk/c1/offers", json=payload).status_code == 403
        monkeypatch.delenv("SESSION_SECRET")
        assert agent.post("/desk/c1/offers", json=payload).status_code == 403


@pytest.mark.parametrize("change", [
    {"slot_ids": []}, {"slot_ids": ["s", "s"]}, {"unit_id": "  "},
    {"revision": True}, {"agent": "another"}, {"slot_ids": ["bad\x00"]},
])
def test_reject_invalid_offer_schema(session, change):
    with session("consultant", "Dina") as agent:
        payload = {"revision": 1, "unit_id": "A", "slot_ids": ["s"]}
        assert agent.post("/desk/c1/offers", json=payload | change).status_code == 422


def test_receipt_replayed_after_stop(session, ready, db, slot_ids, client):
    revision = ready("c1")
    with session("consultant", "Dina") as agent:
        payload = {"revision": revision, "unit_id": "A", "slot_ids": slot_ids[:2]}
        response = agent.post("/desk/c1/offers", json=payload)
        assert response.status_code == 201
        assert agent.post("/desk/c1/offers", json=payload).status_code == 409
    with session("buyer", "c1") as buyer:
        choice = {"event_id": "pick", "offer_id": response.json()["offer_id"], "slot_id": slot_ids[0]}
        path = "/sim/c1/select"
        booked = buyer.post(path, json=choice)
        assert booked.status_code == 201
        stop = {"event_id": "stop", "conversation_id": "c1", "text": "وقف الرسائل"}
        assert client.post("/internal/events", json=stop).status_code == 202
        assert buyer.post(path, json=choice).json() == booked.json()
        assert buyer.post(path, json=choice | {"slot_id": slot_ids[1]}).status_code == 409
    assert db.execute("SELECT status FROM conversations").fetchone() == ("stopped",)
    assert db.execute("SELECT count(*) FROM messages WHERE kind='confirmation'").fetchone()[0] == 1


def test_booked_buyer_is_not_requalified(db, ready, slot_ids):
    offer = approve("c1", ready("c1"), "A", slot_ids, "Dina")
    reserve("pick", "c1", offer["offer_id"], slot_ids[0])
    followup = Event(event_id="later", conversation_id="c1", text="Can I change the time?")
    assert accept(followup) == accept(followup)
    drain(1)
    assert db.execute("SELECT status, due_at FROM conversations").fetchone() == ("booked", None)
    assert db.execute("SELECT state FROM events WHERE event_id='later'").fetchone() == ("review",)
    assert db.execute("SELECT count(*) FROM messages WHERE kind='confirmation'").fetchone() == (1,)
    accept(Event(event_id="stop", conversation_id="c1", text="stop contacting me"))
    assert db.execute("SELECT status FROM conversations").fetchone() == ("stopped",)
