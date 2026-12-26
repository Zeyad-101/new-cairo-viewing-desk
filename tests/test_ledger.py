"""A hold can be released only by new, independent evidence of the right kind."""

import pytest

from desk.fields import Fact
from desk.ledger import resolve
from desk.qualification import covered


def facts(text):
    result = covered(text)
    assert result
    return result


def saved(text):
    return text, facts(text)


def test_intervening_update_preserves_open_requirement():
    holds = (("Not sure about my budget", []), saved("Two bedrooms"))
    profile = {"bedrooms": 2}
    assert not resolve(profile, holds, facts("1m down"))
    assert resolve(profile, holds, facts("Budget 10m"))
    assert profile == {"bedrooms": 2}


def test_recheck_a_model_grounded_interruption_against_the_whole_statement():
    first = ("Not sure about my budget", [])
    text = "I can pay 1m when I sign"
    proposal = [Fact(field="down_max", value=1000000, quote="1m")]
    profile = {"down_max": 1000000}
    assert resolve(profile, (first, (text, proposal)), facts("Budget 10m"))
    for suffix in (" if the bank agrees", ". Only with a pool"):
        assert not resolve(profile, (first, (text + suffix, proposal)), facts("Budget 10m"))


def test_no_incidental_release_of_a_hold_with_no_identifiable_cause():
    assert not resolve({"bedrooms": 2}, (saved("Two bedrooms"),), facts("1m down"))


def test_named_deferral_with_verified_peers():
    home = facts("Two bedrooms")
    hold = ("Two bedrooms. My budget isn't settled.", home)
    assert resolve({"bedrooms": 2}, (hold,), facts("Budget 10m"))
    assert not resolve({"bedrooms": 2}, (hold,), facts("1m down"))
    assert not resolve({"bedrooms": 2}, ((hold[0] + " Must include parking.", home),),
                       facts("Budget 10m"))


def test_conflicting_statements_cannot_be_dropped_by_confirming_one():
    holds = (("Budget 10m. Budget 11m.", []),)
    assert not resolve({}, holds, facts("Budget 11m"))
    assert not resolve({}, (("Quarterly. 300k monthly.", []),), facts("300k monthly"))


def test_independent_decisions_can_be_settled_on_different_turns():
    first = ("Not sure about my budget. Not sure about my deposit.", [])
    assert not resolve({}, (first,), facts("Budget 10m"))
    assert resolve({"price_max": 10000000}, (first, saved("Budget 10m")), facts("1m down"))
    assert not resolve({"price_max": 10000000}, (first,), facts("1m down"))


def test_prior_value_does_not_settle_later_uncertainty():
    holds = (("مش متأكد من المقدم", []), saved("Budget 10m"), ("لسه بفكر في الميزانية", []))
    profile = {"price_max": 10000000}
    assert not resolve(profile, holds, facts("1m down"))
    assert resolve(profile, holds, facts("1m down. Budget 10m"))


def test_peers_must_be_present_and_preserved():
    text = "Fifth Settlement. Not sure about my budget."
    holds = ((text, facts("Fifth Settlement")),)
    assert resolve({"district": "fifth_settlement"}, holds, facts("Budget 10m"))
    assert not resolve({}, ((text, []),), facts("Budget 10m"))
    assert resolve({}, ((text, []),), facts("Budget 10m. Fifth Settlement"))


def test_disputed_change_requires_matching_correction():
    profile = {"bedrooms": 2}
    holds = (("3 bedrooms", []),)
    assert not resolve(profile, holds, facts("3 bedrooms"))
    assert not resolve(profile, holds, facts("Actually 4 bedrooms"))
    assert resolve(profile, holds, facts("Actually 3 bedrooms"))


@pytest.mark.parametrize("pending,confirmed,rejected", [
    ("Either two or three bedrooms", "Two bedrooms", "Four bedrooms"),
    ("Budget 9m or 10m", "Budget 10m", "Budget 11m"),
    ("1m", "1m down", "Budget 10m"),
    ("Quarterly", "300k quarterly", "300k monthly"),
    ("300k per payment", "300k quarterly", "320k quarterly"),
])
def test_specific_choice_required(pending, confirmed, rejected):
    holds = ((pending, []),)
    assert resolve({}, holds, facts(confirmed))
    assert not resolve({}, holds, facts(rejected))


def test_dont_guess_amount_role_or_join_installments_across_turns():
    assert not resolve({}, (("1m", []),), facts("Budget 1m. 1m down"))
    payment = facts("300k quarterly")
    for half in payment:
        assert not resolve({}, (("Can I pay in installments?", []),), [half])


@pytest.mark.parametrize("part", [
    "Must have parking", "I doubt I want to visit", "Budget 10m if approved",
    "Can I pay 300k quarterly?", "Call me at 01012345678", "Must have a garden",
    "لازم مخزن", "2", "2029",
])
def test_unexplained_holds_cannot_be_cleared_by_a_matching_field(part):
    holds = (("Not sure about my budget. " + part, []),)
    assert not resolve({}, holds, facts("Budget 10m. I want to visit. 300k quarterly"))


def test_permanent_holds_and_empty_evidence_do_not_recover():
    holds = (("Not sure about my budget", []),)
    assert not resolve({}, (), facts("Budget 10m"))
    assert not resolve({}, holds, [])
    for key in ("manual_hold", "stopped"):
        assert not resolve({key: True}, holds, facts("Budget 10m"))
