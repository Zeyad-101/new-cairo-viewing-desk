import pytest
from itsdangerous import URLSafeTimedSerializer

from desk.store import Event, accept
from desk.worker import drain


def test_resolution_must_include_revised_limit(agent, ready, db):
    revision = ready("c1")
    accept(Event(event_id="partial", conversation_id="c1", text="250k quarterly, I want a viewing"))
    drain(1)
    body = {"event_id": "partial", "revision": revision + 1, "reason": "Requested visit",
            "facts": [{"field": "wants_visit", "value": True, "quote": "viewing"}]}
    assert agent.post("/desk/c1/resolve", json=body).status_code == 422
    assert db.execute("SELECT status FROM conversations").fetchone() == ("review",)


def test_resolution_sends_one_missing_question(agent, db):
    accept(Event(event_id="budget", conversation_id="c1", text="Budget 11m"))
    drain(1)
    body = {"event_id": "budget", "revision": 1, "reason": "Confirmed budget",
            "facts": [{"field": "price_max", "value": 11000000, "quote": "11m"}]}
    assert agent.post("/desk/c1/resolve", json=body).json()["status"] == "ask"
    assert agent.post("/desk/c1/resolve", json=body).status_code == 409
    assert db.execute("SELECT dedupe_key FROM messages").fetchall() == [("ask/budget",)]
    assert db.execute("SELECT due_at > now() FROM conversations").fetchone() == (True,)


@pytest.fixture
def agent(client, monkeypatch):
    monkeypatch.setenv("SESSION_SECRET", "test-only")
    signer = URLSafeTimedSerializer("test-only", salt="desk-browser")
    client.cookies.set("desk_session", signer.dumps({
        "role": "consultant", "subject": "Dina", "csrf": "test",
    }))
    client.headers["X-CSRF-Token"] = "test"
    return client


@pytest.fixture
def correction(ready):
    revision = ready("c1")
    accept(Event(event_id="update", conversation_id="c1", text="250k quarterly"))
    assert drain(1)["review"] == 1
    return {
        "revision": revision + 1, "event_id": "update", "reason": "Revised limit",
        "facts": [
            {"field": "installment_max", "value": 250000, "quote": "250k"},
            {"field": "cadence", "value": "quarterly", "quote": "quarterly"},
        ],
    }


def test_assign_once_to_authenticated_agent(agent, ready, db):
    revision = ready("c1")
    body = {"revision": revision, "reason": "Follow up"}
    url = "/desk/c1/assign"
    assert agent.post(url, json=body, headers={"X-CSRF-Token": "bad"}).status_code == 403
    assert agent.post(url, json=body | {"reason": " "}).status_code == 422
    assert agent.post(url, json=body).status_code == 200
    assert agent.post(url, json=body).status_code == 409
    assert db.execute("SELECT owner, revision FROM conversations").fetchall() == [
        ("Dina", revision + 1)
    ]
    assert db.execute("SELECT agent, reason, revision FROM audit").fetchall() == [
        ("Dina", "Follow up", revision + 1)
    ]


def test_buyer_cannot_assign_or_resolve(agent, correction):
    signer = URLSafeTimedSerializer("test-only", salt="desk-browser")
    agent.cookies.set("desk_session", signer.dumps({
        "role": "buyer", "subject": "c1", "csrf": "test",
    }))
    assert agent.post("/desk/c1/resolve", json=correction).status_code == 403
    body = {"revision": 3, "reason": "Assign to self"}
    assert agent.post("/desk/c1/assign", json=body).status_code == 403


def test_assignment_does_not_invalidate_open_offer(agent, ready, slot_ids, db):
    revision = ready("c1")
    assert agent.post("/desk/c1/offers", json={
        "revision": revision, "unit_id": "A", "slot_ids": slot_ids,
    }).status_code == 201
    body = {"revision": revision + 1, "reason": "Follow up"}
    assert agent.post("/desk/c1/assign", json=body).status_code == 409
    assert db.execute("SELECT status, revision FROM conversations").fetchone() == (
        "offered", revision + 1
    )


def test_resolution_is_evidenced_and_rechecks_fit(agent, correction, db, slot_ids):
    url = "/desk/c1/resolve"
    amount, cadence = correction["facts"]
    for facts in ([amount], [cadence], [amount | {"value": 310000}, cadence],
                  [amount | {"quote": "310k"}, cadence]):
        assert agent.post(url, json=correction | {"facts": facts}).status_code == 422
    assert agent.post(url, json=correction | {"revision": 1}).status_code == 409
    response = agent.post(url, json=correction)
    assert response.status_code == 200
    assert response.json()["status"] == "no_match"
    assert agent.post(url, json=correction).status_code == 409
    assert db.execute("SELECT agent, reason, revision FROM audit").fetchall() == [
        ("Dina", "Revised limit", 4)
    ]
    assert db.execute(
        "SELECT value, evidence FROM facts WHERE event_id='update' AND field='installment_max'"
    ).fetchone() == (250000, "250k")
    assert agent.post("/desk/c1/offers", json={
        "revision": 4, "unit_id": "A", "slot_ids": slot_ids,
    }).status_code == 409


def test_resolution_cannot_skip_unprocessed_or_disputed_turns(agent, correction):
    accept(Event(event_id="again", conversation_id="c1", text="Budget 11m"))
    url = "/desk/c1/resolve"
    body = correction | {"revision": 4}
    assert agent.post(url, json=body).status_code == 409
    drain(1)
    later = body | {"event_id": "again", "facts": [
        {"field": "price_max", "value": 11000000, "quote": "11m"},
    ]}
    assert agent.post(url, json=later).status_code == 409
    assert agent.post(url, json=body).json()["status"] == "review"
    assert agent.post(url, json=later | {"revision": 5}).json()["status"] == "no_match"


def test_opt_out_is_final(agent, correction, db):
    accept(Event(event_id="stop", conversation_id="c1", text="STOP"))
    assert agent.post("/desk/c1/resolve", json=correction | {"revision": 4}).status_code == 409
    assert db.execute("SELECT status, stopped_at IS NOT NULL FROM conversations").fetchone() == (
        "stopped", True
    )
    assert db.execute("SELECT count(*) FROM audit").fetchone() == (0,)
