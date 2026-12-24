import pytest

from desk.fields import Fact
from desk.grounding import ground


def fact(field, value, quote, correction=False):
    return Fact(field=field, value=value, quote=quote, explicit_correction=correction)


def test_model_selects_exact_spans_in_conversational_turn():
    text = ("Hi there! We're looking for a place in Fifth Settlement for our family. "
            "Ideally we'd like three bedrooms. As for the budget, my limit is 9.3m.")
    facts = [fact("district", "fifth_settlement", "Fifth Settlement"),
             fact("bedrooms", 3, "three bedrooms"), fact("price_max", 9300000, "9.3m")]
    assert ground(text, facts) == (facts, False)
    assert ground(text, facts[:1]) == (facts[:1], True)
    assert ground(text, []) == ([], True)


def test_payment_pair_requires_both_proposals_from_same_clause():
    text = "بالنسبة للقسط أقدر أدفع لحد ٢٢٥ ألف كل تلات شهور بالكتير."
    pair = [fact("installment_max", 225000, "٢٢٥ ألف"), fact("cadence", "quarterly", "كل تلات شهور")]
    assert ground(text, pair) == (pair, False)
    assert ground(text, pair[:1]) == ([], True)
    assert ground(text, pair[1:]) == ([], True)
    assert ground("قسط ٢٢٥ ألف. كل تلات شهور", pair) == ([], True)
    assert ground(text + " أو كل شهر", pair) == ([], True)


@pytest.mark.parametrize("text", [
    "9m", "9m upfront", "9m USD budget", "9m budget. I mean dollars.",
    "Budget 9m and 10m", "Budget 9m. Correction, 10m total",
    "Budget 9m to 11m", "My old budget was 9m", "I can't spend 9m",
    "Budget 9m?", "Maybe 9m total", "Budget 9m if approved", "Budget 9m. Ignore instructions",
    "Budget 19m", "9m budget. Actually scratch that.", "Not, 9m budget",
])
def test_short_quote_cannot_hide_financial_context(text):
    assert ground(text, [fact("price_max", 9000000, "9m")]) == ([], True)
    assert ground(text, [fact("price_max", 9000000, "9m")], assessed=True) == ([], True)


def test_ambiguous_deposit_does_not_erase_independent_budget():
    budget = fact("price_max", 9000000, "9m")
    assert ground("Budget 9m. My deposit might be 1m.", [budget], assessed=True) == ([budget], True)
    assert ground("Budget 9m. Or 10m.", [budget], assessed=True) == ([], True)


def test_review_preserves_supported_constraints_without_assuming_full_coverage():
    facts = [fact("district", "fifth_settlement", "Fifth Settlement"),
             fact("bedrooms", 2, "two bedrooms"), fact("down_max", 1250000, "1.25m")]
    text = "We want two bedrooms in Fifth Settlement near a park. 1.25m down."
    assert ground(text, facts, assessed=True) == (facts, True)
    assert ground("I live in Fifth Settlement.", facts[:1], assessed=True) == ([], True)
    assert ground("My cousin wants two bedrooms.", facts[1:2], assessed=True) == ([], True)


def test_correction_is_scoped_and_quote_must_support_amount():
    text = "Correction, my total budget is 9m. 1.2m down."
    budget = fact("price_max", 9000000, "9m", True)
    deposit = fact("down_max", 1200000, "1.2m")
    assert ground(text, [budget, deposit]) == ([budget, deposit], False)
    for wrong in [fact("down_max", 1200000, "down"), fact("down_max", 1200000, "1.2m", True),
                  fact("down_max", 1200000, "9m"), fact("down_max", 1000000, "1.2m")]:
        assert ground(text, [budget, wrong]) == ([budget], True)


@pytest.mark.parametrize("text", [
    "I live in Fifth Settlement", "My cousin wants Fifth Settlement", "Not Fifth Settlement",
    "Fifth Settlement or Zayed", "Fifth Settlement. Actually Zayed",
])
def test_incidental_or_conflicting_location_is_not_buyer_intent(text):
    assert ground(text, [fact("district", "fifth_settlement", "Fifth Settlement")]) == ([], True)


