"""A delivered prompt supplies context, while an unsent one cannot."""
import pytest

from desk.store import Event, accept
from desk.worker import drain
from evals.inference import predict


@pytest.fixture(autouse=True)
def policy(monkeypatch):
    monkeypatch.setenv("EXTRACT_MODE", "hybrid")
    monkeypatch.setenv("HYBRID_POLICY", "clarify")
    monkeypatch.setattr("desk.extract._live", lambda *_: {"facts": [], "unresolved": True})


def replay(*texts):
    return predict(list(texts), "hybrid", ai_first=True, clarify=True)["turns"]


@pytest.mark.parametrize("opening,question,reply,field,value", [
    ("2 or 3 bedrooms", "bedrooms", "3", "bedrooms", 3),
    ("مقدم ١٥٪", "down_max", "١.٢ مليون", "down_max", 1200000),
    ("Maybe a visit", "wants_visit", "no", "wants_visit", False),
    ("Quarterly installments", "installment_max", "275k", "installment_max", 275000),
    ("Installment 275k", "installment_max", "quarterly", "cadence", "quarterly"),
    ("Installment 275k", "installment_max", "Quarterly, same amount as above.", "cadence", "quarterly"),
    ("Installment 275k", "installment_max", "كل قد إيه؟ Quarterly إن شاء الله", "cadence", "quarterly"),
    ("Monthly payments", "installment_max", "95k per instalment", "installment_max", 95000),
    ("1.25m", None, "1.25m upfront", "down_max", 1250000),
])
def test_targeted_followup_before_missing_district(opening, question, reply, field, value):
    ask, result = replay(opening, reply)
    assert ask["action"] == "ask" and ask["question"] == question and ask["clarification"]
    assert result["action"] == "ask" and result["question"] == "district"
    assert result["contextual"] and result["fields"][field] == value
    assert not ask["provider_requested"] and not result["provider_requested"]


@pytest.mark.parametrize("opening,reply", [
    ("Installment 275k", "270k monthly"), ("Quarterly installments", "250k monthly"),
    ("Installment 275k", "quarterly, if approved"), ("Monthly payments", "95k per instalment or less"),
    ("2 or 3 bedrooms", "4"), ("Maybe a visit", "Maybe a visit"),
    ("15% down", "USD 1m"), ("1m", "2m down"), ("15% down", "1m if approved"),
])
def test_conflicting_or_ambiguous_reply_does_not_loop(opening, reply):
    assert replay(opening, reply)[-1]["action"] == "review"


def send(i, text):
    accept(Event(event_id=str(i), conversation_id="one", text=text))


def test_numeric_choice_keeps_the_question_language(db):
    send(1, "غرفتين أو تلات غرف")
    assert drain(1)["review"] == 0
    send(2, "3")
    assert drain(1)["review"] == 0
    assert db.execute("SELECT language FROM events WHERE event_id='2'").fetchone() == ("ar",)


def test_worker_keeps_each_payment_quote_on_its_source_event(db):
    send(1, "Installment 275k")
    assert drain(1)["review"] == 0
    assert db.execute("SELECT count(*) FROM facts").fetchone()[0] == 0
    assert db.execute("SELECT due_at FROM conversations").fetchone() == (None,)
    send(2, "quarterly")
    assert drain(1)["review"] == 0
    assert db.execute("SELECT event_id, field, evidence FROM facts ORDER BY event_id").fetchall() == [
        ("1", "installment_max", "Installment 275k"), ("2", "cadence", "quarterly")]
    assert db.execute("SELECT count(*) FROM messages WHERE clarification").fetchone() == (1,)
    send(3, "Fifth Settlement")
    assert drain(1)["review"] == 0
    assert db.execute("SELECT status FROM conversations").fetchone() == ("ask",)


@pytest.mark.parametrize("opening,reply", [
    ("Installment 275k", "quarterly"), ("Quarterly installments", "275k"),
])
def test_verified_payment_does_not_reopen_on_next_turn(opening, reply):
    rows = replay(opening, reply, "Fifth Settlement")
    assert rows[-1]["question"] == "bedrooms"
    assert rows[-1]["fields"]["cadence"] == "quarterly"


def test_queued_turns_do_not_create_context(db):
    send(1, "2 or 3 bedrooms")
    send(2, "2")
    drain(2)
    assert db.execute("SELECT count(*) FROM messages").fetchone() == (0,)
    assert db.execute("SELECT count(*) FROM facts").fetchone() == (0,)
    assert db.execute("SELECT status FROM conversations").fetchone() == ("review",)


def test_stop_after_clarification_suppresses_next_prompt(db):
    send(1, "15% down")
    drain(1)
    send(2, "Stop texting me")
    drain(1)
    assert db.execute("SELECT status FROM conversations").fetchone() == ("stopped",)
    assert db.execute("SELECT count(*) FROM messages").fetchone() == (1,)


def _quoted(text, *_):
    from desk.qualification import covered
    return {"facts": [f.model_dump() for f in covered(text)], "unresolved": False}


def test_bare_amount_reopens_an_otherwise_complete_profile(monkeypatch):
    monkeypatch.setattr("desk.extract._live", _quoted)
    brief = ("Two bedrooms in Fifth Settlement. Price cap 10.5m, 1m upfront. "
             "290k quarterly. Keys by end of 2029. I want to visit.")
    first, second = replay(brief, "8m")
    assert first["action"] == "ready"
    assert second["action"] == "ask" and second["clarification"]


def test_explicit_correction_settles_a_single_dispute(monkeypatch):
    monkeypatch.setattr("desk.extract._live", _quoted)
    rows = replay("Fifth Settlement, budget 10m", "Budget 9m", "Correction, budget 9m")
    assert [t["action"] for t in rows] == ["ask", "review", "ask"]
    assert rows[-1]["fields"]["price_max"] == 9000000
    assert replay("Fifth Settlement, budget 10m", "Budget 9m", "Budget 10m")[-1]["action"] == "review"


def test_queued_explicit_confirmation_recovers_review(db, monkeypatch):
    monkeypatch.setattr("desk.extract._live", _quoted)
    send(1, "Fifth Settlement. 2 or 3 bedrooms")
    send(2, "Three bedrooms")
    assert drain(2) == {"processed": 2, "review": 1}
    assert db.execute("SELECT state FROM events ORDER BY sequence").fetchall() == [("done",), ("done",)]
    assert db.execute("SELECT question_field FROM messages").fetchall() == [("price_max",)]


def test_rejected_clarification_cannot_be_reinterpreted_as_a_new_amount(monkeypatch):
    monkeypatch.setattr("desk.extract._live", _quoted)
    start = ("Two bedrooms in Fifth Settlement. Budget 9m or 10m. 1m upfront. "
             "290k quarterly. Keys by end of 2029. I want to visit.")
    rows = replay(start, "11m", "Budget 11m")
    assert [row["action"] for row in rows] == ["ask", "review", "review"]
    assert "price_max" not in rows[-1]["fields"]
