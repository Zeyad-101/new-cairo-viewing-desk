"""A proposal needs a supported role, exact value and no unaccounted conditions."""

import pytest

from desk.fields import Fact
from desk.fieldwise import assess
from desk.history import merge_partial
from evals.inference import predict


def fact(field, value, quote):
    return Fact(field=field, value=value, quote=quote)


SCHEDULE = [fact("installment_max", 320000, "٣٢٠ ألف"), fact("cadence", "quarterly", "كل ٣ شهور")]
PROPERTY = [fact("bedrooms", 3, "٣ غرف"), fact("district", "fifth_settlement", "التجمع الخامس")]
VISIT = fact("wants_visit", True, "أعاين")


def test_affirmation_and_visit_keep_their_shared_clause():
    visit = fact("wants_visit", True, "عايز أشوف الشقة")
    request = "أيوه، عايز أشوف الشقة مع مراتي"
    assert assess(request, [visit], strict=True) == ([visit], False)
    assert assess(request + "، بس لو البنك وافق", [visit], strict=True)[1]


@pytest.mark.parametrize("span", [
    "بين ٢٤٠ و٣٢٠ ألف كل ٣ شهور",
    "محتار بين ٢٤٠ ألف و٣٢٠ ألف كل ٣ شهور",
    "محتار بين ٢٤٠ ألف، و٣٢٠ ألف كل ٣ شهور",
    "وبين ٢٤٠ و٣٢٠ ألف كل ٣ شهور",
    "بين ٢٤٠ ألف, و ٣٢٠ ألف كل ٣ شهور",
])
@pytest.mark.parametrize("proposed", [[], SCHEDULE])
def test_range_endpoint_never_becomes_a_confirmed_schedule(span, proposed):
    accepted, held = assess(span + "، ممكن أعاين؟", [*proposed, VISIT])
    assert held
    assert accepted == [VISIT]


@pytest.mark.parametrize("text,proposal", [
    ("أقدر أجي أعاين الشقة بعد الشغل؟", [VISIT]),
    ("ممكن أعاين مع والدتي؟", [VISIT]),
    ("عاوز أعاين في التجمع الخامس شقة ٣ غرف يوم السبت", [VISIT, *PROPERTY]),
    ("محتاج أعاين حاجة ٣ غرف في التجمع الخامس", [VISIT, *PROPERTY]),
    ("في حاجة ٣ غرف في التجمع الخامس؟", PROPERTY),
    ("ممكن أعاين مع مراتي يوم الجمعة؟", [VISIT]),
    ("أنا معايا مليون ومية ألف دفعة أولى و٣٢٠ ألف كل ٣ شهور", [
        fact("down_max", 1100000, "مليون ومية ألف"), *SCHEDULE]),
    ("تسليم قبل ٢٠٣٠ وأقصى قسط ٣٢٠ ألف كل ٣ شهور", [
        fact("handover_by", "2029-12-31", "قبل ٢٠٣٠"), *SCHEDULE]),
    ("بالنسبة للأقساط ٣٢٠ ألف كل ٣ شهور ماشي", SCHEDULE),
    ("أقصى قسط ٣٢٠ ألف جنيه كل ٣ شهور", SCHEDULE),
    ("كل ٣ شهور أقدر أسدد ٣٢٠ ألف", SCHEDULE),
    ("إجمالي تمن الشقة ١١ مليون بالكتير", [fact("price_max", 11000000, "١١ مليون")]),
])
def test_supported_roles_compose_without_changing_quotes(text, proposal):
    accepted, held = assess(text, proposal, strict=True)
    assert not held and set(accepted) == set(proposal)
    for extra in (" بس لازم شرفة", " بشرط موافقة البنك", " مش أكيد", " أونلاين", " بعد ما أبيع"):
        assert assess(text + extra, proposal, strict=True)[1]


@pytest.mark.parametrize("text,proposal", [
    ("أنا معايا مليون ومية ألف دفعة أولى", [fact("down_max", 1000000, "مليون")]),
    ("إجمالي تمن الشقة ١١ مليون بالكتير", [fact("down_max", 11000000, "١١ مليون")]),
    ("قسط ٣٢٠ ألف كل ٣ شهور ماشي", [SCHEDULE[0], fact("cadence", "monthly", "كل ٣ شهور")]),
    ("بالنسبة للأقساط ٣٢٠ ألف كل ٣ شهور؟", SCHEDULE),
    ("أقصى قسط ٣٢٠ ألف دولار كل ٣ شهور", SCHEDULE),
    ("أخويا مرتاح مع قسط ٣٢٠ ألف كل ٣ شهور", SCHEDULE),
    ("كل ٣ شهور أقدر أسدد ٣٢٠ ألف أو ٣٥٠ ألف", SCHEDULE),
    ("كل ٣ شهور أقدر أسدد ٣٢٠ ألف", SCHEDULE[:1]),
    ("عاوز أعاين حاجة ٣ غرف في التجمع الخامس", [VISIT]),
    ("مش عاوز أعاين في التجمع الخامس شقة ٣ غرف", [VISIT, *PROPERTY]),
    ("عاوز أعاين في التجمع الخامس شقة ٣ غرف", [VISIT, PROPERTY[1], fact("bedrooms", 2, "٣ غرف")]),
])
def test_disputed_or_unaccounted_meaning_stays_held(text, proposal):
    assert assess(text, proposal, strict=True)[1]


