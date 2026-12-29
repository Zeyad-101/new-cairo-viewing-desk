"""Compare the actual disposition and the replay at a one-pound boundary."""

import pytest

from desk.store import Event, accept
from desk.worker import drain
from evals.inference import predict


@pytest.mark.parametrize("reply,expected", [
    ("آخري ٢٧٥٦٢٥ كل تلات شهور", "ready"),
    ("آخري ٢٧٥٦٢٤ كل تلات شهور", "no_match"),
    ("آخري ٢٧٥٦٢٥ كل شهر", "no_match"),
    ("آخري ٢٧٥٦٢٥ كل تلات شهور لو البنك وافق", "review"),
    ("آخري ٢٧٥٦٢٥ كل تلات شهور دولار", "review"),
    ("آخري ٢٧٥٦٢٥ كل تلات شهور؟", "review"),
    ("وقف الرسائل", "stopped"),
])
def test_deferred_installment_is_checked_against_the_original_reply(db, monkeypatch, reply, expected):
    monkeypatch.setenv("EXTRACT_MODE", "hybrid")
    monkeypatch.setenv("HYBRID_POLICY", "fieldwise")
    monkeypatch.setattr("desk.extract._live", lambda *_: {"facts": [], "unresolved": True})
    start = ("غرفتين في التجمع. ميزانيتي ١١ مليون. مليون مقدم. استلام قبل ٢٠٣٠. "
             "عايز أعاين. لسه ما قررتش القسط")
    first, last = predict([start, reply], "hybrid", fieldwise=True)["turns"]
    assert first["clarification"] and first["question"] == "installment_max"
    assert last["action"] == expected
    for key, text in (("first", start), ("answer", reply)):
        accept(Event(event_id=key, conversation_id="buyer", text=text))
        drain(1)
    assert db.execute("SELECT status FROM conversations").fetchone() == (expected,)
    if expected in {"ready", "no_match"}:
        assert not last["provider_requested"]
        saved = db.execute(
            "SELECT field, value, evidence FROM facts WHERE event_id='answer' ORDER BY field"
        ).fetchall()
        assert [field for field, _, _ in saved] == ["cadence", "installment_max"]
        for field, value, quote in saved:
            assert value == last["fields"][field] and quote in reply
