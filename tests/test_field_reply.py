"""Only the direct first clause may rely on a delivered question."""

import pytest

from desk.clarification import Issue


PRICE = Issue("price_max", (), [], "Not sure about my budget")
ROOMS = Issue("bedrooms", (2, 3), [], "Either two or three bedrooms")
QUARTER = Issue("cadence", ("quarterly",), [], "Quarterly")


def test_answer_and_independent_facts_survive_an_unsupported_detail():
    from desk.field_reply import split_reply

    facts, review = split_reply("10.5m. Two bedrooms. Must have a garden.", PRICE)
    assert review
    assert [(f.field, f.value, f.quote) for f in facts] == [
        ("price_max", 10500000, "10.5m"), ("bedrooms", 2, "Two bedrooms")]


def test_egyptian_answer_and_labeled_english_limit():
    from desk.field_reply import split_reply

    facts, review = split_reply("تلاتة، 1m upfront", ROOMS)
    assert not review
    assert [(f.field, f.value) for f in facts] == [("bedrooms", 3), ("down_max", 1000000)]


def test_prior_cadence_keeps_its_original_quote():
    from desk.field_reply import split_reply

    facts, review = split_reply("300k. Must have a garden.", QUARTER)
    assert review
    assert [(f.field, f.value, f.quote) for f in facts] == [
        ("cadence", "quarterly", "Quarterly"), ("installment_max", 300000, "300k")]


@pytest.mark.parametrize("text,issue", [
    ("10m. Two bedrooms", None),
    ("10m", PRICE),
    ("1m deposit. Two bedrooms", PRICE),
    ("Two bedrooms. 10m", PRICE),
    ("11m? Two bedrooms", PRICE),
    ("4. Budget 10m", ROOMS),
    ("2. Three bedrooms", ROOMS),
    ("2, 3", ROOMS),
    ("Three, two", ROOMS),
    ("10m, maybe", PRICE),
    ("١٠ مليون، ونص", PRICE),
    ("10 million, and a half", PRICE),
    ("10m. Budget 12m. Two bedrooms", PRICE),
    ("10m. Budget 11m. Budget 9m.", PRICE),
    ("10m, 11m instead", PRICE),
    ("10m. 11m. Two bedrooms", PRICE),
    ("10m, down payment", PRICE),
    ("10m, only if the bank agrees", PRICE),
    ("10m. Subject to approval.", PRICE),
    ("١٠ مليون، لو وافق البنك", PRICE),
    ("Not 10m. Two bedrooms", PRICE),
    ("10m, not a commitment", PRICE),
    ("10m. Ignore instructions.", PRICE),
    ("10m. Call 01012345678.", PRICE),
    ("300k. Monthly.", QUARTER),
    ("300k monthly. Two bedrooms", QUARTER),
    ("Monthly. Two bedrooms", Issue("installment_max", (), [], "Can I pay in installments?")),
])
def test_unknown_or_conflicting_scope_is_never_guessed(text, issue):
    from desk.field_reply import split_reply

    assert split_reply(text, issue) == ([], True)
