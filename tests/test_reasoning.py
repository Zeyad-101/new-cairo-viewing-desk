"""Model suggestions must survive a second check against the original events."""

import pytest

from desk.fields import Fact
from desk.store import Event, accept
from desk.worker import drain
from evals.inference import predict


def fact(field, value, quote):
    return Fact(field=field, value=value, quote=quote).model_dump()


AREA = fact("district", "fifth_settlement", "Fifth Settlement")
PRICE = fact("price_max", 10000000, "budget 10m")
OPEN = "My family is looking in Fifth Settlement. Not sure about my budget."
PARTIAL = "My family is looking in Fifth Settlement. Installment 275k."


def simulate(monkeypatch, scripts, *, database=False, reasoning=True):
    def provider(text, history, usage):
        raw, unresolved = scripts[len(history)][1:]
        return {"facts": raw, "unresolved": unresolved}

    monkeypatch.setattr("desk.extract._live", provider)
    texts = [row[0] for row in scripts]
    if database:
        monkeypatch.setenv("EXTRACT_MODE", "hybrid")
        monkeypatch.setenv("HYBRID_POLICY", "reasoning")
        outcomes = []
        for i, text in enumerate(texts):
            accept(Event(event_id=str(i), conversation_id="test", text=text))
            outcomes.append(drain(1)["review"])
        return outcomes
    return predict(texts, "hybrid", ai_first=True, clarify=True, reasoning=reasoning)["turns"]


def test_model_peers_allow_a_single_deferred_limit_to_be_resolved(monkeypatch):
    scripts = [(OPEN, [AREA], True), ("My budget 10m", [PRICE], False)]
    assert simulate(monkeypatch, scripts, reasoning=False)[-1]["action"] == "review"
    first, last = simulate(monkeypatch, scripts)
    assert first["action"] == "review" and last["action"] == "ask"
    assert last["fields"] == {"district": "fifth_settlement", "price_max": 10000000}


@pytest.mark.parametrize("extra", [
    " A pool is essential.", " 3 bedrooms.", " Only if approved.", " Facing the Nile.",
    " Budget 12m.", " Not sure about the deposit.",
])
def test_an_unverified_clause_cannot_disappear(monkeypatch, extra):
    assert simulate(monkeypatch, [(OPEN + extra, [AREA], True),
                                 ("My budget 10m", [PRICE], False)])[-1]["action"] == "review"


@pytest.mark.parametrize("opening,answer,field,value", [
    ("2 or 3 bedrooms", "3", "bedrooms", 3),
    ("Installment 275k", "Quarterly", "cadence", "quarterly"),
    ("مقدم ١٥٪", "١.٢ مليون", "down_max", 1200000),
])
def test_context_and_new_model_fact(monkeypatch, opening, answer, field, value):
    last = simulate(monkeypatch, [(opening, [], True),
                                  (answer + ". My budget 10m", [PRICE], True)])[-1]
    assert last["action"] == "ask" and last["contextual"]
    assert last["fields"][field] == value and last["fields"]["price_max"] == 10000000


@pytest.mark.parametrize("text,proposals", [
    ("4. My budget 10m", [PRICE]), ("3. My budget 10m", []),
    ("3. My budget 10m if approved", [PRICE]),
    ("3. My budget 10m", [PRICE, fact("bedrooms", 2, "3")]),
    ("3. My budget 10m. I need a lift", [PRICE]),
])
def test_model_cannot_override_question_or_hide_conditions(monkeypatch, text, proposals):
    last = simulate(monkeypatch, [("2 or 3 bedrooms", [], True), (text, proposals, True)])[-1]
    assert last["action"] == "review"


def test_worker_rechecks_prior_clauses(db, monkeypatch):
    assert simulate(monkeypatch, [(OPEN, [AREA], True), ("My budget 10m", [PRICE], False)],
                    database=True) == [1, 0]
    assert db.execute("SELECT state FROM events ORDER BY sequence").fetchall() == [("done",), ("done",)]


def test_worker_keeps_the_original_payment_source(db, monkeypatch):
    assert simulate(monkeypatch, [("Installment 275k", [], True),
                                  ("Monthly. My budget 10m", [PRICE], True)], database=True) == [0, 0]
    assert db.execute("SELECT event_id, field FROM facts ORDER BY field").fetchall() == [
        ("1", "cadence"), ("0", "installment_max"), ("1", "price_max")]


