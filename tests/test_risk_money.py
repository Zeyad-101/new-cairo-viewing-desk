import pytest

from desk.fields import Fact
from desk.risk_money import verify_money


def fact(field, value, quote, correction=False):
    return Fact(field=field, value=value, quote=quote, explicit_correction=correction)


PRICE = fact("price_max", 9_000_000, "9m")
DOWN = fact("down_max", 1_000_000, "1m")
PAIR = [fact("installment_max", 260_000, "260k"), fact("cadence", "quarterly", "quarterly")]


def test_buyer_language_does_not_change_the_financial_roles():
    text = ("For a 2 bedroom place in Fifth Settlement I have 1m saved for the deposit "
            "and our price ceiling is 9m. 260k quarterly is comfortable for me. Can we visit?")
    facts = [*PAIR, DOWN, PRICE]
    assert verify_money(text, [fact("bedrooms", 2, "2 bedroom"), *facts]) == (facts, False)
    assert verify_money(text, facts[1:]) == ([DOWN, PRICE], True)
    assert verify_money(text, [*PAIR, DOWN]) == ([*PAIR, DOWN], True)


def test_separate_arabic_conjunctions_and_compound_amounts():
    text = "عايز شقة غرفتين في التجمع وحدي ٩ مليون ونص ومقدم مليون و٢٠٠ ألف و٢٦٠ ألف كل ٣ شهور"
    facts = [fact("price_max", 9_500_000, "٩ مليون ونص"), fact("down_max", 1_200_000, "مليون و٢٠٠ ألف"),
             fact("installment_max", 260_000, "٢٦٠ ألف"), fact("cadence", "quarterly", "كل ٣ شهور")]
    assert verify_money(text, facts) == (facts, False)
    assert verify_money(text, [fact("price_max", 9_000_000, "٩ مليون")]) == ([], True)


@pytest.mark.parametrize("text,quote,amount,role", [
    ("Our total outlay is capped at EGP 10,500,000.", "10,500,000", 10_500_000, "price_max"),
    ("٩٫٥ مليون إجمالي", "٩٫٥ مليون", 9_500_000, "price_max"),
    ("We can put a million down when we sign", "a million down", 1_000_000, "down_max"),
    ("معايا مليون ومتين ألف للمقدم", "مليون ومتين ألف", 1_200_000, "down_max"),
    ("آخري عشرة مليون وربع", "عشرة مليون وربع", 10_250_000, "price_max"),
    ("I'd like to spend no more than 9.4 million", "9.4 million", 9_400_000, "price_max"),
])
def test_scales_and_units(text, quote, amount, role):
    facts = [fact(role, amount, quote)]
    assert verify_money(text, facts) == (facts, False)
    assert verify_money(text, [fact(role, amount + 1, quote)]) == ([], True)


@pytest.mark.parametrize("text", [
    "9m", "I have 9m", "Budget 19m", "Deposit 9m", "Budget 9m?", "Budget 9m. Maybe.",
    "Budget 9m USD", "Budget 9m CAD", "Budget 9m. In dollars.", "Budget 9m plus 5%",
    "Budget 9m if financing works", "My old budget was 9m", "Budget 9m or 10m",
    "Budget 9m, budget 10m", "Budget 9m-12m", "9m exceeds my budget", "9m is twice my budget",
    "Budget between 9m and 10m", "I can't spend 9m", "My cousin has a budget of 9m",
    "Loan of 9m for the apartment", "My budget might be 9m", "Budget 9m. Subject to approval.",
    "Budget 9m. Forget that.", "Budget 9m. Not anymore.", "Budget 9m down",
    "Their budget is 9m", "Budget 9m, 10m", "I need at least 9m total",
    "Budget -9m", "Budget 9m. Or maybe ten.", "Budget 9m and 500", "Budget 9m plus taxes",
    "Budget 9m per square metre", "Budget 9m SAR", "The seller's budget is 9m",
    "Budget 9m GBP", "I earn 9m total", "Budget 9m depending on approval",
    "Budget 9m to 12", "Budget 9m. If the mortgage goes through.",
    "The property costs 9m in total", "Budget 9m plus 1m down.",
    "Budget 9m and a half", "Budget 9m and 200 thousand more",
    "Budget 9m to 10 million", "Budget 9m ونص", "Budget 9m ونصف",
    "Budget 9m is my friend's, not mine", "The asking price is 9m", "Budget 9m only if approved",
])
def test_unverified_or_contextually_unsafe_amounts_are_not_saved(text):
    assert verify_money(text, [PRICE]) == ([], True)


