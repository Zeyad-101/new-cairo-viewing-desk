"""Check the question actually delivered by the worker and its effect on routing."""

import pytest

from desk.store import Event, accept
from desk.worker import drain
from evals.inference import predict


def test_provider_assisted_question_matches_database_worker(db, monkeypatch):
    monkeypatch.setenv("EXTRACT_MODE", "hybrid")
    monkeypatch.setenv("HYBRID_POLICY", "fieldwise")
    text = "شايل مليون وربع للمقدم. أقصى قسط ٣١٠ ألف"
    monkeypatch.setattr("desk.extract._live", lambda *_: {
        "facts": [{"field": "down_max", "quote": "مليون وربع", "value": 1250000}],
        "unresolved": True,
    })
    accept(Event(event_id="inquiry", conversation_id="buyer", text=text))
    drain(1)
    assert db.execute("SELECT question_field, clarification FROM messages").fetchall() == [
        ("installment_max", True)
    ]
    replay, = predict([text], "hybrid", fieldwise=True)["turns"]
    assert replay["provider_requested"] and replay["action"] == "ask"
    assert replay["question"] == "installment_max" and replay["clarification"]
    assert replay["fields"] == {"down_max": 1250000}


@pytest.mark.parametrize("language,first,second,period", [
    ("ar", "٢٧٠٬٠٠٠", "٣١٠٬٠٠٠", "كل ٣ شهور"),
    ("en", "270,000", "310,000", "quarterly"),
    ("mixed", "270,000", "310,000", "quarterly"),
])
def test_question_names_both_amounts_and_requests_frequency(language, first, second, period):
    from desk.clarification import Issue
    from desk.prompts import question

    prompt = question(Issue("installment_max", (270000, 310000), [], "untrusted"), language)
    assert first in prompt and second in prompt and period in prompt
    assert "untrusted" not in prompt


@pytest.mark.parametrize("answer,expected", [
    ("٣١٠ ألف ربع سنوي", "ready"),
    ("٢٧٠ ألف ربع سنوي", "no_match"),
    ("ربع سنوي", "review"),
])
def test_buyer_must_choose_a_payment_and_a_frequency(db, monkeypatch, answer, expected):
    monkeypatch.setenv("EXTRACT_MODE", "hybrid")
    monkeypatch.setenv("HYBRID_POLICY", "fieldwise")
    monkeypatch.setattr("desk.extract._live", lambda *_: {"facts": [], "unresolved": True})
    text = ("غرفتين في التجمع. ميزانيتي ١١ مليون. مليون مقدم. استلام قبل ٢٠٣٠. "
            "عايز أعاين. القسط ٢٧٠ ألف أو ٣١٠ ألف")
    accept(Event(event_id="first", conversation_id="buyer", text=text))
    drain(1)
    prompt, = db.execute("SELECT body FROM messages WHERE clarification").fetchone()
    assert "٢٧٠٬٠٠٠" in prompt and "٣١٠٬٠٠٠" in prompt and "كل ٣ شهور" in prompt
    accept(Event(event_id="second", conversation_id="buyer", text=answer))
    drain(1)
    assert db.execute("SELECT status FROM conversations").fetchone() == (expected,)


@pytest.mark.parametrize("amount,answer,expected", [
    (275625, "ربع سنوي", "ready"),
    (275624, "ربع سنوي", "no_match"),
    (275625, "شهري", "no_match"),
    (275625, "ربع سنوي بشرط موافقة البنك", "review"),
    (275625, "وقف الرسائل", "stopped"),
])
def test_ask_for_frequency_once_before_comparing_to_inventory(db, monkeypatch, amount, answer, expected):
    monkeypatch.setenv("EXTRACT_MODE", "hybrid")
    monkeypatch.setenv("HYBRID_POLICY", "fieldwise")
    monkeypatch.setattr("desk.extract._live", lambda *_: {"facts": [], "unresolved": True})
    text = ("غرفتين في التجمع. ميزانيتي ١١ مليون. مليون مقدم. استلام قبل ٢٠٣٠. "
            f"عايز أعاين. أقصى قسط {amount}")
    inquiry = Event(event_id="first", conversation_id="buyer", text=text)
    accept(inquiry)
    drain(1)
    accept(inquiry)
    drain(1)
    messages = db.execute("SELECT question_field, clarification, body FROM messages").fetchall()
    assert len(messages) == 1
    field, targeted, prompt = messages[0]
    assert (field, targeted) == ("installment_max", True)
    assert "شهري" in prompt and "كل ٣ شهور" in prompt
    assert f"{amount:,}".translate(str.maketrans("0123456789,", "٠١٢٣٤٥٦٧٨٩٬")) in prompt
    assert not db.execute("SELECT field FROM facts WHERE field IN ('cadence', 'installment_max')").fetchall()
    accept(Event(event_id="second", conversation_id="buyer", text=answer))
    drain(1)
    assert db.execute("SELECT status FROM conversations").fetchone() == (expected,)
    assert db.execute("SELECT count(*) FROM messages WHERE clarification").fetchone() == (1,)


@pytest.mark.parametrize("extra,final", [
    ("", "ready"),
    (". لازم يكون فيه جراج", "review"),
    (". محتاج موافقة البنك", "review"),
])
def test_worker_reconstructs_two_deferred_requirements_across_events(db, monkeypatch, extra, final):
    monkeypatch.setenv("EXTRACT_MODE", "hybrid")
    monkeypatch.setenv("HYBRID_POLICY", "fieldwise")
    monkeypatch.setattr("desk.extract._live", lambda *_: {"facts": [], "unresolved": True})
    messages = [
        "غرفتين في التجمع. ميزانيتي ١١ مليون. استلام قبل ٢٠٣٠. عايز أعاين.",
        "المقدم هحدده بعدين. القسط هحدده بعدين" + extra,
        "مليون مقدم",
        "٣١٠ ألف كل تلات شهور",
    ]
    for index, (message, status) in enumerate(zip(messages, ("ask", "review", "review", final), strict=True)):
        accept(Event(event_id=f"event-{index}", conversation_id="buyer", text=message))
        drain(1)
        assert db.execute("SELECT status FROM conversations").fetchone() == (status,)
    if final == "ready":
        assert dict(db.execute(
            "SELECT field, event_id FROM facts WHERE field IN ('down_max', 'installment_max', 'cadence')"
        ).fetchall()) == {"down_max": "event-2", "installment_max": "event-3", "cadence": "event-3"}
