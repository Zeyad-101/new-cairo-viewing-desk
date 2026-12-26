"""Identify deferred topics in held messages without treating them as commitments."""

import re

from desk.clarification import Issue, _unknown
from desk.selective_issue import identify


_TOPICS = {
    "price_max": ("budget|price limit", "الميزانية|السعر"),
    "down_max": ("deposit|down payment", "المقدم"),
    "handover_by": ("handover date|move-in date", "الاستلام|التسليم"),
    "bedrooms": ("bedroom count|number of bedrooms", "عدد الغرف|عدد الأوض"),
    "installment_max": ("payment plan|installment schedule", "القسط|نظام السداد"),
}


def pending(part: str) -> Issue | None:
    """Only a fully named decision can be discharged by later evidence."""
    if not part or len(part) > 180:
        return None
    text = " ".join(part.casefold().replace("’", "'").split()).rstrip(".?!؟")
    for field, (en, ar) in _TOPICS.items():
        if re.fullmatch(
            rf"(?:(?:my|our|the) (?:{en}) (?:isn't|is not) (?:settled|confirmed|final)|"
            rf"(?:i|we) haven't (?:finalized|confirmed) (?:my|our|the) (?:{en}))(?: yet)?|"
            rf"(?:{ar}) لسه (?:هشوفه|هحددها?|هقرره)|"
            rf"لسه (?:هشوف|هقرر|هحدد) (?:موضوع )?(?:{ar})", text
        ):
            return Issue(field, (), [], part)
    if re.fullmatch(r"مش (?:عارف|متأكد)[ةه]? (?:لو |إن )?هقدر (?:أجي|أعاين|ازور|أزور)", text):
        return Issue("wants_visit", (True, False), [], part)
    choice = re.fullmatch(r"(?:do you have|عندكم) (.+)", text)
    options = _unknown(choice[1]) if choice else identify(text)
    if options and options[0] == "bedrooms" and len(options[1]) == 2:
        return Issue(*options, [], part)
    return None
