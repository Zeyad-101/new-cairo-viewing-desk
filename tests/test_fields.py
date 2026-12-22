import pytest

from desk.fields import Fact, normalize_money, validate_facts


def test_arabic_amounts():
    assert normalize_money("٢٨٠ ألف") == 280000
    assert normalize_money("١٠ مليون") == 10000000


@pytest.mark.parametrize("quote, expected", [
    ("٢٨٠٬٠٠٠", 280000), ("EGP 9.8m", 9800000), ("٢٫٥ مليون", 2500000),
    ("1,000,000 EGP", 1000000), ("مليون مقدم", 1000000), ("280K quarterly", 280000),
])
def test_one_whole_pound_amount(quote, expected):
    assert normalize_money(quote) == expected


@pytest.mark.parametrize("quote", [
    "1.5", "1.0001k", "USD 280k", "£280k", "280k دولار", "-250k", "1,20,000",
    "٢٥٠ إلى ٢٨٠ ألف", "250-280k", "1m and 200k", "10%", "monthly", "10 billion",
])
def test_reject_unsupported_money(quote):
    with pytest.raises(ValueError):
        normalize_money(quote)


def fact(field, value, quote, correction=False):
    return Fact(field=field, value=value, quote=quote, explicit_correction=correction)


def test_research_profile_and_saturday_preference(event):
    facts = [
        fact("district", "fifth_settlement", "التجمع"),
        fact("bedrooms", 2, "غرفتين"),
        fact("price_max", 10000000, "١٠ مليون"),
        fact("down_max", 1000000, "مليون مقدم"),
        fact("handover_by", "2028-12-31", "قبل ٢٠٢٩"),
        fact("wants_visit", True, "ينفع أعاين السبت"),
        fact("visit_preference", "saturday", "السبت"),
    ]
    assert validate_facts(event["text"], facts) == facts


@pytest.mark.parametrize("text, amount, cadence", [
    ("٢٨٠ ألف كل ٣ شهور بالكتير.", "٢٨٠ ألف", "كل ٣ شهور"),
    ("280k كل ٣ شهور", "280k", "كل ٣ شهور"),
    ("280k quarterly", "280k quarterly", "quarterly"),
])
def test_installment_pair(text, amount, cadence):
    facts = [fact("installment_max", 280000, amount), fact("cadence", "quarterly", cadence)]
    assert validate_facts(text, facts) == facts


def test_explicit_correction_in_same_clause():
    facts = [fact("installment_max", 250000, "250k", True), fact("cadence", "quarterly", "quarterly")]
    assert validate_facts("actually 250k quarterly", facts) == facts


def test_english_and_negative_visit():
    text = "Fifth Settlement, two bedrooms, before 2029. No visit."
    facts = [
        fact("district", "fifth_settlement", "Fifth Settlement"),
        fact("bedrooms", 2, "two bedrooms"),
        fact("handover_by", "2028-12-31", "before 2029"),
        fact("wants_visit", False, "No visit"),
    ]
    assert validate_facts(text, facts) == facts


def test_explicit_iso_handover_deadline():
    facts = [fact("handover_by", "2028-12-31", "2028-12-31")]
    assert validate_facts("handover by 2028-12-31", facts) == facts


@pytest.mark.parametrize("text, facts", [
    ("280k. quarterly", [fact("installment_max", 280000, "280k"), fact("cadence", "quarterly", "quarterly")]),
    ("250k monthly or quarterly", [fact("cadence", "monthly", "monthly")]),
    ("280k", [fact("installment_max", 280000, "280K")]),
    ("280k", [fact("installment_max", 280000, "280k", True)]),
    ("actually 10m. 280k", [fact("installment_max", 280000, "280k", True)]),
    ("280k", [fact("installment_max", 250000, "280k")]),
    ("280k USD", [fact("installment_max", 280000, "280k")]),
    ("250-280k", [fact("installment_max", 280000, "280k")]),
    ("280k down", [fact("price_max", 280000, "280k")]),
    ("no visit", [fact("wants_visit", True, "visit")]),
    ("I can't visit", [fact("wants_visit", True, "visit")]),
    ("Maybe a visit", [fact("wants_visit", True, "visit")]),
    ("I want a sea view", [fact("wants_visit", True, "view")]),
    ("budget between 250k and 280k", [fact("price_max", 280000, "280k")]),
    ("10m", [fact("price_max", 10000000, "10m"), fact("down_max", 10000000, "10m")]),
    ("before 2029", [fact("handover_by", "2029-12-31", "before 2029")]),
    ("before 2029-05-01", [fact("handover_by", "2028-12-31", "before 2029")]),
    ("handover after 2028-12-31", [fact("handover_by", "2028-12-31", "2028-12-31")]),
    ("I want to visit 2028-12-31", [fact("handover_by", "2028-12-31", "2028-12-31")]),
    ("2 or 3 bedrooms", [fact("bedrooms", 3, "3 bedrooms")]),
    ("Fifth Settlement or Heliopolis", [fact("district", "fifth_settlement", "Fifth Settlement")]),
    ("not Fifth Settlement", [fact("district", "fifth_settlement", "Fifth Settlement")]),
    ("مش التجمع", [fact("district", "fifth_settlement", "التجمع")]),
    ("not two bedrooms", [fact("bedrooms", 2, "two bedrooms")]),
    ("12 bedrooms", [fact("bedrooms", 2, "2 bedrooms")]),
    ("not monthly", [fact("cadence", "monthly", "monthly")]),
    ("Two bedrooms", [fact("bedrooms", 3, "Two bedrooms")]),
    ("Heliopolis", [fact("district", "fifth_settlement", "Heliopolis")]),
    ("quarterly", [fact("cadence", "quarterly", "quarterly")] * 2),
])
def test_reject_unsupported_evidence(text, facts):
    with pytest.raises(ValueError):
        validate_facts(text, facts)


@pytest.mark.parametrize("field, value", [
    ("wants_visit", 1), ("bedrooms", True), ("price_max", "1"), ("invented", 1),
    ("cadence", "weekly"), ("handover_by", "2028-02-30"), ("down_max", -1),
])
def test_fact_contract(field, value):
    with pytest.raises(ValueError):
        fact(field, value, "1")
