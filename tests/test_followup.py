"""Clarifications are scoped to the buyer's unresolved requirement."""

import pytest

from desk.fields import Fact
from desk.history import merge_partial
from desk.store import Event, accept
from desk.worker import drain
from evals.inference import predict


OPENING = "غرفتين في التجمع. ميزانيتي ١١ مليون. مليون مقدم. استلام قبل ٢٠٣٠. عايز أعاين."
SCHEDULE = "٣١٠ ألف كل تلات شهور"


@pytest.mark.parametrize("marker", ["تصحيح، ", "تعديل. "])
def test_buyer_revises_one_verified_limit_and_requests_a_visit(marker):
    text = marker + "المتاح للمقدم مليون ونص، عاوز أزور الوحدة"
    revised = Fact(field="down_max", value=1500000, quote="مليون ونص", explicit_correction=True)
    visit = Fact(field="wants_visit", value=True, quote="عاوز أزور الوحدة")
    before = {"down_max": 900000}
    profile, facts = merge_partial(before, text, [revised, visit], False,
                                   fieldwise=True, model_led=True)
    assert facts == [revised, visit] and not profile["review"]
    assert profile["down_max"] == 1500000
    for message, proposals, incomplete in [
        (text, [revised, visit], True),
        (text, [revised.model_copy(update={"value": 1800000}), visit], False),
        (text, [revised, visit.model_copy(update={"explicit_correction": True})], False),
        (text + " لو القرض اتوافق عليه", [revised, visit], False),
        (text + "، مليون مقدم", [revised, visit], False),
    ]:
        result, _ = merge_partial(before, message, proposals, incomplete, fieldwise=True, model_led=True)
        assert result["review"] and result["down_max"] == before["down_max"]
    held, _ = merge_partial(before | {"review": True}, text, [revised, visit], False,
                            fieldwise=True, model_led=True, stateful=True,
                            evidence=(("مش عايز دور أرضي", []),))
    assert held["review"]


def _offline(monkeypatch):
    monkeypatch.setattr("desk.extract._live", lambda *_: {"facts": [], "unresolved": True})


def test_equivalent_model_evidence_can_be_rechecked_against_saved_peers():
    from desk.followup import question

    text = "المقدم مليون. أقصى قسط ٣١٠ ألف"
    amount = Fact(field="installment_max", value=310000, quote="٣١٠ ألف")
    deposit = Fact(field="down_max", value=1000000, quote="مليون")
    issue = question(text, [deposit, amount])
    assert issue and issue.choices == (310000,)
    assert [f.field for f in issue.peers] == ["down_max"]
    assert question(text, issue.peers) == issue
    for wrong in ([deposit, amount, amount], [deposit, amount.model_copy(update={"value": 330000})],
                  [deposit.model_copy(update={"value": 2000000})], [deposit, amount.model_copy(update={"quote": "ألف"})]):
        assert question(text, wrong) is None
    compound = Fact(field="installment_max", value=1250000, quote="مليون")
    assert question("أقصى قسط مليون وربع", [compound]) is None


def test_narrow_model_quotes_can_trigger_and_answer_the_same_question(monkeypatch):
    turn = "ميزانية الشراء ١١ مليون. أقصى قسط ٣١٠ ألف"
    items = [Fact(field="price_max", value=11000000, quote="١١ مليون"),
             Fact(field="installment_max", value=310000, quote="٣١٠ ألف")]
    monkeypatch.setattr("desk.extract._live", lambda *_: {
        "facts": [item.model_dump() for item in items], "unresolved": True})
    first, last = predict([turn, "ربع سنوي"], "hybrid", fieldwise=True)["turns"]
    assert first["clarification"] and first["question"] == "installment_max"
    assert first["fields"] == {"price_max": 11000000}
    assert last["fields"] == {"price_max": 11000000, "installment_max": 310000, "cadence": "quarterly"}


@pytest.mark.parametrize("reply,expected", [
    ("٣٢٠ ألف ربع سنوي", "ready"), ("٢٨٠ ألف ربع سنوي", "ready"),
    ("ربع سنوي", "review"), ("٢٨٠ ألف", "review"), ("٣٠٠ ألف ربع سنوي", "review"),
])
def test_two_possible_amounts_require_an_explicit_choice_and_cadence(monkeypatch, reply, expected):
    _offline(monkeypatch)
    first, final = predict([OPENING + " القسط بين ٢٨٠ ألف و٣٢٠ ألف", reply],
                           "hybrid", fieldwise=True)["turns"]
    assert first["clarification"] and first["question"] == "installment_max"
    assert final["action"] == expected


@pytest.mark.parametrize("answer,held", [(320000, False), (300000, True)])
def test_independent_answers_resolve_only_the_named_alternatives(answer, held):
    profile, _ = merge_partial(
        {"review": True}, f"{answer} ربع سنوي",
        [Fact(field="installment_max", value=answer, quote=str(answer)),
         Fact(field="cadence", value="quarterly", quote="ربع سنوي")],
        False, fieldwise=True, stateful=True, evidence=(("القسط ٢٨٠ ألف أو ٣٢٠ ألف", []),),
    )
    assert profile["review"] is held


def test_fieldwise_followup_is_scoped_to_arabic():
    from desk.followup import question

    assert question("Down payment is 1.4m. Still deciding on the viewing.") is None


