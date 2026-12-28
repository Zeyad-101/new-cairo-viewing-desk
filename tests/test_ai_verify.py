"""Model evidence can establish intent, never invent or reassign money."""

import pytest

from desk.fields import Fact
from evals.inference import predict


def fact(field, value, quote):
    return Fact(field=field, value=value, quote=quote)


HOME = "طلب شراء شقة في التجمع الخامس على أوضتين"
LIMIT = "عندي ١١ مليون سقف السعر"
DEPOSIT = "شايل مليون وربع للمقدم"
SCHEDULE = "القسط اللي يناسبني ٣١٠ ألف كل ثلاثة شهور"
DELIVERY = "أستلم لحد آخر ٢٠٢٩"
VISIT = "ياريت تحددولي ميعاد أعاين فيه؟"
PROPOSALS = [
    fact("district", "fifth_settlement", "التجمع الخامس"), fact("bedrooms", 2, "أوضتين"),
    fact("price_max", 11_000_000, "١١ مليون"), fact("down_max", 1_250_000, "مليون وربع"),
    fact("installment_max", 310_000, "٣١٠ ألف"), fact("cadence", "quarterly", "كل ثلاثة شهور"),
    fact("handover_by", "2029-12-31", "آخر ٢٠٢٩"), fact("wants_visit", True, "ميعاد أعاين"),
]
TEXT = "، ".join([HOME, LIMIT, DEPOSIT, SCHEDULE, DELIVERY, VISIT])


def run(monkeypatch, text=TEXT, facts=PROPOSALS, unresolved=False):
    monkeypatch.setattr("desk.extract._live", lambda *_: {
        "facts": [f.model_dump() for f in facts], "unresolved": unresolved})
    return predict([text], "hybrid", fieldwise=True)["turns"][0]


def test_model_proposal_leads_while_requiring_an_unambiguous_turn(monkeypatch):
    row = run(monkeypatch)
    assert row["provider_requested"] and row["grounded"]
    assert row["action"] == "ready"
    assert row["fields"] == {f.field: f.value for f in PROPOSALS}
    assert run(monkeypatch, unresolved=True)["action"] == "review"
    assert run(monkeypatch, facts=[])["action"] == "review"


@pytest.mark.parametrize("index,bad", [
    (0, {"quote": "شقة"}), (1, {"value": 3}), (2, {"value": 12_000_000}),
    (3, {"quote": "مليون", "value": 1_000_000}), (4, {"value": 311_000}),
    (5, {"value": "monthly"}), (6, {"value": "2030-12-31"}),
    (7, {"value": False}), (7, {"quote": "ميعاد"}),
])
def test_wrong_quote_or_value_cannot_qualify(monkeypatch, index, bad):
    facts = PROPOSALS.copy()
    facts[index] = facts[index].model_copy(update=bad)
    assert run(monkeypatch, facts=facts)["action"] != "ready"


@pytest.mark.parametrize("original,replacement", [
    (HOME, "أخويا ساكن في التجمع الخامس على أوضتين"),
    (HOME, "عندي شقة في التجمع الخامس أوضتين"),
    (LIMIT, "السعر ١١ مليون للشقة كلها"), (LIMIT, "١١ مليون السعر"),
    (LIMIT, "١١ مليون إجمالي السعر للشقة"), (LIMIT, "سعر الشقة ١١ مليون"),
    (LIMIT, "سعر الإعلان ١١ مليون"), (LIMIT, "عندي ١١ مليون سقف المقدم"),
    (LIMIT, LIMIT + " دولار"), (LIMIT, LIMIT + "؟"),
    (DEPOSIT, "مليون وربع مقدم ولا مليون ونص"), (DEPOSIT, "عند أخويا مليون وربع للمقدم"),
    (DEPOSIT, "محتاج مليون وربع للمقدم"), (DEPOSIT, "عايز مليون وربع للمقدم"),
    (SCHEDULE, "عليّ أقساط ٣١٠ ألف كل ثلاثة شهور"), (SCHEDULE, "عليه قسط ٣١٠ ألف كل ثلاثة شهور"),
    (SCHEDULE, "القسط اللي عليه ٣١٠ ألف كل ثلاثة شهور"),
    (SCHEDULE, SCHEDULE + " بشرط موافقة البنك"), (SCHEDULE, SCHEDULE + " مش هقدر عليه"),
    (SCHEDULE, SCHEDULE + " أو شهري"), (SCHEDULE, SCHEDULE + " ودفعة سنوية"),
    (DELIVERY, "أستلم بعد آخر ٢٠٢٩"), (DELIVERY, "أستلم قبل آخر ٢٠٢٩"),
    (VISIT, "مش عايز ميعاد أعاين فيه"), (VISIT, "ياريت تحددولي ميعاد أعاين فيه اونلاين"),
    (VISIT, VISIT + " بس لازم فيها حمام سباحة"),
])
def test_omitted_conditions_and_unsupported_roles_stay_held(monkeypatch, original, replacement):
    assert run(monkeypatch, TEXT.replace(original, replacement))["action"] != "ready"


def test_deadline_cannot_be_rounded_when_before_refers_to_year_end(monkeypatch):
    facts = PROPOSALS.copy()
    facts[6] = fact("handover_by", "2028-12-31", "قبل نهاية ٢٠٢٩")
    assert run(monkeypatch, TEXT.replace(DELIVERY, "أستلم قبل نهاية ٢٠٢٩"), facts)["action"] != "ready"


@pytest.mark.parametrize("ask", [
    "ممكن أشوف طلب شراء الشقة؟", "ممكن أشوف موعد استلام الشقة آخر ٢٠٢٩؟",
    "ممكن أشوف", "عايز أشوف ميعاد",
])
def test_inspecting_a_document_or_date_is_not_a_visit(monkeypatch, ask):
    facts = [*PROPOSALS[:-1], fact("wants_visit", True, "أشوف")]
    original = DELIVERY + "، " + VISIT if "استلام" in ask else VISIT
    assert run(monkeypatch, TEXT.replace(original, ask), facts)["action"] != "ready"


def test_order_of_model_quotes_does_not_change_verified_profile(monkeypatch):
    row = run(monkeypatch, facts=PROPOSALS[::-1])
    assert row["action"] == "ready"
    assert row["fields"] == {f.field: f.value for f in PROPOSALS}