@pytest.mark.parametrize("unresolved,expected", [(False, "ready"), (True, "review")])
def test_verbatim_schedule_and_visit_reach_routing_only_when_resolved(monkeypatch, unresolved, expected):
    opening = "غرفتين في التجمع. ميزانيتي ١١ مليون. مليون مقدم. استلام قبل ٢٠٣٠."
    reply = "كل ٣ شهور أقدر أسدد ٣٢٠ ألف. ممكن أعاين مع والدتي؟"
    monkeypatch.setattr("desk.extract._live", lambda *_: {
        "facts": [f.model_dump() for f in [*SCHEDULE, VISIT]], "unresolved": unresolved})
    before, after = predict([opening, reply], "hybrid", fieldwise=True)["turns"]
    assert before["action"] == "ask"
    assert after["action"] == expected


@pytest.mark.parametrize("hold,review", [
    ("لسه محددتش القسط", False),
    ("لسه محددتش القسط. لازم يكون فيه جراج", True),
    ("لسه محددتش المقدم", True),
    ("لسه محددتش القسط لو البنك وافق", True),
])
def test_only_the_explicit_deferred_role_can_be_released(hold, review):
    profile, _ = merge_partial({"review": True}, "كل ٣ شهور أقدر أسدد ٣٢٠ ألف", SCHEDULE, False,
                               fieldwise=True, stateful=True, evidence=((hold, []),))
    assert profile["review"] is review


@pytest.mark.parametrize("held,expected", [
    ("لسه محددتش القسط", "ready"),
    ("لسه محددتش القسط. لسه محددتش المقدم", "review"),
    ("لسه محددتش القسط. لازم جراج", "review"),
])
def test_resolved_schedule_after_deferred_turn(monkeypatch, held, expected):
    opening = "غرفتين في التجمع. ميزانيتي ١١ مليون. مليون مقدم. استلام قبل ٢٠٣٠. عايز أعاين."
    reply = "كل ٣ شهور أقدر أسدد ٣٢٠ ألف"
    monkeypatch.setattr("desk.extract._live", lambda text, *_: {
        "facts": [f.model_dump() for f in SCHEDULE] if text == reply else [],
        "unresolved": text != reply})
    rows = predict([opening, held, reply], "hybrid", fieldwise=True)["turns"]
    assert [row["action"] for row in rows] == ["ask", "review", expected]


@pytest.mark.parametrize("condition,expected", [("", "ready"), (". لازم جراج", "review")])
def test_worker_reloads_the_held_requirement_before_release(db, monkeypatch, condition, expected):
    from desk.store import Event, accept
    from desk.worker import drain

    monkeypatch.setenv("EXTRACT_MODE", "hybrid")
    monkeypatch.setenv("HYBRID_POLICY", "fieldwise")
    opening = "غرفتين في التجمع. ميزانيتي ١١ مليون. مليون مقدم. استلام قبل ٢٠٣٠. عايز أعاين."
    reply = "كل ٣ شهور أقدر أسدد ٣٢٠ ألف"
    monkeypatch.setattr("desk.extract._live", lambda text, *_: {
        "facts": [f.model_dump() for f in SCHEDULE] if text == reply else [],
        "unresolved": text != reply})
    for i, message in enumerate((opening, "لسه محددتش القسط" + condition, reply)):
        accept(Event(event_id=f"event-{i}", conversation_id="buyer", text=message))
        drain(1)
        if i == 1:
            assert db.execute("SELECT status FROM conversations").fetchone() == ("review",)
    assert db.execute("SELECT status FROM conversations").fetchone() == (expected,)
    if expected == "ready":
        assert dict(db.execute(
            "SELECT field, evidence FROM facts WHERE field IN ('cadence', 'installment_max')"
        ).fetchall()) == {"cadence": "كل ٣ شهور", "installment_max": "٣٢٠ ألف"}
