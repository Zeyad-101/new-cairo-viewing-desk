"""Validate complete Egyptian Arabic payment statements before releasing a viewing."""

import pytest

from desk.fields import Fact
from desk.fieldwise import assess
from evals.inference import predict


def price(value=9_800_000, quote="٩ مليون و٨٠٠ ألف"):
    return Fact(field="price_max", value=value, quote=quote)


def payment(value=290_000, cadence="quarterly"):
    return [
        Fact(field="installment_max", value=value, quote="٢٩٠ ألف كل تلات شهور"),
        Fact(field="cadence", value=cadence, quote="كل تلات شهور"),
    ]


@pytest.mark.parametrize("text,proposal", [
    ("الحد ٩ مليون و٨٠٠ ألف للشقة كلها", [price()]),
    ("ميزانيتنا ١١ مليون للوحده كلها", [price(11_000_000, "١١ مليون")]),
    ("٢٩٠ ألف كل تلات شهور أقدر عليهم", payment()),
    ("٢٩٠ ألف كل تلات شهور نقدر عليهم", payment()),
    ("١٠٠ ألف شهري هقدر عليهم", [
        Fact(field="installment_max", value=100_000, quote="١٠٠ ألف"),
        Fact(field="cadence", value="monthly", quote="شهري"),
    ]),
])
def test_complete_payment_evidence(text, proposal):
    assert assess(text, proposal, strict=True) == (proposal, False)
    for tail in (" لو البنك وافق", " مش متأكد", " أو أكتر", " بس بعد بيع شقتي", "؟"):
        assert assess(text + tail, proposal, strict=True)[1]


@pytest.mark.parametrize("text,proposal", [
    ("الحد ٩ مليون و٨٠٠ ألف للشقة كلها", [price(9_900_000)]),
    ("الحد ٩ مليون و٨٠٠ ألف للشقة كلها", [price(9_000_000, "٩ مليون")]),
    ("الحد ٩ مليون و٨٠٠ ألف للشقة كلها", [price(9_800_000, "٨٠٠ ألف")]),
    ("الحد الأدنى ٩ مليون و٨٠٠ ألف للشقة كلها", [price()]),
    ("السعر ٩ مليون و٨٠٠ ألف للشقة كلها", [price()]),
    ("الحد ٩ مليون و٨٠٠ ألف للمقدم", [price()]),
    ("٢٩٠ ألف كل تلات شهور أقدر عليهم", payment(cadence="monthly")),
    ("٢٩٠ ألف كل تلات شهور أقدر عليهم", payment(390_000)),
    ("٢٩٠ ألف كل تلات شهور أقدر عليهم", payment()[:1]),
    ("٢٩٠ ألف كل تلات شهور مش هقدر عليهم", payment()),
    ("٢٩٠ ألف كل تلات شهور أخويا يقدر عليهم", payment()),
])
def test_unsupported_amount_or_schedule_stays_on_hold(text, proposal):
    assert assess(text, proposal, strict=True) == ([], True)


# Unit A requires (9,800,000 - 980,000) / 32 = 275,625 EGP per quarter.
@pytest.mark.parametrize("cap,limit,amount,expected", [
    ("٩ مليون و٨٠٠ ألف", 9_800_000, 275_625, "ready"),
    ("٩ مليون و٨٠٠ ألف", 9_800_000, 275_624, "no_match"),
    ("٩٧٩٩٩٩٩", 9_799_999, 275_625, "no_match"),
])
def test_affordability_boundary_across_turns(monkeypatch, cap, limit, amount, expected):
    first = f"مسا الخير، عايزين أوضتين في التجمع الخامس. الحد {cap} للشقة كلها. المقدم ٩٨٠ ألف."
    last = f"{amount} كل تلات شهور أقدر عليهم. استلام آخر ٢٠٢٨ بالكتير. ينفع نشوف الشقة؟"
    proposals = {
        first: [Fact(field="district", value="fifth_settlement", quote="التجمع الخامس"),
                Fact(field="bedrooms", value=2, quote="أوضتين"), price(limit, cap),
                Fact(field="down_max", value=980_000, quote="المقدم ٩٨٠ ألف")],
        last: [Fact(field="installment_max", value=amount, quote=str(amount)),
               Fact(field="cadence", value="quarterly", quote="كل تلات شهور"),
               Fact(field="handover_by", value="2028-12-31", quote="آخر ٢٠٢٨"),
               Fact(field="wants_visit", value=True, quote="ينفع نشوف الشقة؟")],
    }
    monkeypatch.setattr("desk.extract._live", lambda text, *_: {
        "facts": [f.model_dump() for f in proposals[text]], "unresolved": False})
    before, after = predict([first, last], "hybrid", fieldwise=True)["turns"]
    assert before["action"] == "ask"
    assert after["action"] == expected
