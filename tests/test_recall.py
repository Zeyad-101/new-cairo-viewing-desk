"""Closed Arabic replies can settle a delivered question without borrowing evidence."""

import pytest

from desk.clarification import Issue
from desk.fields import Fact
from desk.ready_evidence import confirms, deferred
from desk.recovery import apply_step, plan
from evals.inference import predict


@pytest.mark.parametrize("text,field,value", [
    ("حد الشراء ١٠٢٥٠٠٠٠ جنيه", "price_max", 10250000),
    ("٢ غرفة نوم", "bedrooms", 2),
    ("شقة ٣ أوضة نوم", "bedrooms", 3),
    ("شايل مليون ومية ألف للمقدم", "down_max", 1100000),
])
def test_whole_clause_limit_and_count_variants(text, field, value):
    assert confirms(text, [Fact(field=field, value=value, quote=text)])
    assert not confirms(text, [Fact(field=field, value=value + 1, quote=text)])
    assert not confirms(text + " لو البنك وافق", [Fact(field=field, value=value, quote=text)])


@pytest.mark.parametrize("text,field", [
    ("لسه ما قررتش القسط", "installment_max"),
    ("مش محدد المقدم دلوقتي", "down_max"),
    ("هشوف موضوع المعاينة", "wants_visit"),
])
def test_only_named_deferrals_count_as_pending(text, field):
    assert deferred(text) == Issue(field, (), [], text)
    assert deferred(text + " بعد موافقة البنك") is None


@pytest.mark.parametrize("pending,reply,expected", [
    ("المقدم", "شايل مليون ومية ألف للمقدم", {"down_max": 1100000}),
    ("القسط", "آخري ٣٠٥ ألف كل تلات شهور", {"installment_max": 305000, "cadence": "quarterly"}),
    ("المعاينة", "عاوز أزور الوحدة", {"wants_visit": True}),
    ("الميزانية", "حد الشراء ١٠ مليون وربع", {"price_max": 10250000}),
])
def test_full_short_answer_is_rechecked_at_commit(pending, reply, expected):
    text = "غرفتين. لسه محددتش " + pending
    flags = dict(selective=True, fieldwise=True, stateful=True)
    step = plan(reply, [{"text": text}], None, False, True, **flags)
    assert step and not step.asking and step.local
    assert {f.field: f.value for f in step.local} == expected
    for answer, held in [(reply, False), (reply + " لو الميزانية تسمح", True)]:
        result, accepted = apply_step({"bedrooms": 2}, answer, step.local, False, step, text, **flags)
        assert result["review"] is held
        assert accepted == ([] if held else step.local)


def test_independent_schedule_reply_is_verified_before_requesting_model(monkeypatch):
    monkeypatch.setattr("desk.extract._live", lambda *_: {"facts": [], "unresolved": True})
    text = "كل ٣ شهور هقدر أدفع ٢٩٧ ألف"
    for answer in (text, text + " لو القرض اتقبل", text + " و٣٢٠ ألف كمان"):
        final = predict(["غرفتين", answer], "hybrid", fieldwise=True)["turns"][-1]
        if answer == text:
            assert final["action"] == "ask"
            assert final["fields"]["installment_max"] == 297000
            assert final["fields"]["cadence"] == "quarterly"
        else:
            assert final["action"] == "review"


@pytest.mark.parametrize("text", [
    "السعر ١١ مليون", "١١ مليون للشقة", "مليون وربع للمقدم؟", "أقصى قسط ٢٠٢٧",
    "٢ ألف ربع سنوي", "٢١٠٠ مقدم", "١٩٩٩ كل شهر",
    "عاوز أزور الوحدة أونلاين", "عاوز أزور الوحدة لو موافقين",
    "كل شهر ٣٠٠ ألف أو كل ٣ شهور", "شايل مليون للمقدم ومليون للمطبخ",
])
def test_uncertain_or_listing_only_replies_do_not_bypass_the_model(text):
    from desk.egyptian import standalone

    assert standalone(text) == []


@pytest.mark.parametrize("amount", [250000, 350000])
def test_correction_can_revise_both_parts_of_a_single_payment(amount):
    from desk.history import merge_partial

    text = f"تعديل. أقدر أسدد {amount} كل تلات شهور. عايز أعاين"
    facts = [Fact(field="cadence", value="quarterly", quote="كل تلات شهور", explicit_correction=True),
             Fact(field="installment_max", value=amount, quote=str(amount), explicit_correction=True),
             Fact(field="wants_visit", value=True, quote="عايز أعاين")]
    original = {"installment_max": 300000, "cadence": "monthly"}
    for message, held in [(text, False), (text + " لو وافقوا", True),
                          (text.replace(str(amount), "210000"), True),
                          (text.replace("كل تلات شهور", "شهري"), True)]:
        after, _ = merge_partial(original, message, facts, False, fieldwise=True, model_led=True)
        assert after["review"] is held
        assert after["installment_max"] == (300000 if held else amount)
        assert after["cadence"] == ("monthly" if held else "quarterly")


def test_contracted_deposit_correction_requires_exact_local_evidence():
    from desk.history import merge_partial

    fact = Fact(field="down_max", value=1250000, quote="المقدم مليون وربع", explicit_correction=True)
    for text, held in [("تصحيح، المتاح للمقدم مليون وربع", False),
                       ("تصحيح، المتاح للمقدم مليون ونص", True),
                       ("تصحيح، المتاح للمقدم مليون وربع لو وافقوا", True)]:
        result, saved = merge_partial({"down_max": 950000}, text, [fact], False,
                                      fieldwise=True, model_led=True)
        assert result["review"] is held
        assert all(f.quote in text for f in saved)
        assert result["down_max"] == (950000 if held else 1250000)
