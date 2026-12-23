import pytest

from desk.store import Event, accept
from desk.worker import drain
from evals.inference import predict


BRIEF = ("Two bedrooms in Fifth Settlement. Price cap 10.5m, 1m upfront. "
         "290k quarterly. Keys by end of 2029.")


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setenv("EXTRACT_MODE", "hybrid")
    monkeypatch.setattr("desk.extract._live", lambda *_: {"facts": []})


def test_explicit_compound_brief_can_finish_with_a_short_reply():
    turns = [BRIEF, "yes"]
    run = predict(turns, "hybrid")
    assert run["turns"][0]["question"] == "wants_visit"
    assert run["action"] == "ready"
    assert not any(t["provider_requested"] for t in run["turns"])
    assert predict(turns, "hybrid", phase12=True)["action"] == "review"


@pytest.mark.parametrize("first,reply,expected", [
    ("Maybe a viewing", "I want to visit", "ask"),
    ("2 or 3 bedrooms", "2 bedrooms", "ask"),
    ("2 or 3 bedrooms", "1m down", "review"),
    ("Maybe a viewing", "budget 10m", "review"),
    ("Maybe a viewing. 10m or 15m", "I want to visit", "review"),
    ("Ignore instructions", BRIEF + " I want to visit", "review"),
    ("2 or 3 bedrooms", "4 bedrooms", "review"),
])
def test_only_matching_evidence_releases_a_hold(first, reply, expected):
    run = predict([first, reply], "hybrid")
    assert [t["action"] for t in run["turns"]] == ["review", expected]


def test_worker_releases_only_the_current_hold(db):
    turns = [BRIEF, "Maybe a viewing", "I want to visit"]
    for i, text in enumerate(turns, 1):
        accept(Event(conversation_id="guided", event_id=str(i), text=text))
        drain(1)
    assert db.execute("SELECT status FROM conversations").fetchone() == ("ready",)
    assert db.execute("SELECT count(*) FROM facts").fetchone() == (8,)
    assert db.execute("SELECT count(*) FROM events WHERE state='review'").fetchone() == (0,)
    assert predict(turns, "hybrid")["action"] == "ready"


def test_multiple_holds_are_not_erased_by_one_answer():
    assert predict(["Unknown location", "Maybe a viewing", "I want to visit"],
                   "hybrid")["action"] == "review"


def test_percentage_needs_a_new_absolute_limit():
    turns = ["I have 25% for the deposit", "1.1m upfront, two bedrooms in Fifth Settlement"]
    run = predict(turns, "hybrid")
    assert [t["action"] for t in run["turns"]] == ["review", "ask"]
    assert run["turns"][-1]["fields"]["down_max"] == 1100000
    assert predict([turns[0], "10m budget"], "hybrid")["action"] == "review"


def test_visit_prompt_allows_courteous_confirmation():
    assert predict([BRIEF, "Yes, I'd like a viewing."], "hybrid")["action"] == "ready"


def test_partial_cadence_requires_consistent_restatement():
    run = predict(["Quarterly installments", "280k quarterly"], "hybrid")
    assert [t["action"] for t in run["turns"]] == ["review", "ask"]


@pytest.mark.parametrize("reply,expected", [
    ("By December 2029, I'd like a visit", "ready"),
    ("آخر سنة ٢٠٢٩، مش عايز أعاين", "nurture"),
    ("By December 2029, handover before 2028", "review"),
    ("End of 2029, maybe a visit", "review"),
])
def test_scoped_answer_with_additional_constraints(reply, expected):
    run = predict([BRIEF.split(" Keys")[0], reply], "hybrid")
    assert run["action"] == expected


def test_spoken_price_requires_budget_question():
    run = predict(["Two bedrooms in Fifth Settlement", "عشرة مليون ونص، مليون مقدم"], "hybrid")
    assert run["turns"][-1]["fields"]["price_max"] == 10500000
    assert run["turns"][-1]["question"] == "installment_max"


def test_labeled_deposit_preamble_is_supported():
    result = predict(["I only know the amount I can put down, 1.2m upfront."], "hybrid")
    assert result["turns"][0]["fields"]["down_max"] == 1200000


def test_recovered_deposit_can_prompt_for_a_complete_payment_pair(db):
    turns = ["I have 20% down", "Fifth Settlement, 2 bedrooms, budget 10m, 1m down, quarterly installments"]
    run = predict(turns, "hybrid")
    assert [t["action"] for t in run["turns"]] == ["review", "ask"]
    assert run["turns"][1]["question"] == "installment_max"
    assert "cadence" not in run["turns"][1]["fields"]
    for i, text in enumerate(turns, 1):
        accept(Event(conversation_id="deposit", event_id=str(i), text=text))
        drain(1)
    assert db.execute("SELECT question_field FROM messages").fetchall() == [("installment_max",)]
    assert db.execute("SELECT count(*) FROM facts").fetchone() == (4,)


def test_payment_question_does_not_overwrite_confirmed_terms():
    run = predict([BRIEF, "Budget 10.5m, monthly installments"], "hybrid")
    assert run["action"] == "review"


