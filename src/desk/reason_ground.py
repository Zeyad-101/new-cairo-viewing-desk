"""Check model-selected anchors in context without changing stored evidence."""

import re

from desk.fields import Fact, _DIGITS
from desk.risk import blocked, verify as strict_verify
from desk.risk_home import _DATES, _LIMITED, _NEGATIVE, _ROOMS
from desk.risk_money import _AMOUNT, _YEAR, _evidence


_LIMITS = {
    "down_max": re.compile(
        r"(?:(?:i|we) can pay # when (?:i|we) sign|(?:the )?signing payment is #|"
        r"دفعة التعاقد #|[أا]قدر [أا]دفع # وقت التعاقد)"
    ),
    "price_max": re.compile(
        r"for the purchase (?:i|we) can go as high as #|(?:تمن|ثمن) الوحدة [آا]خره #"
    ),
}


def _single_limit(text: str, fact: Fact) -> bool:
    """Require a complete standalone statement with one fully quoted amount."""
    if fact.field not in _LIMITS or fact.explicit_correction:
        return False
    normalized = text.strip().removesuffix(".").lower().translate(_DIGITS)
    amounts = _AMOUNT.findall(normalized)
    return (len(amounts) == 1 and not _YEAR.fullmatch(amounts[0])
            and bool(_LIMITS[fact.field].fullmatch(_AMOUNT.sub("#", normalized)))
            and _evidence(fact, text, amounts[0], []))


def _anchor(text: str, fact: Fact) -> Fact:
    """Only an exact count or year can identify its surrounding expression."""
    if fact.field not in {"bedrooms", "handover_by"} or fact.explicit_correction:
        return fact
    normalized = text.lower().translate(_DIGITS).replace("’", "'")
    if len(normalized) != len(text):
        return fact
    rooms = fact.field == "bedrooms"
    if rooms and (_LIMITED.search(normalized) or _NEGATIVE.search(normalized)):
        return fact
    matches = list((_ROOMS if rooms else _DATES).finditer(normalized))
    if len(matches) != 1:
        return fact
    match = matches[0]
    phrase = text[match.start():match.end()]
    token = re.split(r"[ -]", phrase)[0] if rooms else phrase[-4:]
    if token != fact.quote or text.count(token) != 1:
        return fact
    if not rooms and not re.fullmatch(r"20\d\d", token.translate(_DIGITS)):
        return fact
    if re.match(r"[^.,،;؛!\n]*[?؟]", text[match.end():]):
        return fact
    return fact.model_copy(update={"quote": phrase})


def verify(text: str, facts: list[Fact]) -> tuple[list[Fact], bool]:
    """Keep original quotes and require the entire turn to pass on retry."""
    result = strict_verify(text, facts)
    if not result[1] or blocked(text):
        return result
    if len(facts) == 1 and _single_limit(text, facts[0]):
        return facts, False
    anchored = [_anchor(text, fact) for fact in facts]
    if anchored != facts and strict_verify(text, anchored) == (anchored, False):
        return facts, False
    return result