@pytest.mark.parametrize("opening", ["لسه محددتش القسط", "القسط هحدده بعدين", "أقصى قسط ٣١٠ ألف"])
def test_asking_price_cannot_supply_the_buyers_limit(monkeypatch, opening):
    _offline(monkeypatch)
    text = OPENING.replace("ميزانيتي", "السعر")
    for turns in ([text + " " + opening, SCHEDULE], [text, opening, SCHEDULE]):
        assert predict(turns, "hybrid", fieldwise=True)["action"] == "review"


@pytest.mark.parametrize("opening,answer", [
    ("لسه محددتش القسط", SCHEDULE),
    ("أقصى قسط ٣١٠ ألف", "ربع سنوي"),
    ("القسط ٣١٠ ألف بالكتير", "كل ٣ شهور"),
])
def test_one_open_schedule_gets_a_specific_question(monkeypatch, opening, answer):
    _offline(monkeypatch)
    turn = OPENING + " " + opening
    first, final = predict([turn, answer], "hybrid", fieldwise=True)["turns"]
    assert first["action"] == "ask" and first["clarification"]
    assert first["question"] == "installment_max"
    assert "cadence" not in first["fields"] and "installment_max" not in first["fields"]
    assert final["action"] == "ready"
    assert final["fields"]["installment_max"] == 310_000
    assert final["fields"]["cadence"] == "quarterly"


@pytest.mark.parametrize("extra", [
    " بشرط موافقة البنك", "؟", " أو ٣٥٠ ألف", " بالدولار", " بس ده مثال",
    ". لسه محددتش المقدم", ". لازم جراج", ". عايز معاينة بالفيديو", ". القسط شهري",
])
def test_unclear_commitment_cannot_seed_a_schedule(extra, monkeypatch):
    _offline(monkeypatch)
    turn = OPENING + " أقصى قسط ٣١٠ ألف" + extra
    assert predict([turn], "hybrid", fieldwise=True)["action"] == "review"


def test_held_pair_of_requirements_needs_both_answers(monkeypatch):
    _offline(monkeypatch)
    turns = ["غرفتين في التجمع. ميزانيتي ١١ مليون. استلام قبل ٢٠٣٠. عايز أعاين.",
             "المقدم هحدده بعدين. القسط هحدده بعدين", "مليون مقدم", SCHEDULE]
    rows = predict(turns, "hybrid", fieldwise=True)["turns"]
    assert [t["action"] for t in rows] == ["ask", "review", "review", "ready"]


@pytest.mark.parametrize("held", [
    "القسط هحدده بعدين لو البنك وافق", "القسط هحدده بعدين. محتاج جراج",
    "القسط هحدده بعدين. المقدم هحدده بعدين", "القسط هحدده بعدين. موافقة البنك ضرورية",
])
def test_current_answer_cannot_erase_another_requirement(held):
    schedule = [Fact(field="installment_max", value=310000, quote="٣١٠ ألف"),
                Fact(field="cadence", value="quarterly", quote="كل تلات شهور")]
    profile, _ = merge_partial({"review": True}, SCHEDULE, schedule, False, fieldwise=True,
                               stateful=True, evidence=((held, []),))
    assert profile["review"] is True


def test_worker_assigns_quote_to_the_message_that_provided_it(db, monkeypatch):
    _offline(monkeypatch)
    monkeypatch.setenv("EXTRACT_MODE", "hybrid")
    monkeypatch.setenv("HYBRID_POLICY", "fieldwise")
    for i, text in enumerate([OPENING + " أقصى قسط ٣١٠ ألف", "ربع سنوي"]):
        accept(Event(event_id=f"turn{i}", conversation_id="buyer", text=text))
        drain(1)
    assert db.execute("SELECT status FROM conversations").fetchone() == ("ready",)
    assert db.execute("SELECT event_id, field, value FROM facts WHERE field IN "
                      "('cadence','installment_max') ORDER BY event_id").fetchall() == [
        ("turn0", "installment_max", 310000), ("turn1", "cadence", "quarterly"),
    ]


@pytest.mark.parametrize("clause,field,value,quote", [
    ("ميزانية الشراء ١٠ مليون", "price_max", 10000000, "١٠ مليون"),
    ("هبدأ بمقدم مليون وربع", "down_max", 1250000, "مقدم مليون وربع"),
    ("مليون وربع أول دفعة", "down_max", 1250000, "مليون وربع"),
    ("اخترنا التجمع الخامس", "district", "fifth_settlement", "التجمع الخامس"),
])
def test_explicit_payment_or_selection_does_not_need_another_question(clause, field, value, quote):
    from desk.proposal import supports

    fact = Fact(field=field, value=value, quote=quote)
    assert supports(clause, [fact])
    for suffix in (" لو قدرت", " بشرط", " بس لسه مش متأكد", " ولا حاجة تانية"):
        assert not supports(clause + suffix, [fact])


@pytest.mark.parametrize("clause", ["مقدرش أعدي ٣١٠ ألف كل ٣ شهور", "قدرتي في الأقساط ٣١٠ ألف كل ٣ شهور"])
def test_explicit_payment_ceiling_is_not_an_unaffordable_debt(clause):
    from desk.proposal import supports

    facts = [Fact(field="installment_max", value=310000, quote="٣١٠ ألف"),
             Fact(field="cadence", value="quarterly", quote="كل ٣ شهور")]
    assert supports(clause, facts)
    assert not supports("مقدرش أدفع ٣١٠ ألف كل ٣ شهور", facts)
    assert not supports(clause + " لو وافقوا", facts)
