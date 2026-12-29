"""Verified requirements can resolve a deferral, never an independent condition."""

import pytest

from desk.egyptian import standalone
from desk.fields import Fact
from desk.ready_evidence import confirms, deferred
from evals.inference import predict


@pytest.mark.parametrize("part,expected", [
    ("أقدر أدفع في الشقة كلها ١١ مليون وربع", {"price_max": 11250000}),
    ("السقف بتاعي للشقة ١٠ مليون", {"price_max": 10000000}),
    ("مليون وربع جاهزين للمقدم", {"down_max": 1250000}),
    ("أقدر أدفع مقدم مليون ونص", {"down_max": 1500000}),
    ("حدي في القسط ٣٠٠ ألف كل ٣ شهور", {"installment_max": 300000, "cadence": "quarterly"}),
    ("القسط كل ربع سنة ٣١٠ ألف", {"installment_max": 310000, "cadence": "quarterly"}),
    ("بدفع كل شهر لحد ٩٨ ألف", {"installment_max": 98000, "cadence": "monthly"}),
    ("أقصى ميعاد للتسليم آخر ٢٠٣١", {"handover_by": "2031-12-31"}),
    ("التسليم لحد نهاية ٢٠٢٨", {"handover_by": "2028-12-31"}),
    ("لازم أستلم قبل ٢٠٣١", {"handover_by": "2030-12-31"}),
])
def test_short_answer_requires_exact_role_and_a_complete_clause(part, expected):
    facts = standalone(part)
    assert {f.field: f.value for f in facts} == expected
    assert all(f.quote in part for f in facts)
    assert confirms(part, facts)
    for extra in (" لو البنك وافق", "؟", " ومصاريف تانية", " بشرط الجراج"):
        assert not standalone(part + extra)
        assert not confirms(part + extra, facts)


@pytest.mark.parametrize("text,field", [
    ("مش عارف القسط يكون كام لسه", "installment_max"),
    ("المقدم لسه بحسبه", "down_max"),
    ("لسه مش متفقين على المقدم", "down_max"),
    ("هأكدلك آخر ميعاد للتسليم", "handover_by"),
    ("لسه هقرر ميعاد الاستلام", "handover_by"),
])
def test_pending_requirements_have_only_one_named_topic(text, field):
    issue = deferred(text)
    assert issue and issue.field == field and not issue.choices
    assert deferred(text + " لو البنك وافق") is None


@pytest.mark.parametrize("part,expected", [
    ("تلات غرف للنوم", {"bedrooms": 3}),
    ("بتفرج على شقق أوضتين في التجمع", {"bedrooms": 2, "district": "fifth_settlement"}),
    ("يناسبني في التجمع ٣ أوض نوم", {"bedrooms": 3, "district": "fifth_settlement"}),
])
def test_full_room_statement_is_required(part, expected):
    facts = [Fact(field=k, value=v, quote=part) for k, v in expected.items()]
    assert confirms(part, facts)
    assert not confirms("كان " + part, facts)
    assert not confirms(part + " بس لازم بلكونة", facts)


@pytest.mark.parametrize("part", [
    "بدفع كل شهر ٩٨ ألف", "بدفع كل شهر لحد ٩٨ ألف قسط قديم",
    "بدفع للبنك كل شهر لحد ٩٨ ألف", "بدفع إيجار كل شهر لحد ٩٨ ألف",
    "مليون ونص جاهزين للصيانة", "صاحبي يقدر يدفع في الشقة كلها ١٣ مليون",
    "استلام بعد نهاية ٢٠٣٠", "أستلم قبل آخر ٢٠٣٠",
])
def test_other_expenses_and_uncertain_deadlines_are_not_independent_answers(part):
    assert not standalone(part)


@pytest.mark.parametrize("condition,expected", [
    ("", "ready"), (" لو القرض اتقبل", "review"), ("، لازم جراج", "review")
])
def test_dual_deferral_requires_both_verified_answers(monkeypatch, condition, expected):
    monkeypatch.setattr("desk.extract._live", lambda *_: {"facts": [], "unresolved": True})
    first = ("غرفتين في التجمع. ميزانيتي ١١ مليون. استلام قبل ٢٠٣٠. "
             "عايز أعاين. المقدم والقسط لسه بحسبهم" + condition)
    turns = predict([first, "مليون وربع جاهزين للمقدم", "القسط كل ربع سنة ٣١٠ ألف"],
                    "hybrid", fieldwise=True)["turns"]
    assert [t["action"] for t in turns] == ["review", "review", expected]


@pytest.mark.parametrize("maybe", ["جايز", "يمكن", "احتمال"])
def test_tentative_deadline_is_not_a_confirmed_constraint(maybe):
    from desk.fieldwise import assess

    text = f"{maybe} نحتاج نستلم قبل ٢٠٣١"
    deadline = Fact(field="handover_by", value="2030-12-31", quote="قبل ٢٠٣١")
    assert assess(text, [deadline]) == ([], True)


def test_uncertain_response_can_update_a_verified_deadline_but_cannot_release_review():
    from desk.history import merge_partial

    before = {"handover_by": "2028-12-31"}
    text = "تعديل. لازم أستلم قبل ٢٠٣٢، ممكن نحدد ميعاد معاينة؟"
    date = Fact(field="handover_by", value="2032-12-31", quote="قبل ٢٠٣٢", explicit_correction=True)
    visit = Fact(field="wants_visit", value=True, quote="نحدد ميعاد معاينة؟")
    for message, expected in [(text, "2031-12-31"), (text + " لو وافق البنك", "2028-12-31"),
                              (text.replace("قبل", "بعد"), "2028-12-31"),
                              (text.replace("تعديل. ", ""), "2028-12-31")]:
        result, saved = merge_partial(before, message, [date, visit], True,
                                      fieldwise=True, model_led=True)
        assert result["review"] and result["handover_by"] == expected
        if expected != before["handover_by"]:
            assert [f.field for f in saved] == ["handover_by"]
