"""Recognize a single open buyer decision, without assigning a profile value."""

import re

from desk.answers import phone_like
from desk.clarification import _DEPOSIT, _PRICE, _amount, _unknown
from desk.fields import _DIGITS
from desk.hybrid import _UNSAFE
from desk.reasoning import _pending
from desk.semantic import _TOPICS, defers


_SUBJECTS = {
    "bedrooms": r"bedrooms?|عدد الغرف|عدد [أا]وض النوم",
    "price_max": rf"{_PRICE}|price cap|total price",
    "down_max": rf"{_DEPOSIT}|how much (?:i|we) can put down",
    "installment_max": r"instal{1,2}ments?|instal{1,2}ment (?:amount|limit|schedule)|"
                       r"الأقساط|القسط|التقسيط|نظام الأقساط",
    "handover_by": r"handover|delivery|move[- ]in date|(?:ميعاد |موعد )?(?:الاستلام|التسليم)",
    "wants_visit": r"whether to (?:visit|book a viewing)|معاد المعاينة",
}
_UNDECIDED = (
    r"(?:(?:i'm |we're )?(?:still (?:working out|checking|deciding)|not sure(?: about| of)?)|"
    r"(?:(?:i|we) )?haven't (?:decided on|settled on|worked out|confirmed)|"
    r"(?:لسه )?(?:مش (?:عارف|محدد|متأكد|حاسم)[ةه]?|متردد[ةه]?|محتار[ةه]?|هحدد|بحدد|بحسب|بشوف))"
)
_UNSET = (
    r"(?:(?:is )?(?:still )?(?:undecided|pending|up in the air|not (?:decided|confirmed|settled))"
    r"|(?:لسه )?مش (?:محدد|مؤكد|[أا]كيد|محسوم)[ةه]?)"
)
_ASK_DEPOSIT = re.compile(
    r"(?:how much|what percentage) (?:is|for) (?:the )?(?:deposit|down payment)|"
    r"المقدم (?:هيبقى |المطلوب )?كام(?: في المية| في الميه)?|"
    r"لسه (?:بشوف|بحسب) (?:هجمع|هقدر [أا]دفع|هدفع) كام (?:لل)?مقدم"
)
_ASK_PLAN = re.compile(
    r"(?:[إا]يه نظام|فيه?|ينفع) (?:ال)?تقسيط(?: عندكم)?|"
    r"(?:do you (?:offer|accept)|can (?:i|we) pay (?:by|in)) instal{1,2}ments"
)


def _open_topic(value: str) -> str | None:
    if _ASK_DEPOSIT.fullmatch(value):
        return "down_max"
    if _ASK_PLAN.fullmatch(value):
        return "installment_max"
    for field, other in _SUBJECTS.items():
        topic = rf"(?:my |the |our |a |ال )?(?:{_TOPICS[field]}|{other})"
        if defers(value, field) or re.fullmatch(
            rf"(?:{_UNDECIDED} (?:في |من )?{topic}|{topic} {_UNSET})(?: yet| لسه)?", value
        ):
            return field
    return None


def _choices(value: str):
    rooms = re.fullmatch(
        r"(?:(?:i|we) (?:need|want) )?either (.+)|"
        r"(?:(?:i'm |we're )?(?:torn |deciding )?between |(?:لسه )?(?:محتار[ةه]? |متردد[ةه]? )?بين )"
        r"(.+?) (?:and |و ?)(.+)", value
    )
    if rooms:
        pair = _unknown(rooms[1] or f"{rooms[2]} or {rooms[3]}")
        if pair and pair[0] == "bedrooms":
            return pair
    return None


def _payment(value: str):
    preference = re.fullmatch(
        r"(?:(?:i|we) prefer|بفضل|[أا]فضل) (.+)|(.+) (?:works? for (?:me|us)|يناسبني|مناسب ليا)", value
    )
    if preference:
        frequency = _unknown(preference[1] or preference[2])
        if frequency and frequency[0] == "cadence":
            return frequency
    limit = re.fullmatch(
        r"(?:(?:(?:i|we) can (?:manage|afford|pay|do)|my limit is|[أا]قدر [أا]دفع) )?"
        r"(.+?) (?:(?:each|per) (?:payment|instal{1,2}ment)|في القسط|لكل قسط)|"
        r"(?:للقسط|حدي في القسط|القسط آخري) (.+)", value
    )
    if limit and (amount := _amount(limit[1] or limit[2])):
        return "installment_max", (amount,)
    return None


def identify(fragment: str) -> tuple[str, tuple] | None:
    """Keep confirmed payment halves separate from decisions still to be made."""
    if not fragment or len(fragment) > 180 or phone_like(fragment) or _UNSAFE.search(fragment):
        return None
    value = " ".join(fragment.casefold().translate(_DIGITS).replace("’", "'").replace("ـ", "").split())
    question = value.endswith(("?", "؟"))
    value = value.rstrip(".!?؟").strip()
    issue = _pending(value, True) or _choices(value) or _payment(value)
    if issue:
        # A question about a particular payment is not a committed payment.
        if question and issue[0] in {"cadence", "installment_max"} and issue[1]:
            return None
        return issue
    if field := _open_topic(value):
        return field, (True, False) if field == "wants_visit" else ()
    return None
