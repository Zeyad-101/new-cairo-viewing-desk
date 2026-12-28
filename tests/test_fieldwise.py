"""Partial evidence can update the profile without releasing the review."""

import pytest

from desk.fields import Fact
from desk.store import Event, accept
from desk.worker import drain
from evals.inference import predict


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setenv("EXTRACT_MODE", "hybrid")
    monkeypatch.setenv("HYBRID_POLICY", "fieldwise")
    monkeypatch.setattr("desk.extract._live", lambda *_: {"facts": [], "unresolved": True})


def run(*texts):
    return predict(list(texts), "hybrid", fieldwise=True)["turns"]


@pytest.mark.parametrize("text,expected", [
    ("Budget 10m. Must include a garage. 1m upfront.", {"price_max": 10000000, "down_max": 1000000}),
    ("مليون مقدم. لازم مخزن. ٣٠٠ ألف كل ٣ شهور.",
     {"down_max": 1000000, "installment_max": 300000, "cadence": "quarterly"}),
    ("Budget 10m. Budget 9m. Two bedrooms.", {"bedrooms": 2}),
    ("Budget 10m. 1m upfront if approved.", {"price_max": 10000000}),
    ("Budget 10m. 300k quarterly. 290k monthly.", {"price_max": 10000000}),
    ("1m down. Budget 10m is a mistake.", {"down_max": 1000000}),
    ("1m down. Is 310k quarterly possible?", {"down_max": 1000000}),
    ("1m down. 300k quarterly. Actually monthly.", {"down_max": 1000000}),
    ("Budget 10m. Not sure about my budget. 1m upfront.", {"down_max": 1000000}),
])
def test_partial_values(text, expected):
    from desk.fieldwise import assess

    facts, review = assess(text, [])
    assert review and {f.field: f.value for f in facts} == expected
    assert all(f.quote in text for f in facts)


def test_unsupported_proposal_does_not_invalidate_distinct_fact():
    from desk.fieldwise import assess

    invented = Fact(field="price_max", value=9000000, quote="Budget 10m")
    facts, review = assess("Budget 10m. 1m down. Only with a pool.", [invented])
    assert review and {f.field for f in facts} == {"down_max"}


def test_recover_after_several_partial_answers():
    rows = run("Not sure about my budget. Not sure about my deposit.",
               "Budget 10m. Not sure about my deposit.", "1m down")
    assert [r["action"] for r in rows] == ["review", "review", "ask"]
    assert rows[1]["fields"] == {"price_max": 10000000}
    assert rows[2]["fields"] == {"price_max": 10000000, "down_max": 1000000}


def test_independent_updates_cannot_discharge_unknown_condition():
    rows = run("Two bedrooms. Must include a garden.", "1m down. 300k quarterly. Budget 10m.")
    assert [r["action"] for r in rows] == ["review", "review"]
    assert rows[-1]["fields"] == {"bedrooms": 2, "down_max": 1000000, "price_max": 10000000,
                                  "installment_max": 300000, "cadence": "quarterly"}


def test_worker_persists_only_independent_evidence(db):
    texts = ["Budget 10m. Must include a garden.", "1m down. 300k quarterly. Only with a pool."]
    for i, text in enumerate(texts):
        accept(Event(event_id=str(i), conversation_id="one", text=text))
        assert drain(1)["review"] == 1
    facts = db.execute("SELECT event_id, field, evidence FROM facts").fetchall()
    assert {(e, k) for e, k, _ in facts} == {
        ("0", "price_max"), ("1", "down_max"), ("1", "installment_max"), ("1", "cadence")}
    assert all(q in texts[int(e)] for e, _, q in facts)
    assert db.execute("SELECT count(*) FROM messages").fetchone() == (0,)


def test_direct_reply_saves_safe_details_and_keeps_unresolved_condition(db):
    texts = ["Not sure about my budget", "10m. 1m down. Must include parking."]
    rows = run(*texts)
    assert [r["action"] for r in rows] == ["ask", "review"]
    assert rows[1]["fields"] == {"price_max": 10000000, "down_max": 1000000}
    for i, text in enumerate(texts):
        accept(Event(event_id=str(i), conversation_id="one", text=text))
        drain(1)
    assert db.execute("SELECT status FROM conversations").fetchone() == ("review",)
    assert db.execute("SELECT event_id, field FROM facts ORDER BY field").fetchall() == [
        ("1", "down_max"), ("1", "price_max")]


@pytest.mark.parametrize("suffix", [
    ", if approved.", ". Actually 9m.", ". Or maybe 9m.", ". I cannot afford that.",
    ". Pending mortgage approval.", ". That was wrong.", ". I withdraw that.",
    ". لما البنك يوافق.", ". ده مثال بس.",
    ". Not 10m!", ". Sorry 9m.", ". Just an example.", ". Only after approval.",
    ". The bank rejected it.", ". Scratch that.",
    ". My bank has to approve first.", ". Wrong.", ". Just kidding.",
])
def test_detached_qualifier_disputes_the_claim(suffix):
    row, = run("Two bedrooms. Budget 10m" + suffix)
    assert row["action"] == "review" and "price_max" not in row["fields"]
    _, reply = run("Not sure about my budget", "10m" + suffix)
    assert reply["action"] == "review" and "price_max" not in reply["fields"]


