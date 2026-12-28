"""The model must still justify each fact when a whole-turn check fails."""

import pytest

from desk.fieldwise import assess
from desk.fields import Fact
from desk.store import Event, accept
from desk.worker import drain
from evals.inference import predict


@pytest.mark.parametrize("clause,field,value", [
    ("Deposit confirmed at 1.35m", "down_max", 1350000),
    ("1.75m cash for the deposit", "down_max", 1750000),
    ("المتاح مقدم مليون وربع", "down_max", 1250000),
    ("الحد ١٢ مليون ونص", "price_max", 12500000),
    ("أسكن قبل ٢٠٣١", "handover_by", "2030-12-31"),
    ("Could we see a sample unit?", "wants_visit", True),
    ("ممكن نزور الشقة؟", "wants_visit", True),
])
def test_complete_clause_can_support_a_proposal(clause, field, value):
    fact = Fact(field=field, value=value, quote=clause)
    assert assess(clause, [fact]) == ([fact], False)
    wrong = False if value is True else value + 1 if isinstance(value, int) else "2031-12-31"
    assert assess(clause, [fact.model_copy(update={"value": wrong})])[1]
    assert assess(clause + " if the loan clears", [fact])[1]


@pytest.mark.parametrize("deferred,expected", [
    ("Still figuring out installments.", "ready"),
    ("Can't agree on the area yet.", "ready"),
    ("Still figuring out installments. Need a lift.", "review"),
    ("Still figuring out maintenance.", "review"),
])
def test_worker_and_evaluator_require_later_evidence(db, monkeypatch, deferred, expected):
    texts = [f"Budget 10.5m. {deferred}",
             "Two bedrooms in Fifth Settlement. 1.25m cash for the deposit. "
             "300k quarterly. Keys by 2030. Could we see a sample unit?"]
    proposals = [
        [("price_max", 10500000, "10.5m")],
        [("bedrooms", 2, "Two bedrooms"), ("district", "fifth_settlement", "Fifth Settlement"),
         ("down_max", 1250000, "1.25m"), ("installment_max", 300000, "300k"),
         ("cadence", "quarterly", "quarterly"), ("handover_by", "2030-12-31", "2030"),
         ("wants_visit", True, "see a sample unit")],
    ]

    def model(text, history, usage):
        return {"facts": [dict(field=k, value=v, quote=q) for k, v, q in proposals[texts.index(text)]],
                "unresolved": text == texts[0]}

    monkeypatch.setenv("EXTRACT_MODE", "hybrid")
    monkeypatch.setenv("HYBRID_POLICY", "fieldwise")
    monkeypatch.setattr("desk.extract._live", model)
    turns = predict(texts, "hybrid", fieldwise=True)["turns"]
    assert [t["action"] for t in turns] == ["review", expected]
    for i, text in enumerate(texts):
        accept(Event(event_id=str(i), conversation_id="buyer", text=text))
        drain(1)
    assert db.execute("SELECT status FROM conversations").fetchone() == (expected,)

@pytest.mark.parametrize("text,proposal", [
    ("Correction, three beds", Fact(field="bedrooms", value=3, quote="three beds", explicit_correction=True)),
    ("تصحيح، أوضتين", Fact(field="bedrooms", value=2, quote="أوضتين", explicit_correction=True)),
    ("ممكن أعاين مع أختي؟", Fact(field="wants_visit", value=True, quote="ممكن أعاين")),
    ("Happy to come in and look around", Fact(field="wants_visit", value=True, quote="look around")),
])
def test_correction_and_visit_scope(text, proposal):
    assert assess(text, [proposal], strict=True) == ([proposal], False)
    assert assess(text + " with financing approval", [proposal], strict=True)[1]


def test_deposit_and_remaining_installments_are_separate():
    text = "مليون دفعة أولى والباقي ٣٠٥ ألف كل ٣ شهور"
    facts = [Fact(field="down_max", value=1000000, quote="مليون دفعة أولى"),
             Fact(field="installment_max", value=305000, quote="٣٠٥ ألف"),
             Fact(field="cadence", value="quarterly", quote="كل ٣ شهور")]
    checked, review = assess(text, facts)
    assert not review and {f.field: f.value for f in checked} == {f.field: f.value for f in facts}
    assert assess("مليون دفعة أولى والباقي حسب البنك", facts[:1])[1]


