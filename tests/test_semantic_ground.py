"""Evidence checks are independent of Gemini's proposed interpretation."""

import pytest

from desk.fields import Fact
from desk.semantic_ground import verify


def fact(field, value, quote, correction=False):
    return Fact(field=field, value=value, quote=quote, explicit_correction=correction)


PRICE = fact("price_max", 10_000_000, "10m")
DOWN = fact("down_max", 1_000_000, "1m")
PAIR = [fact("installment_max", 260_000, "260k"), fact("cadence", "quarterly", "quarterly")]
BRIEF = "Budget 10m. I can pay 1m when we sign and 260k quarterly"


@pytest.mark.parametrize("text,facts", [
    (BRIEF, [PRICE, DOWN, *PAIR]),
    (BRIEF + ". Handover by June 2029 and not ready to visit yet.",
     [PRICE, DOWN, *PAIR, fact("handover_by", "2029-06-30", "June 2029"),
      fact("wants_visit", False, "not ready to visit yet")]),
    ("ميزانيتي ١٠ مليون ودفعة التعاقد مليون ونص و٣٠٠ ألف كل ٣ شهور واستلام قبل ٢٠٣٠ ومش عايز أعاين دلوقتي",
     [fact("price_max", 10_000_000, "١٠ مليون"), fact("down_max", 1_500_000, "مليون ونص"),
      fact("installment_max", 300_000, "٣٠٠ ألف"), fact("cadence", "quarterly", "كل ٣ شهور"),
      fact("handover_by", "2029-12-31", "استلام قبل ٢٠٣٠"),
      fact("wants_visit", False, "مش عايز أعاين دلوقتي")]),
    ("2 bedrooms in Fifth Settlement، دفعة التعاقد مليون، 260k quarterly. Let's skip the viewing for now.",
     [fact("bedrooms", 2, "2 bedrooms"), fact("district", "fifth_settlement", "Fifth Settlement"),
      fact("down_max", 1_000_000, "مليون"), *PAIR, fact("wants_visit", False, "skip the viewing")]),
    ("Actually 10m total. I can pay 1m when we sign. I'd like a visit.",
     [fact("price_max", 10_000_000, "10m", True), DOWN, fact("wants_visit", True, "I'd like a visit")]),
    ("I can pay 1m when we sign. Can we have a look at the flat?",
     [DOWN, fact("wants_visit", True, "Can we have a look at the flat")]),
    ("هحط مليون مقدم وعايز أزور الشقة", [fact("down_max", 1_000_000, "مليون مقدم"),
                                            fact("wants_visit", True, "عايز أزور الشقة")]),
])
def test_recheck_composed_turn_keeps_exact_evidence(text, facts):
    assert verify(text, facts) == (facts, False)
    assert verify(text, list(reversed(facts))) == (list(reversed(facts)), False)


@pytest.mark.parametrize("suffix", [
    " if approved", " and 300k", " and 4 bedrooms", ". Handover by 2030", " or monthly",
    " but only if the flat has a garden", ". Must be pet friendly", ". By the Nile",
    ". Rent only", ". USD", ". 5%", " or 270k", ". I don't agree", " pending approval",
    ". مقدم ٨٠٠ ألف", ". عايز أزور الشقة", " والمهم يكون فيه جراج",
])
def test_unverified_clause_or_condition_must_block_composition(suffix):
    assert verify(BRIEF + suffix, [PRICE, DOWN, *PAIR])[1]


@pytest.mark.parametrize("facts", [
    [PRICE, DOWN], [PRICE, DOWN, *PAIR[:1]], [PRICE, *PAIR], [PRICE, DOWN, DOWN, *PAIR],
    [PRICE, DOWN, *PAIR, fact("wants_visit", True, "when we sign")],
    [PRICE, fact("down_max", 1_000_000, "1M"), *PAIR],
    [PRICE, fact("down_max", 1_000_000, "1m", True), *PAIR],
    [PRICE, fact("down_max", 1_500_000, "1m"), *PAIR],
    [PRICE, DOWN, PAIR[0], fact("cadence", "monthly", "quarterly")],
])
def test_invalid_or_incomplete_anchors_cannot_supply_missing_facts(facts):
    assert verify(BRIEF, facts)[1]


@pytest.mark.parametrize("message,value", [
    ("Can we have a look at the flat?", False), ("Let's skip the viewing for now", True),
    ("I can't have a look at the flat", True), ("I want a virtual viewing", True),
    ("مش عايز أزور الشقة", True), ("عايز أزور الشقة", False),
])
def test_visit_polarity_and_modality(message, value):
    assert verify(message, [fact("wants_visit", value, message)])[1]


def test_attached_arabic_conjunction_stays_in_evidence():
    text = "Budget 10m ودفعة التعاقد مليون وعايز أزور الشقة"
    facts = [PRICE, fact("down_max", 1_000_000, "ودفعة التعاقد مليون"),
             fact("wants_visit", True, "وعايز أزور الشقة")]
    assert verify(text, facts) == (facts, False)
    assert verify(text.replace("ودفعة", "، دفعة"), facts)[1]
    assert verify(text.replace("وعايز", "ومش عايز"), facts)[1]