@pytest.mark.parametrize("suffix", ["is a mistake", "is an example", "for a trip", "excluding interest"])
def test_overconfident_complete_proposal_cannot_use_disputed_amount(monkeypatch, suffix):
    from desk.qualification import covered

    base = ("Two bedrooms in Fifth Settlement. Budget 10m, 1m upfront. "
            "290k quarterly. Keys by end of 2029. I want to visit.")
    monkeypatch.setattr("desk.extract._live", lambda *_: {
        "facts": [f.model_dump() for f in covered(base)], "unresolved": False})
    row, = run(base.replace("Budget 10m", "Budget 10m " + suffix))
    assert row["action"] == "review" and "price_max" not in row["fields"]
    assert row["fields"]["down_max"] == 1000000
    price = [f.model_dump() for f in covered("Budget 10m")]
    monkeypatch.setattr("desk.extract._live", lambda *_: {"facts": price, "unresolved": False})
    first = base.replace("Budget 10m", "Not sure about my budget")
    ask, reply = run(first, "Budget 10m " + suffix)
    assert ask["clarification"]
    assert reply["action"] == "review" and "price_max" not in reply["fields"]


def test_do_not_take_second_option_as_a_choice():
    row, = run("We're split between two and three bedrooms. Budget 10m.")
    assert "bedrooms" not in row["fields"]


def test_update_masks_old_schedule():
    row, = run("290k quarterly. Actually every month.")
    assert row["action"] == "review" and not row["fields"]
    row, = run("1m down. 2m at signing instead.")
    assert row["action"] == "review" and not row["fields"]


@pytest.mark.parametrize("text,field,value", [
    ("We're looking to buy in Fifth Settlement", "district", "fifth_settlement"),
    ("Fifth Settlement for me", "district", "fifth_settlement"),
    ("احجزلي معاينة", "wants_visit", True),
    ("مش محتاج أعاين", "wants_visit", False),
    ("No visit for me at the moment", "wants_visit", False),
])
def test_verify_complete_housing_clause(text, field, value):
    from desk.fieldwise import assess

    fact = Fact(field=field, value=value, quote=text)
    assert assess(text, [fact]) == ([fact], False)
    assert assess(text + " if approved", [fact]) == ([], True)


@pytest.mark.parametrize("text", [
    "If approved, budget 10m. Two bedrooms.",
    "لو البنك وافق، ميزانيتي ١٠ مليون. Two bedrooms.",
])
def test_initial_condition_scopes_next_claim(text):
    row, = run(text)
    assert row["action"] == "review"
    assert row["fields"] == {"bedrooms": 2}


def test_photo_request_does_not_erase_the_open_decisions(db):
    texts = ["Not sure about my budget. Not sure about my deposit.",
             "Please send me photos.", "Budget 10m. 1m down."]
    assert [row["action"] for row in run(*texts)] == ["review", "review", "ask"]
    for i, text in enumerate(texts):
        accept(Event(event_id=str(i), conversation_id="one", text=text))
        drain(1)
    assert db.execute("SELECT status FROM conversations").fetchone() == ("ask",)
    assert db.execute("SELECT count(*) FROM facts WHERE event_id='2'").fetchone() == (2,)


@pytest.mark.parametrize("text", [
    "I'm after two bedrooms in Fifth Settlement",
    "اللي يهمني two bedrooms في Fifth Settlement",
])
def test_model_grounded_home_details_survive_an_unrelated_condition(monkeypatch, text):
    facts = [Fact(field="bedrooms", value=2, quote="two bedrooms"),
             Fact(field="district", value="fifth_settlement", quote="Fifth Settlement")]
    monkeypatch.setattr("desk.extract._live", lambda *_: {
        "facts": [f.model_dump() for f in facts], "unresolved": True})
    row, = run(text + ". Deposit depends on my bonus.")
    assert row["action"] == "review"
    assert row["fields"] == {"bedrooms": 2, "district": "fifth_settlement"}


def test_preserve_verified_schedule_and_handover_in_one_clause(monkeypatch):
    text = "325k a quarter is fine but I need keys by December 2027."
    facts = [Fact(field="installment_max", value=325000, quote="325k"),
             Fact(field="cadence", value="quarterly", quote="a quarter"),
             Fact(field="handover_by", value="2027-12-31", quote="December 2027")]
    monkeypatch.setattr("desk.extract._live", lambda *_: {
        "facts": [f.model_dump() for f in facts], "unresolved": False})
    row, = run(text)
    assert row["action"] == "ask" and row["fields"] == {f.field: f.value for f in facts}


@pytest.mark.parametrize("suffix", [
    "is not what I want", "is no longer valid", "is not possible", "is incorrect",
    "مش مناسب", "مش اللي عايزه", "is a lie", "was rescinded yesterday",
])
def test_retracted_location_cannot_qualify(monkeypatch, suffix):
    from desk.qualification import covered

    brief = ("Two bedrooms in Fifth Settlement. Budget 10m, 1m upfront. "
             "290k quarterly. Keys by end of 2029. I want to visit.")
    monkeypatch.setattr("desk.extract._live", lambda *_: {
        "facts": [f.model_dump() for f in covered(brief)], "unresolved": False})
    row, = run(brief.replace("Settlement.", "Settlement " + suffix + "."))
    assert row["action"] == "review" and "district" not in row["fields"]
