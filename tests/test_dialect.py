"""Egyptian Arabic evidence in the field-level policy and its worker."""

import pytest

from desk.fields import Fact
from desk.fieldwise import assess
from desk.store import Event, accept
from desk.worker import drain
from evals.inference import predict


def fact(key, value, quote):
    return Fact(field=key, value=value, quote=quote)


@pytest.mark.parametrize("text,items", [
    ("ميزانيتي ١٠ مليون والمتاح مقدم مليون وربع",
     [("price_max", 10000000, "ميزانيتي ١٠ مليون"), ("down_max", 1250000, "المتاح مقدم مليون وربع")]),
    ("مقدمي مليون ومتين ألف بس", [("down_max", 1200000, "مليون ومتين ألف")]),
    ("احجزلي معاينة", [("wants_visit", True, "احجزلي معاينة")]),
    ("عاوزة اشوف الشقه على الطبيعة", [("wants_visit", True, "اشوف الشقه")]),
    ("ممكن تيجوا ترتبولي معاينة؟", [("wants_visit", True, "ترتبولي معاينة")]),
    ("مش مهتمة بالمعاينة حاليا", [("wants_visit", False, "مش مهتمة بالمعاينة")]),
    ("أنا بدور في التجمع الخامس على شقة تلات أوض",
     [("bedrooms", 3, "تلات أوض"), ("district", "fifth_settlement", "التجمع الخامس")]),
    ("استلام بحد اقصى ٢٠٢٩", [("handover_by", "2029-12-31", "٢٠٢٩")]),
    ("القسط بتاعي ٣١٠ ألف كل تلات شهور بالكتير",
     [("installment_max", 310000, "٣١٠ ألف"), ("cadence", "quarterly", "كل تلات شهور")]),
])
def test_literal_dialect_evidence(text, items):
    facts = [fact(*row) for row in items]
    accepted, held = assess(text, facts, strict=True)
    assert not held
    assert {f.field: f.value for f in accepted} == {k: v for k, v, _ in items}
    assert all(f.quote in text for f in accepted)
    for suffix in (" لو وافق البنك", " بشرط جراج", " أو حاجة تانية", " مش أكيد"):
        assert assess(text + suffix, facts, strict=True)[1]


@pytest.mark.parametrize("year,deadline,expected", [
    ("٢٠٢٨", "2027-12-31", "no_match"),
    ("٢٠٣٠", "2029-12-31", "ready"),
])
def test_before_year_is_exclusive_in_worker_and_replay(db, monkeypatch, year, deadline, expected):
    text = f"عايز شقة غرفتين في التجمع. ميزانيتي ١٠ مليون والمتاح مقدم مليون وربع. ٣٠٠ ألف ربع سنوي. نستلم قبل {year}. احجزلي معاينة."
    facts = [
        fact("district", "fifth_settlement", "التجمع"), fact("bedrooms", 2, "غرفتين"),
        fact("price_max", 10000000, "١٠ مليون"), fact("down_max", 1250000, "مليون وربع"),
        fact("installment_max", 300000, "٣٠٠ ألف"), fact("cadence", "quarterly", "ربع سنوي"),
        fact("handover_by", f"{int(year)}-12-31", f"قبل {year}"), fact("wants_visit", True, "احجزلي معاينة"),
    ]
    monkeypatch.setenv("EXTRACT_MODE", "hybrid")
    monkeypatch.setenv("HYBRID_POLICY", "fieldwise")
    monkeypatch.setattr("desk.extract._live", lambda *_: {
        "facts": [f.model_dump() for f in facts], "unresolved": False})
    row, = predict([text], "hybrid", fieldwise=True)["turns"]
    assert row["fields"].get("handover_by") == deadline
    assert row["action"] == expected
    accept(Event(event_id="one", conversation_id="case", text=text))
    drain(1)
    assert db.execute("SELECT status FROM conversations").fetchone() == (expected,)
    assert db.execute("SELECT value, evidence FROM facts WHERE field='handover_by'").fetchone() == (
        deadline, f"قبل {year}")


def test_archive_check_rejects_current_package():
    from scripts.compare_previous import compare

    with pytest.raises(SystemExit, match="c5631a3"):
        compare(egyptian=True)