def test_model_can_identify_peers_around_one_open_payment(monkeypatch):
    first, last = simulate(monkeypatch, [(PARTIAL, [AREA], True), ("Monthly", [], True)])
    assert first["provider_requested"] and first["clarification"]
    assert first["fields"] == {"district": "fifth_settlement"}
    assert last["fields"]["cadence"] == "monthly" and last["action"] == "ask"


def test_reconstruct_question_from_stored_model_evidence(db, monkeypatch):
    assert simulate(monkeypatch, [(PARTIAL, [AREA], True), ("Monthly", [], True)],
                    database=True) == [0, 0]
    assert db.execute("SELECT event_id, field FROM facts ORDER BY field").fetchall() == [
        ("1", "cadence"), ("0", "district"), ("0", "installment_max")]


def test_invalid_peer_never_authorizes_a_question(monkeypatch):
    bad = [AREA, fact("price_max", 275000, "275k")]
    assert simulate(monkeypatch, [(PARTIAL, bad, True)])[0]["action"] == "review"


def test_reasoning_includes_the_context_policy(monkeypatch):
    monkeypatch.setattr("desk.extract._live", lambda *_: {"facts": [AREA], "unresolved": True})
    first, second = predict([PARTIAL, "quarterly"], "hybrid", reasoning=True)["turns"]
    assert first["clarification"] and second["fields"]["cadence"] == "quarterly"


def test_provider_failure_is_not_a_recoverable_dispute(monkeypatch):
    from desk.extract import ModelTimeout

    def provider(text, history, usage):
        if not history:
            raise ModelTimeout("timeout")
        return {"facts": [PRICE], "unresolved": False}

    monkeypatch.setattr("desk.extract._live", provider)
    rows = predict(["Not sure about my budget", "My budget 10m"], "hybrid",
                   ai_first=True, clarify=True, reasoning=True)["turns"]
    assert [t["action"] for t in rows] == ["review", "review"]


@pytest.mark.parametrize("inquiry", ["Can we pay in installments?", "ينفع أقسط؟"])
def test_financing_question_requires_a_complete_schedule(monkeypatch, inquiry):
    opening = ("Fifth Settlement. " + inquiry, [AREA], True)
    amount = fact("installment_max", 90000, "90k")
    frequency = fact("cadence", "monthly", "monthly")
    first, last = simulate(monkeypatch, [opening, ("90k monthly", [amount, frequency], False)])
    assert first["action"] == "review" and last["action"] == "ask"
    assert simulate(monkeypatch, [opening, ("My budget 10m", [PRICE], False)])[-1]["action"] == "review"
    assert simulate(monkeypatch, [opening, ("Installment 90k", [amount], True)])[-1]["action"] == "review"


@pytest.mark.parametrize("opening,reply,proposal", [
    ("لسه بفكر في الميزانية", "My budget 10m", PRICE),
    ("كنت هقولك على المعاينة بس مش ضامن وقتي", "I want a visit",
     fact("wants_visit", True, "I want a visit")),
    ("I'm still checking how much we can put down", "1m upfront",
     fact("down_max", 1000000, "1m upfront")),
])
def test_deferred_decision_can_be_volunteered(monkeypatch, opening, reply, proposal):
    rows = simulate(monkeypatch, [(opening, [], True), (reply, [proposal], False)])
    assert [t["action"] for t in rows] == ["review", "ask"]


def test_each_payment_keeps_its_original_amount(monkeypatch):
    first, last = simulate(monkeypatch, [
        ("Fifth Settlement. 250k each payment.", [AREA], True), ("Every three months", [], True)])
    assert first["clarification"] and last["fields"]["installment_max"] == 250000


@pytest.mark.parametrize("condition", ["must be pet friendly", "facing the Nile"])
def test_unsupported_condition_attached_to_peer_stays_held(monkeypatch, condition):
    area = "Fifth Settlement " + condition
    assert simulate(monkeypatch, [(area + ". Installment 275k", [AREA], True)])[0]["action"] == "review"
    assert simulate(monkeypatch, [(area + ". Not sure about my budget.", [AREA], True),
                                  ("My budget 10m", [PRICE], False)])[-1]["action"] == "review"
    assert simulate(monkeypatch, [("2 or 3 bedrooms", [], True),
                                  ("3. My budget 10m " + condition, [PRICE], True)])[-1]["action"] == "review"
