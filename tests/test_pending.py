import pytest


@pytest.mark.parametrize("text,field,choices", [
    ("My budget isn't settled", "price_max", ()),
    ("I haven't finalized my deposit yet", "down_max", ()),
    ("المقدم لسه هشوفه", "down_max", ()),
    ("مش عارف لو هقدر أجي", "wants_visit", (True, False)),
    ("لسه هقرر موضوع الاستلام", "handover_by", ()),
    ("Do you have two or three bedrooms?", "bedrooms", (2, 3)),
    ("عندكم غرفتين ولا تلاتة؟", "bedrooms", (2, 3)),
    ("محتار بين أوضتين وتلاتة", "bedrooms", (2, 3)),
])
def test_deferred_decision(text, field, choices):
    from desk.pending import pending

    issue = pending(text)
    assert (issue.field, issue.choices, issue.fragment, issue.peers) == (field, choices, text, [])


@pytest.mark.parametrize("text", [
    "My budget isn't settled until financing clears", "I haven't decided yet",
    "مش عارف لو هقدر أجي من غير أسانسير", "Do you have two or three garages?",
    "My budget isn't 10m", "My deposit isn't settled if I sell first",
])
def test_extra_conditions_cannot_be_released(text):
    from desk.pending import pending

    assert pending(text) is None