def test_wrong_quote_does_not_support_visit():
    text = "Could someone show me around a three-bedroom in Fifth Settlement?"
    facts = [Fact(field="wants_visit", value=True, quote="Fifth Settlement"),
             Fact(field="district", value="fifth_settlement", quote="three-bedroom"),
             Fact(field="bedrooms", value=3, quote="show me around")]
    assert assess(text, facts, strict=True)[1]


def test_year_alone_is_not_a_price():
    fact = Fact(field="price_max", value=2029, quote="2029")
    assert assess("2029 max", [fact], strict=True) == ([], True)


@pytest.mark.parametrize("clause,values", [
    ("My husband and I need three bedrooms in Fifth Settlement. What payment plans do you have?",
     [("district", "fifth_settlement", "Fifth Settlement"), ("bedrooms", 3, "three bedrooms")]),
    ("التجمع مناسب", [("district", "fifth_settlement", "التجمع")]),
])
def test_joint_search_and_explicit_area_preference(clause, values):
    facts = [Fact(field=k, value=v, quote=q) for k, v, q in values]
    checked, review = assess(clause, facts, strict=True)
    assert not review and {f.field: f.value for f in checked} == {k: v for k, v, _ in values}
    assert assess(clause + " only with a balcony", facts, strict=True)[1]


@pytest.mark.parametrize("text,amount,frequency", [
    ("EGP 315,000 each quarter works", "315,000", "each quarter"),
    ("315k every 3 months is fine", "315k", "every 3 months"),
    ("بالنسبة للقسط آخري ٣١٥ ألف ربع سنوي", "٣١٥ ألف", "ربع سنوي"),
    ("نقدر ندفع ٣١٥ ألف كل تلات شهور", "٣١٥ ألف", "كل تلات شهور"),
])
def test_normalize_installment_context_without_changing_quotes(text, amount, frequency):
    facts = [Fact(field="installment_max", value=315000, quote=amount),
             Fact(field="cadence", value="quarterly", quote=frequency)]
    assert assess(text, facts, strict=True) == (facts, False)
    for tail in (" if approved", " for school fees", " or monthly", "؟"):
        assert assess(text + tail, facts, strict=True)[1]
    assert assess(text, [facts[0], facts[1].model_copy(update={"value": "monthly"})], strict=True)[1]


def test_joint_request_keeps_the_buyer_and_their_companion_together():
    text = "My partner and I want to book a viewing for a three-bedroom in Fifth Settlement."
    facts = [Fact(field="district", value="fifth_settlement", quote="Fifth Settlement"),
             Fact(field="bedrooms", value=3, quote="three-bedroom"),
             Fact(field="wants_visit", value=True, quote="book a viewing")]
    assert assess(text, facts, strict=True) == (facts, False)
    assert assess(text.replace("and I", "and another buyer"), facts, strict=True)[1]


def test_payment_intro_requires_immediate_schedule():
    facts = [Fact(field="installment_max", value=285000, quote="285,000"),
             Fact(field="cadence", value="quarterly", quote="per quarter")]
    assert assess("About the installments, 285,000 EGP per quarter works.", facts, strict=True) == (facts, False)
    assert assess("About the installments, 285,000 EGP deposit.", facts, strict=True)[1]


def test_emphasis_requires_preceding_verified_limit():
    price = Fact(field="price_max", value=9800000, quote="9.8m")
    assert assess("9.8m total. That's my limit.", [price], strict=True) == ([price], False)
    assert assess("That's my limit. 9.8m total.", [price], strict=True)[1]


@pytest.mark.parametrize("statement", ["290k quarterly.", "Budget 10m."])
def test_courtesy_does_not_hide_a_retraction(statement):
    assert assess(statement + " Thanks. Scratch that.", []) == ([], True)
