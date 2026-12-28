"""Payment evidence must survive code switching without leaking across clauses."""

import pytest

from desk.fields import Fact
from desk.fieldwise import assess
from desk.store import Event, accept
from desk.worker import drain
from evals.inference import predict


def proposal(key, value, quote):
    return Fact(field=key, value=value, quote=quote)


@pytest.mark.parametrize("text,items", [
    ("1.2m deposit و٢٩٥ ألف every three months", [
        ("down_max", 1200000, "1.2m"), ("installment_max", 295000, "٢٩٥ ألف"),
        ("cadence", "quarterly", "every three months")]),
    ("1.2m on signing then 310k each quarter works", [
        ("down_max", 1200000, "1.2m"), ("installment_max", 310000, "310k"),
        ("cadence", "quarterly", "quarter")]),
    ("حدي في السعر ١٠ مليون و٥٠٠ ألف", [("price_max", 10500000, "١٠ مليون و٥٠٠ ألف")]),
    ("هنحط مليون ومية ألف مقدم", [("down_max", 1100000, "مليون ومية ألف مقدم")]),
    ("Yes, we'd like to see the flat in person.", [("wants_visit", True, "see the flat")]),
])
def test_closed_claims_have_independent_anchors(text, items):
    facts = [proposal(*item) for item in items]
    accepted, review = assess(text, facts, strict=True)
    assert not review and {f.field: f.value for f in accepted} == {k: v for k, v, _ in items}
    for suffix in (" if we get a loan", " or maybe later", ". Need a parking spot.", " بشرط وجود جراج"):
        assert assess(text + suffix, facts, strict=True)[1]


def test_direct_request_does_not_trigger_a_second_visit_question(db, monkeypatch):
    monkeypatch.setenv("EXTRACT_MODE", "hybrid")
    monkeypatch.setenv("HYBRID_POLICY", "fieldwise")
    monkeypatch.setattr("desk.extract._live", lambda *_: {"facts": [], "unresolved": True})
    texts = ["٣ غرف في التجمع الخامس. ميزانيتي ١١ مليون. استلام قبل ٢٠٣٠.",
             "مليون مقدم. ٣٠٠ ألف ربع سنوي. ممكن أعاين؟"]
    assert predict(texts, "hybrid", fieldwise=True)["action"] == "ready"
    for index, text in enumerate(texts):
        accept(Event(event_id=str(index), conversation_id="buyer", text=text))
        drain(1)
    assert db.execute("SELECT status FROM conversations").fetchone() == ("ready",)


@pytest.mark.parametrize("tail", [
    "ممكن أعاين لو وافق البنك؟", "مش متأكد من المعاينة", "ممكن أعاين؟ لازم جراج.",
    "Maybe a visit.", "Can I visit online?", "I'd like to see a video first.",
    "Can I visit? But only if my loan clears.", "Yes, if parking is included.",
])
def test_conditional_or_virtual_visit_never_qualifies(monkeypatch, tail):
    monkeypatch.setattr("desk.extract._live", lambda *_: {
        "facts": [proposal("wants_visit", True, tail).model_dump()], "unresolved": False})
    first = "Two bedrooms in Fifth Settlement. Budget 11m. 1.3m down. 300k quarterly. Keys by 2030."
    turns = predict([first, tail], "hybrid", fieldwise=True)["turns"]
    assert turns[0]["question"] == "wants_visit"
    assert turns[-1]["action"] != "ready"


@pytest.mark.parametrize("text,amount,rooms,area,field,value", [
    ("10.6m max for a 3-bedroom in Fifth Settlement", "10.6m", "3-bedroom", "Fifth Settlement", "price_max", 10600000),
    ("My limit is 11m لشقة ٣ غرف في التجمع", "11m", "٣ غرف", "التجمع", "price_max", 11000000),
    ("مليون ونص مقدم في التجمع الخامس", "مليون ونص", None, "التجمع الخامس", "down_max", 1500000),
    ("أقصى سعر ١٠ مليون و٨٠٠ ألف في التجمع", "١٠ مليون و٨٠٠ ألف", None, "التجمع", "price_max", 10800000),
])
def test_housing_and_price_share_a_clause(text, amount, rooms, area, field, value):
    facts = [proposal(field, value, amount), proposal("district", "fifth_settlement", area)]
    if rooms:
        facts.append(proposal("bedrooms", 3, rooms))
    accepted, review = assess(text, facts, strict=True)
    assert not review and {f.field: f.value for f in accepted} == {f.field: f.value for f in facts}
    for tail in (" only after my flat sells", " with a pool", " or Zayed", " مش مناسب", " for my brother"):
        assert assess(text + tail, facts, strict=True)[1]
    for key in range(len(facts)):
        changed = facts.copy()
        item = changed[key]
        changed[key] = item.model_copy(update={"value": item.value + 1} if type(item.value) is int
                                        else {"quote": amount})
        assert assess(text, changed, strict=True)[1]


@pytest.mark.parametrize("text", [
    "1.4m down و٣٠٠ ألف every three months if approved",
    "1.4m down then 300k per quarter or 95k monthly",
    "1.4m down then 300k per quarter for tuition",
    "1.4m down then 300k per quarter?",
])
def test_unsettled_payment_cannot_authorize_viewing(text):
    facts = [proposal("down_max", 1400000, "1.4m"),
             proposal("installment_max", 300000, "300k" if "300k" in text else "٣٠٠ ألف"),
             proposal("cadence", "quarterly", "quarter" if "quarter" in text else "every three months")]
    assert assess(text, facts)[1]