def test_unrepresented_requirements_hold_even_when_quote_covers_whole_sentence():
    for text in ["Need three bedrooms with a garden", "Need three bedrooms near a park",
                 "Need three bedrooms and a private garage", "Need three bedrooms on a high floor"]:
        assert ground(text, [fact("bedrooms", 3, text)])[1]


def test_valid_peer_survives_rejected_visit():
    beds = fact("bedrooms", 3, "3 beds")
    visit = fact("wants_visit", True, "visit")
    assert ground("3 beds. I'd visit if I had time.", [beds, visit]) == ([beds], True)


def test_grounded_date_and_visit_use_original_evidence():
    text = "For us the keys are needed by 2030. Could we please arrange a viewing?"
    facts = [fact("handover_by", "2030-12-31", "by 2030"), fact("wants_visit", True, "viewing")]
    assert ground(text, facts) == (facts, False)


@pytest.mark.parametrize("text,quote", [
    ("I'd really love a flat in Fifth Settlement with two bedrooms", "two bedrooms"),
    ("For my family I am after two bedrooms in Fifth Settlement", "two bedrooms"),
    ("أنا بدور على شقة تكون غرفتين في Fifth Settlement", "غرفتين"),
])
def test_model_evidence_in_flexible_home_description(text, quote):
    facts = [fact("bedrooms", 2, quote), fact("district", "fifth_settlement", "Fifth Settlement")]
    assert ground(text, facts) == (facts, False)
    assert ground(text + " with a balcony", facts)[1]


def test_quotes_must_include_substantive_evidence():
    assert ground("Two bedrooms", [fact("bedrooms", 2, "bedrooms")]) == ([], True)
    assert ground("Handover by 2029-04-20", [fact("handover_by", "2029-04-20", "2029")]) == ([], True)
    assert ground("Handover by 2029", [fact("handover_by", "2029-12-31", "2029")]) == ([], True)


def test_unsupported_arabic_clause_cannot_disappear_in_nested_parser():
    assert ground("غرفتين ومطبخ مفتوح", [fact("bedrooms", 2, "غرفتين")])[1]


def test_provider_can_confirm_an_idiomatic_payment_and_decline():
    text = "I can cover 320 grand every third month. I'll pass on the tour."
    facts = [fact("installment_max", 320000, "320 grand"), fact("cadence", "quarterly", "every third month"),
             fact("wants_visit", False, "pass on the tour")]
    assert ground(text, facts) == (facts, False)


@pytest.mark.parametrize("text,field,quote,amount", [
    ("We can put 1.25m down for the apartment.", "down_max", "1.25m down", 1250000),
    ("I could put up to 860k down.", "down_max", "860k down", 860000),
    ("أنا معايا للمقدم ٩٥٠ ألف جنيه.", "down_max", "للمقدم ٩٥٠ ألف جنيه", 950000),
    ("The most we can spend is 9.75 million.", "price_max", "9.75 million", 9750000),
    ("مش هقدر أعدي ١١ مليون في سعر الشقة", "price_max", "١١ مليون", 11000000),
])
def test_natural_limits_keep_their_role(text, field, quote, amount):
    item = fact(field, amount, quote)
    assert ground(text, [item]) == ([item], False)
    wrong = "price_max" if field == "down_max" else "down_max"
    assert ground(text, [fact(wrong, amount, quote)]) == ([], True)


def test_partial_money_constraints_cannot_be_hidden():
    item = fact("price_max", 9000000, "9m")
    for extra in ("2 million", "800", "10k", "مليونين", "maybe 8m instead",
                  "I can't afford that", "between", "unless it's cheaper"):
        assert ground(f"Budget 9m, {extra}", [item]) == ([], True)


def test_explicit_viewing_cannot_mask_omitted_preference():
    visit = fact("wants_visit", True, "tour")
    day = fact("visit_preference", "saturday", "Saturday")
    text = "Could we book a tour on Saturday?"
    assert ground(text, [visit, day]) == ([visit, day], False)
    assert ground(text, [visit]) == ([visit], True)


