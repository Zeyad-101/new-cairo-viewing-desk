"""A buyer can return to one explicitly deferred decision."""

import pytest

from desk.clarification import detect
from desk.fields import Fact
from desk.history import merge_partial


def resume(holds, text="Budget 10m", field="price_max", value=10000000, incomplete=False):
    profile = {"district": "fifth_settlement", "review": True}
    fact = Fact(field=field, value=value, quote=text)
    return merge_partial(profile, text, [fact], incomplete, holds=holds,
                         enhanced=True, ai_first=True, clarify=True)[0]


@pytest.mark.parametrize("held,text,field,value", [
    ("Fifth Settlement. Haven’t worked out my total yet.", "Budget 10m", "price_max", 10000000),
    ("التجمع الخامس، مش متأكد من المقدم", "مقدم مليون", "down_max", 1000000),
    ("التجمع الخامس ومش متأكد من المقدم", "مقدم مليون", "down_max", 1000000),
    ("ممكن معاينة بس مش أكيد", "I want a viewing", "wants_visit", True),
])
def test_explicit_reply_to_deferred_requirement(held, text, field, value):
    assert detect(held) is None
    result = resume((held,), text, field, value)
    assert result[field] == value
    assert not result["review"]


@pytest.mark.parametrize("holds", [
    ("Not sure about my budget, must have a pool",),
    ("Not sure about my budget, 2 bedrooms",),
    ("Not sure about my budget, not sure about my deposit",),
    ("Not sure about my deposit",),
    ("Not sure about my budget", "Not sure about my budget"),
])
def test_other_objections_stay_held(holds):
    assert resume(holds)["review"]


def test_incomplete_or_unverified_reply_stays_held():
    held = ("Not sure about my budget",)
    assert resume(held, incomplete=True)["review"]
    assert resume(held, value=11000000)["review"]


def test_payment_preference_requires_a_matching_full_schedule():
    from desk.recovery import satisfies

    opening = "I'll buy in Fifth Settlement. I'd prefer monthly payments."
    assert detect(opening) is None
    held = detect(opening, held=True)
    assert held and held.field == "cadence"
    amount = Fact(field="installment_max", value=95000, quote="95k")
    assert not satisfies(held, [amount])
    for cadence in ("monthly", "quarterly"):
        frequency = Fact(field="cadence", value=cadence, quote=cadence)
        assert satisfies(held, [amount, frequency]) == (cadence == "monthly")


@pytest.mark.parametrize("opening", [
    "I could put down fifteen percent", "التجمع مناسب لينا، المقدم في حدود ١٥ في المية",
])
def test_relative_deposit_needs_an_absolute_limit(opening):
    found = detect(opening)
    assert found and found.field == "down_max" and not found.choices