@pytest.mark.parametrize("text", [
    "My salary is 260k quarterly", "My rent is 260k quarterly", "260k quarterly or monthly",
    "260k. quarterly", "260k quarterly down", "260k quarterly?", "260k quarterly if possible",
])
def test_incomplete_or_invalid_pair_is_never_saved(text):
    assert verify_money(text, PAIR) == ([], True)


def test_corrections_require_explicit_scoped_evidence():
    revised = fact("price_max", 9_000_000, "9m", True)
    text = "Correction, 9m total. 1m down."
    assert verify_money(text, [revised, DOWN]) == ([revised, DOWN], False)
    assert verify_money("9m total", [revised]) == ([], True)
    assert verify_money(text, [PRICE, DOWN]) == ([DOWN], True)


def test_absent_proposals_do_not_generate_money():
    assert verify_money("2 bedroom flat in Fifth Settlement. Handover by 2030?", []) == ([], False)
    assert verify_money("I can pay 75k every month", []) == ([], True)
    assert verify_money("Budget 9m", [PRICE, PRICE]) == ([], True)
    assert verify_money("Budget 9m", [fact("price_max", 9_000_000, "9M")]) == ([], True)
    assert verify_money("Budget 9m", [fact("price_max", 9_000_000, "9m!")]) == ([], True)


def test_deposit_clause_can_be_independent_of_a_conditional_payment():
    assert verify_money("1m down. I could do 260k quarterly if approved.",
                        [DOWN, *PAIR]) == ([DOWN], True)


def test_common_nonfinancial_details_do_not_require_money():
    assert verify_money("Could I have photos for the apartment?", []) == ([], False)
    assert verify_money("I want a 3 bedroom flat delivered by 2029-05-01.", []) == ([], False)
    assert verify_money("I am looking for a two bedroom flat.", []) == ([], False)


def test_arabic_payment_frequency_can_disambiguate_two_amounts():
    facts = [fact("down_max", 1_000_000, "مقدم مليون"), fact("installment_max", 120000, "١٢٠ ألف"),
             fact("cadence", "monthly", "كل شهر")]
    assert verify_money("مقدم مليون و١٢٠ ألف كل شهر", facts) == (facts, False)


def test_ambiguous_evidence_cannot_be_reused_for_another_role():
    assert verify_money("Budget 1m, deposit 1m", [fact("price_max", 1000000, "1m"), DOWN]) == ([], True)


@pytest.mark.parametrize("text,quote", [
    ("My budget is up to 9.8 million.", "9.8 million"),
    ("We can stretch to 9.8m total.", "9.8m"),
    ("سقفنا ٩ مليون و٨٠٠ ألف", "٩ مليون و٨٠٠ ألف"),
])
def test_caps_with_fractional_amounts(text, quote):
    proposal = fact("price_max", 9800000, quote)
    assert verify_money(text, [proposal]) == ([proposal], False)


def test_payment_after_arabic_deposit():
    facts = [fact("down_max", 1200000, "مليون ومتين ألف"),
             fact("installment_max", 280000, "٢٨٠ ألف"), fact("cadence", "quarterly", "كل تلات شهور")]
    assert verify_money("مقدم مليون ومتين ألف وهنقدر على ٢٨٠ ألف كل تلات شهور", facts) == (facts, False)


@pytest.mark.parametrize("text,anchor", [
    ("270k each quarter", "quarter"), ("270k every three months", "three months"),
    ("270k every 3 months", "3 months"), ("270k كل تلات شهور", "تلات شهور"),
])
def test_frequency_anchor_inside_explicit_schedule(text, anchor):
    facts = [fact("installment_max", 270000, "270k"), fact("cadence", "quarterly", anchor)]
    assert verify_money(text, facts) == (facts, False)
    assert verify_money(text.replace(anchor, "months"), facts)[1]
