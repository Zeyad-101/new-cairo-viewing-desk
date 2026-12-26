"""Plural Egyptian Arabic contact requests at intake."""

import pytest

from desk.store import is_stop_request


@pytest.mark.parametrize("request_text", [
    "من فضلكم متبعتوليش رسايل تاني",
    "ما تبعتوليش رسائل",
    "لو سمحتوا ما تبعتوليش أي رسايل تاني",
    "يا جماعة امسحوا رقمي من عندكم ومحدش يكلمني تاني لو سمحتم",
    "يا جماعه احذفوا نمرتي",
])
def test_plural_stop_request(request_text):
    assert is_stop_request(request_text)
    assert not is_stop_request(request_text, legacy=True)
    assert not is_stop_request(f"هو لو قلت «{request_text}» هيحصل إيه؟")


@pytest.mark.parametrize("text", [
    "يا جماعة ما تمسحوش رقمي",
    "متبعتوليش رسايل عن الشقق الكبيرة بس",
    "من فضلكم متبعتوليش رسايل دلوقتي، هكلمكم بعدين",
    "يا جماعة بلاش تمسحوا رقمي",
])
def test_quotes_and_partial_preferences_are_not_global_opt_outs(text):
    assert not is_stop_request(text)