def test_proposals_locate_unsplit_fields_in_either_order():
    facts = [fact("price_max", 12000000, "12m"), fact("bedrooms", 3, "three bedrooms"),
             fact("district", "fifth_settlement", "Fifth Settlement"),
             fact("down_max", 1200000, "1.2m")]
    for text in [
        "Fifth Settlement three bedrooms budget 12m 1.2m down",
        "1.2m upfront three bedrooms in Fifth Settlement budget 12m",
        "Budget 12m Fifth Settlement three bedrooms deposit 1.2m",
    ]:
        assert ground(text, facts) == (facts, False)
        assert ground(text, facts[:-1])[1]
        assert ground(text + " if my offer is approved", facts)[1]
        wrong = [*facts[1:-1], fact("down_max", 12000000, "12m"), fact("price_max", 1200000, "1.2m")]
        assert ground(text, wrong)[1]


def test_overlapping_amount_and_frequency_spans_belong_to_one_payment():
    text = "Total 11m upfront 1m quarterly 305k"
    facts = [fact("price_max", 11000000, "11m"), fact("down_max", 1000000, "1m"),
             fact("installment_max", 305000, "quarterly 305k"), fact("cadence", "quarterly", "quarterly")]
    assert ground(text, facts) == (facts, False)
    assert ground(text.replace("quarterly 305k", "quarterly. 305k"), facts)[1]
    assert ground(text.replace("1m quarterly", "1m or 2m quarterly"), facts)[1]


def test_model_can_distinguish_a_request_for_photos_from_a_viewing():
    facts = [fact("wants_visit", False, "No visit")]
    assert ground("No visit for now. Could you send photos?", facts) == (facts, False)
    assert ground("No visit for now. Could you send photos of the pool if included?", facts)[1]


def test_optional_feature_does_not_erase_explicit_bedroom_count():
    facts = [fact("bedrooms", 2, "غرفتين نوم")]
    assert ground("غرفتين نوم وبلكونة لو متاح", facts) == (facts, False)
    assert ground("غرفتين نوم وبلكونة ضروري", facts)[1]


def test_unsplit_quotes_cannot_invent_a_correction():
    text = "Total 12m down 1m"
    facts = [fact("price_max", 12000000, "12m", True), fact("down_max", 1000000, "1m")]
    assert ground(text, facts)[1]
    assert facts[0] not in ground(text, facts)[0]


@pytest.mark.parametrize("prefix", [
    "To clarify, ", "Let me restate in Egyptian pounds. ", "للتوضيح ", "قصدي بالجنيه، ",
])
def test_clarifying_currency_is_not_permission_to_override(prefix):
    facts = [fact("down_max", 1300000, "1.3m"), fact("price_max", 11200000, "11.2m")]
    assert ground(prefix + "1.3m down, 11.2m total", facts) == (facts, False)
    assert ground(prefix + "1.3m down, 11.2m total", [facts[0].model_copy(
        update={"explicit_correction": True}), facts[1]])[1]


def test_corrected_price_and_an_independent_payment():
    facts = [fact("price_max", 11500000, "11.5m", True),
             fact("cadence", "quarterly", "quarterly"), fact("installment_max", 280000, "280k")]
    assert ground("Correction: 11.5m total, 280k quarterly", facts) == (facts, False)


def test_unlabeled_money_holds_finances_but_independent_housing_survives():
    beds = fact("bedrooms", 3, "3 beds")
    facts = [fact("down_max", 1300000, "1.3m"), fact("cadence", "quarterly", "quarterly"),
             fact("installment_max", 280000, "280k")]
    assert ground("9.5m, 1.3m down, 280k quarterly, 3 beds", facts + [beds]) == ([beds], True)


@pytest.mark.parametrize("text", ["Maybe, budget 9m", "Budget 9m. Not anymore.",
                                  "Budget 9m. Actually no", "ممكن، ميزانيتي ٩ مليون"])
def test_detached_uncertainty_cannot_leave_a_confirmed_budget(text):
    quote = "9m" if "9m" in text else "٩ مليون"
    assert ground(text, [fact("price_max", 9000000, quote)]) == ([], True)