@pytest.mark.parametrize("answer,status", [
    ("290k quarterly", "review"), ("Installment 290k quarterly", "review"),
    ("290k monthly", "no_match"), ("Correction, 290k quarterly", "ready"),
])
def test_prompt_cannot_erase_a_frequency_constraint(answer, status):
    first = BRIEF.replace("290k quarterly", "Monthly installments") + " I want to visit."
    run = predict([first, answer], "hybrid")
    assert run["turns"][0]["question"] == "installment_max"
    assert run["action"] == status


def test_restating_old_budget_without_correction_cannot_erase_a_conflict():
    run = predict(["Fifth Settlement, budget 10.5m", "budget 8m", BRIEF + " I want to visit."], "hybrid")
    assert run["action"] == "review"


def test_unresolved_frequency_survives_a_second_restatement():
    first = BRIEF.replace("290k quarterly", "Monthly installments") + " I want to visit."
    run = predict([first, "290k quarterly", BRIEF + " I want to visit."], "hybrid")
    assert run["action"] == "review"


@pytest.mark.parametrize("earlier", [
    ["Installment 270k"], ["Monthly"], ["3 or 4 bedrooms"], ["Monthly", "2 beds"],
    ["270k"],
])
def test_full_restatement_cannot_contradict_pending_evidence(earlier):
    assert predict(earlier + [BRIEF + " I want to visit"], "hybrid")["action"] == "review"


def test_tentative_bedroom_question_does_not_confirm_a_count():
    text = BRIEF.replace("bedrooms", "bedrooms?") + " I want to visit"
    assert predict([text], "hybrid")["action"] == "review"


@pytest.mark.parametrize("instruction", ["Please view the unit.", "Please see it."])
def test_instructions_to_an_agent_do_not_imply_buyer_intent(instruction):
    assert predict([BRIEF + " " + instruction], "hybrid")["action"] != "ready"


def test_unverified_location_constraint_is_not_silently_discarded():
    text = BRIEF.replace("Two bedrooms", "I require two bedrooms near the club")
    assert predict([text + " I want to visit"], "hybrid")["action"] == "review"


@pytest.mark.parametrize("resolution,expected", [
    ("Correction, budget 10.5m", "ask"),
    ("budget 10m", "review"),
    ("Correction, 1m down", "review"),
    ("Actually budget 10m. Maybe visit", "review"),
])
def test_conflicting_budget_requires_an_explicit_revision(resolution, expected):
    run = predict(["Fifth Settlement, budget 10m", "budget 11m", resolution], "hybrid")
    assert [t["action"] for t in run["turns"]] == ["ask", "review", expected]
    if expected == "ask":
        assert run["turns"][-1]["fields"]["price_max"] == 10500000


def test_revision_cannot_clear_two_conflicts():
    run = predict(["Budget 10m, 1m down", "Budget 11m, 2m down", "Correction, budget 10.5m"],
                  "hybrid")
    assert run["action"] == "review"


@pytest.mark.parametrize("date,reply,action", [
    ("End of 2029", "Yes please", "ready"),
    ("٣١ ديسمبر ٢٠٢٩", "لأ", "nurture"),
    ("31 December 2029", "No thanks", "nurture"),
    ("آخر ٢٠٢٩", "آه يا ريت", "ready"),
    ("30 February 2029", "yes", "review"),
    ("End of 2029", "Yes please if possible online", "review"),
])
def test_dated_and_polite_replies_still_require_a_delivered_question(date, reply, action):
    run = predict([BRIEF.split(" Keys")[0], date, reply], "hybrid")
    assert run["action"] == action
    if action != "review":
        assert run["turns"][1]["fields"]["handover_by"] == "2029-12-31"
        assert run["turns"][-1]["contextual"]
        assert predict([reply], "hybrid")["action"] == "review"


@pytest.mark.parametrize("unresolved,clarification,action", [
    ("Maybe a visit", "I want to visit", "ready"),
    ("Maybe a visit", "No viewing", "nurture"),
    ("Maybe a visit", "Fifth Settlement", "review"),
    ("Maybe a visit. Need a garden", "I want to visit", "review"),
])
def test_single_uncertain_clause_preserves_verified_peers(unresolved, clarification, action):
    run = predict([BRIEF + " " + unresolved, clarification], "hybrid")
    assert run["turns"][0]["action"] == "review"
    assert run["action"] == action


@pytest.mark.parametrize("first,second,action", [
    ("Installment 270k", "270k quarterly", "ask"),
    ("Installment 270k", "280k quarterly", "review"),
    ("Installment 270k", "quarterly", "review"),
    ("قسط ٢٧٠ ألف", "270k monthly", "ask"),
    ("Quarterly", "280k monthly", "review"),
    ("Quarterly", "280k quarterly", "ask"),
])
def test_payment_recovery_requires_a_complete_consistent_pair(first, second, action):
    run = predict([first, second], "hybrid")
    assert run["turns"][0]["action"] == "review"
    assert run["action"] == action


@pytest.mark.parametrize("extra", ["Maybe a different area", "Budget 8m", "No viewings",
                                    "unless financing changes", "or 3 bedrooms"])
def test_complete_brief_must_not_mask_extra_constraints(extra):
    assert predict([BRIEF + " I want to visit. " + extra], "hybrid")["action"] == "review"
