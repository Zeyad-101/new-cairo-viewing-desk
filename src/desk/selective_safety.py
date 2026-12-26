"""Reject disputed commitments and unsupported conditions before clarification."""

import re


_DISPUTED = re.compile(
    r"\b(?:(?:i|we) (?:doubt|refuse|decline|reject)|who said|do you think (?:i|we)|"
    r"do (?:i|we) want to|suppose|supposing|imagine|hypothetically|"
    r"[اأ]شك [إا]ن|رافض[ةه]?|مش موافق[ةه]?|مين قال|افترض|تخيل)\b"
)
_UNSUPPORTED = re.compile(r"\b(?:sound[- ]?proof(?:ed|ing)?|عازل[ةه]? (?:لل)?صوت|عزل (?:ال)?صوت)\b")
# Distinguish a questioned assertion from an explicit request such as "Can I visit?"
_QUESTIONED_VISIT = re.compile(
    r"\b(?:i|we) want to (?:visit|book a viewing|view (?:it|the unit))\s*[?؟]"
)


def unsafe(text: str) -> bool:
    value = " ".join(text.casefold().split())
    return any(pattern.search(value) for pattern in (_DISPUTED, _UNSUPPORTED, _QUESTIONED_VISIT))