@pytest.mark.parametrize("text,items", [
    ("عايزه شقه اوضتين في التجمع الخامس", [("district", "fifth_settlement", "التجمع الخامس"), ("bedrooms", 2, "اوضتين")]),
    ("بندور على شقة تلات اوض نوم ف التجمع", [("district", "fifth_settlement", "التجمع"), ("bedrooms", 3, "تلات اوض نوم")]),
    ("ميزانيتنا حداشر مليون ونص بالكتير", [("price_max", 11500000, "حداشر مليون ونص")]),
    ("معايا للمقدم مليون وتلتمية ألف", [("down_max", 1300000, "مليون وتلتمية ألف")]),
    ("اقدر اقسط ٢٨٠ الف كل ٣ شهور", [("installment_max", 280000, "٢٨٠ الف"), ("cadence", "quarterly", "كل ٣ شهور")]),
    ("كل تلات شهور اقدر ادفع ٣١٥ الف", [("installment_max", 315000, "٣١٥ الف"), ("cadence", "quarterly", "كل تلات شهور")]),
    ("هقدر ادفع في الشهر ١١٠ ألف", [("installment_max", 110000, "١١٠ ألف"), ("cadence", "monthly", "في الشهر")]),
    ("احجزولي زيارة", [("wants_visit", True, "احجزولي زيارة")]),
    ("ممكن نحجز معاينة أنا وأخويا؟", [("wants_visit", True, "نحجز معاينة")]),
])
def test_dialect_forms_validate_every_value(text, items):
    facts = [fact(*row) for row in items]
    accepted, held = assess(text, facts, strict=True)
    assert not held and {f.field: f.value for f in accepted} == {k: v for k, v, _ in items}
    for i, original in enumerate(facts):
        wrong = {"cadence": "monthly" if original.value == "quarterly" else "quarterly",
                 "wants_visit": False}.get(original.field)
        change = ({"quote": "في"} if original.field == "district" else
                  {"value": wrong if wrong is not None else original.value + 1})
        disputed = facts.copy()
        disputed[i] = original.model_copy(update=change)
        assert assess(text, disputed, strict=True)[1]
    for suffix in (" لو البنك وافق", " يمكن", " أو أكتر", " للمدارس", " بعد بيع شقتي"):
        assert assess(text + suffix, facts, strict=True)[1]


@pytest.mark.parametrize("quote", ["٢٠٣٠", "قبل ٢٠٢٩", "قبل", "سنة ٢٠٣٠"])
def test_date_repair_requires_the_actual_before_phrase(quote):
    from desk.egyptian import exclusive_year

    proposal = [fact("handover_by", "2030-12-31", quote)]
    assert exclusive_year(["نستلم قبل ٢٠٣٠"], proposal) == proposal


@pytest.mark.parametrize("tail", [
    "احجزلي معاينة لو وافق البنك", "احجزلي معاينة بس لازم جراج", "عايزه اشوف الشقه أونلاين",
    "احجزلي معاينة. لازم جنينة خاصة.", "ممكن أشوف فيديو للشقة؟", "مش عايز أعاين",
    "عايز صور بس مش معاينة", "عايز أعاين بس لسه مش متأكد", "احجزلي معاينة بشرط تسليم فوري",
    "يمكن أعاين لو قسط أقل", "هل المعاينة أونلاين؟", "ينفع معاينة عن بعد؟",
    "ينفع معاينة افتراضية؟", "ممكن أعاين اونلاين؟", "ينفع أشوف الشقة على زووم؟",
    "عايز أعاين بس لازم مكان للعربية", "ممكن أعاين بس لسه هسأل البنك؟",
    "ينفع معاينة بالفيديو؟", "ممكن أشوف الشقة بالصور؟", "ممكن أعاين عالزووم؟",
    "ينفع أعاين بالواتساب؟", "عايز أعاين من البيت", "ممكن أعاين عالنت؟",
    "ممكن أعاين بس مقدرش ادفع دلوقتي", "ينفع أشوف الوحدة عبر بث مباشر؟",
    "ينفع معاينة من خلال مكالمة؟",
])
def test_unsupported_visit_conditions_never_release_a_buyer(monkeypatch, tail):
    first = "غرفتين في التجمع. ميزانيتي ١١ مليون. مليون مقدم. ٣٠٠ ألف ربع سنوي. استلام قبل ٢٠٣٠."
    monkeypatch.setattr("desk.extract._live", lambda *_: {
        "facts": [fact("wants_visit", True, tail).model_dump()], "unresolved": False})
    before, after = predict([first, tail], "hybrid", fieldwise=True)["turns"]
    assert before["question"] == "wants_visit"
    assert after["action"] != "ready"
