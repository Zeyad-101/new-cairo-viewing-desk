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


@pytest.mark.parametrize("repeat_bedrooms", [False, True])
def test_resolve_hybrid_preserves_accepted_evidence(agent, db, monkeypatch, repeat_bedrooms):
    monkeypatch.setenv("EXTRACT_MODE", "hybrid")
    accept(Event(event_id="first", conversation_id="c1", text="budget 10m"))
    accept(Event(event_id="update", conversation_id="c1", text="budget 11m. 2 beds"))
    assert drain(2)["review"] == 1
    query = "SELECT field, value, evidence FROM facts WHERE event_id='update' ORDER BY field"
    assert db.execute(query).fetchall() == [("bedrooms", 2, "2 beds")]

    url = "/desk/c1/resolve"
    body = {"event_id": "update", "revision": 2, "reason": "Confirmed new budget"}
    price = {"field": "price_max", "value": 11000000, "quote": "11m"}
    beds = {"field": "bedrooms", "value": 2, "quote": "2 beds"}
    for facts in ([beds], [price, price], [price | {"quote": "2 beds"}]):
        assert agent.post(url, json=body | {"facts": facts}).status_code == 422
    for changed in (beds | {"value": 3}, beds | {"quote": "beds"}):
        assert agent.post(url, json=body | {"facts": [price, changed]}).status_code == 409

    facts = [price, beds] if repeat_bedrooms else [price]
    response = agent.post(url, json=body | {"facts": facts})
    assert response.status_code == 200
    assert response.json()["status"] == "ask"
    assert db.execute(query).fetchall() == [
        ("bedrooms", 2, "2 beds"), ("price_max", 11000000, "11m")
    ]
    assert agent.post(url, json=body | {"facts": facts}).status_code == 409


def test_consultant_can_confirm_fully_recorded_followup(agent, db, monkeypatch):
    monkeypatch.setenv("EXTRACT_MODE", "hybrid")
    for i, text in enumerate(["budget 10m", "budget 11m", "2 beds"]):
        accept(Event(event_id=str(i), conversation_id="c1", text=text))
    assert drain(3)["review"] == 2
    for i, (field, value, quote) in enumerate([
        ("price_max", 11000000, "11m"), ("bedrooms", 2, "2 beds")
    ], 1):
        body = {"event_id": str(i), "revision": i + 2, "reason": "Checked evidence",
                "facts": [{"field": field, "value": value, "quote": quote}]}
        response = agent.post("/desk/c1/resolve", json=body)
        assert response.status_code == 200
    assert response.json()["status"] == "ask"
    assert db.execute("SELECT count(*) FROM facts").fetchone() == (3,)


def test_consultant_confirms_revised_limit_with_compound_evidence(agent, db, monkeypatch):
    monkeypatch.setenv("EXTRACT_MODE", "hybrid")
    for i, text in enumerate(["Budget 10m", "11m all in. Keys by end of 2029. 2 beds"]):
        accept(Event(event_id=str(i), conversation_id="c1", text=text))
    assert drain(2)["review"] == 1
    body = {"event_id": "1", "revision": 2, "reason": "Buyer confirmed the change",
            "facts": [{"field": "price_max", "value": 11000000, "quote": "11m all in"}]}
    url = "/desk/c1/resolve"
    invalid = dict(body["facts"][0], value=13000000)
    assert agent.post(url, json=body | {"facts": [invalid]}).status_code == 422
    assert agent.post(url, json=body).json()["status"] == "ask"
    assert db.execute("SELECT count(*) FROM facts WHERE event_id='1'").fetchone() == (3,)
