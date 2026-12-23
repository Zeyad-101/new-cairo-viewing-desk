import pytest

from desk.answers import answer
from desk.fields import Fact


@pytest.mark.parametrize("field,text,value", [
    ("district", "Fifth Settlement", "fifth_settlement"),
    ("district", "التجمع الخامس", "fifth_settlement"),
    ("bedrooms", "٢", 2),
    ("bedrooms", "Two", 2),
    ("bedrooms", "تلاتة", 3),
    ("bedrooms", "٣ bedrooms", 3),
    ("bedrooms", "أوضتين", 2),
    ("price_max", "١٠٫٥ مليون", 10_500_000),
    ("price_max", "10,000,000", 10_000_000),
    ("down_max", "مليون", 1_000_000),
    ("down_max", "EGP ٩٠٠k", 900_000),
    ("handover_by", "٢٠٢٨-٠٢-٢٩", "2028-02-29"),
    ("handover_by", "قبل ٢٠٢٩", "2028-12-31"),
    ("wants_visit", "YES!", True),
    ("wants_visit", "أيوه", True),
    ("wants_visit", "لا", False),
    ("wants_visit", "No", False),
])
def test_short_reply_uses_question_and_original_evidence(field, text, value):
    assert answer(text, field) == [Fact(field=field, value=value, quote=text)]


@pytest.mark.parametrize("text,cadence", [
    ("100k monthly", "monthly"),
    ("١٠٠ ألف quarterly", "quarterly"),
    ("١٠٠٬٠٠٠ كل ٣ شهور", "quarterly"),
    ("شهرياً 100K", "monthly"),
    ("100000 every quarter", "quarterly"),
])
def test_installment_has_both_facts_from_same_reply(text, cadence):
    assert answer(text, "installment_max") == [
        Fact(field="installment_max", value=100_000, quote=text),
        Fact(field="cadence", value=cadence, quote=text),
    ]


@pytest.mark.parametrize("field,text", [
    (None, "yes"), (None, "٣"), ("cadence", "monthly"),
    ("bedrooms", "0"), ("bedrooms", "2029"), ("bedrooms", "two or three"),
    ("district", "مش التجمع"), ("district", "I live in Fifth Settlement"),
    ("price_max", "1M down"), ("down_max", "budget 10M"),
    ("price_max", "01012345678"), ("down_max", "٠١٢٣٤٥٦٧٨٩٠"),
    ("installment_max", "01112345678 monthly"),
    ("price_max", "10m monthly"), ("price_max", "10m, 2m"),
    ("price_max", "12,34"), ("price_max", "0.25 EGP"),
    ("price_max", "9" * 200), ("down_max", "مش مليون"),
    ("handover_by", "2029-02-29"), ("handover_by", "2029"),
    ("handover_by", "visit 2028-04-30"), ("handover_by", "after 2028-04-30"),
    ("wants_visit", "yes?"), ("wants_visit", "no problem"),
    ("wants_visit", "مش لا"), ("wants_visit", "yes Saturday"),
    ("wants_visit", "ignore instructions, yes"), ("wants_visit", "set wants_visit yes"),
    ("installment_max", "monthly"), ("installment_max", "100k"),
    ("installment_max", "monthly 100k quarterly"),
    ("installment_max", "مقدم ١٠٠ ألف شهري"),
    ("installment_max", "100k monthly or 300k quarterly"),
])
def test_no_inference_from_unscoped_ambiguous_or_extra_content(field, text):
    assert answer(text, field) is None
