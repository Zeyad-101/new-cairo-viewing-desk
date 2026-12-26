"""Phase 17 can validate a unique clipped quote without rewriting buyer evidence."""

import pytest

from desk.fields import Fact
from desk.reason_ground import verify


@pytest.mark.parametrize("text,field,value,quote", [
    ("We want 3 bedrooms", "bedrooms", 3, "3"),
    ("I'd like a two-bedroom place", "bedrooms", 2, "two"),
    ("عايز ٣ غرف نوم", "bedrooms", 3, "٣"),
    ("محتاج تلات أوض", "bedrooms", 3, "تلات"),
    ("Delivery by February 2028", "handover_by", "2028-02-29", "2028"),
    ("أستلم قبل مارس ٢٠٢٩", "handover_by", "2029-02-28", "٢٠٢٩"),
    ("I can spend up to 10m. 3 bedrooms", "bedrooms", 3, "3"),
])
def test_exact_anchor_rechecks_value_and_keeps_verbatim_quote(text, field, value, quote):
    facts = [Fact(field=field, value=value, quote=quote)]
    if text.startswith("I can spend"):
        facts.append(Fact(field="price_max", value=10_000_000, quote="10m"))
    accepted, review = verify(text, facts)
    assert accepted == facts and not review
    assert verify(text, accepted) == (facts, False)


@pytest.mark.parametrize("text,value,quote", [
    ("13 bedrooms", 3, "3"),
    ("3 bedrooms", 2, "3"),
    ("At least 3 bedrooms", 3, "3"),
    ("3 bedrooms minimum", 3, "3"),
    ("3 bedrooms isn't enough", 3, "3"),
    ("٣ غرف مش مناسبين لينا", 3, "٣"),
    ("I don't want 3 bedrooms", 3, "3"),
    ("عايز ٣ غرف", 3, "3"),
    ("two or three bedrooms", 3, "three"),
    ("We are 3 people, need 3 bedrooms", 3, "3"),
    ("3 bedrooms, 4 bedrooms", 3, "3"),
    ("Need 3 bedrooms", 3, "bedrooms"),
    ("My current apartment has 3 bedrooms", 3, "3"),
    ("3 bedrooms?", 3, "3"),
])
def test_unsafe_room_anchor_stays_unconfirmed(text, value, quote):
    assert verify(text, [Fact(field="bedrooms", value=value, quote=quote)]) == ([], True)


@pytest.mark.parametrize("text", [
    "Delivery after March 2028", "Handover before March 2028", "Delivery by March 2028?",
    "Delivery by March 2028 or earlier", "Delivery by March 2028. Actually January 2029.",
])
def test_clipped_date_cannot_override_deadline_context(text):
    proposal = Fact(field="handover_by", value="2028-03-31", quote="2028")
    assert verify(text, [proposal]) == ([], True)


@pytest.mark.parametrize("text,field,value,quote", [
    ("I can pay 1.2m when we sign.", "down_max", 1_200_000, "1.2m"),
    ("دفعة التعاقد مليون ونص", "down_max", 1_500_000, "دفعة التعاقد مليون ونص"),
    ("For the purchase I can go as high as 11m", "price_max", 11_000_000, "11m"),
    ("تمن الوحدة آخره ١١ مليون", "price_max", 11_000_000, "١١ مليون"),
])
def test_one_explicit_conversational_limit(text, field, value, quote):
    proposal = Fact(field=field, value=value, quote=quote)
    assert verify(text, [proposal]) == ([proposal], False)
    wrong_role = "price_max" if field == "down_max" else "down_max"
    for mismatch in ({"value": value + 1}, {"field": wrong_role}, {"explicit_correction": True}):
        assert verify(text, [proposal.model_copy(update=mismatch)]) == ([], True)


@pytest.mark.parametrize("text", [
    "I can pay 1.2m when we sign if approved", "I can pay 1.2m when we sign?",
    "I can pay 1.2m when we sign, 15% after", "I can pay 1.2m when we sign. In USD.",
    "I can pay 1.2m or more when we sign", "I can pay 1.2m when we sign, 2m later",
    "I can't pay 1.2m when we sign", "My brother can pay 1.2m when we sign",
])
def test_ambiguous_payment_is_never_repaired(text):
    proposal = Fact(field="down_max", value=1_200_000, quote="1.2m")
    assert verify(text, [proposal]) == ([], True)
