"""Closed clause forms for verifying narrow model quotes in buyer messages."""

import re

from desk.answers import _bedrooms
from desk.clarification import Issue, _parts
from desk.explicit import _BED, _DISTRICT
from desk.fields import Fact, _DIGITS
from desk.risk_money import _AMOUNT, _CADENCE, _YEAR, _value

_DEFERRED = {
    "district": r"(?:we |i )?can(?:not|'t) (?:agree on|decide on) (?:the )?(?:area|district)",
    "down_max": r"(?:the )?(?:deposit|down payment)|مش متأكد[ةه]? من (?:المقدم|الدفعة الأولى)|المقدم هعرفه بعدين",
    "installment_max": r"(?:the )?(?:instal{1,2}ments?|payment plan)|لسه مش عارف[ةه]? هقدر [أا]قسط كام",
    "wants_visit": r"(?:the )?(?:viewing|visit)|لسه بشوف (?:موضوع )?المعاينة",
}


def deferred(part: str) -> Issue | None:
    """Only explicit open topics can be answered by a later verified fact."""
    text = part.casefold().replace("’", "'").removesuffix(" yet")
    for field, pattern in _DEFERRED.items():
        if field != "district" and text.isascii():
            pattern = rf"(?:(?:i'm |we're )?still (?:checking|figuring out|deciding on)) (?:{pattern})"
        if re.fullmatch(pattern, text):
            return Issue(field, (), [], part)
    return None


_LIMITS = {
    "down_max": (
        r"(?:my |our |the )?(?:deposit|down payment|upfront)(?: is| confirmed at| of)? #|"
        r"# (?:cash )?(?:for (?:the )?)?(?:deposit|down payment|down|upfront|at signing)|"
        r"(?:المتاح |معايا |معانا |هحط |أدفع )?(?:(?:ال)?مقدم #|# (?:مقدم|دفعة أولى))"
    ),
    "price_max": (
        r"(?:my |our |the )?(?:budget|price ceiling|total budget)(?: is| of)? #|"
        r"# (?:total|all in|max|is (?:my|our) ceiling|للشقة كلها|إجمالي)|"
        r"(?:الحد|ميزانيتي|آخري|آخرنا|السعر (?:لحد|مايزيدش عن)) #"
    ),
}
_PAYMENT = re.compile(
    r"(?:(?:i|we) can (?:pay|manage|afford) |(?:my |our )?instal{1,2}ments? (?:of |up to )?|"
    r"(?:بالنسبة للقسط |القسط )?(?:آخري |آخرنا |نقدر ندفع |أقدر أدفع )?)"
    r"(?:egp )?#(?: egp| جنيه)? @"
    r"(?: works(?: for (?:me|us))?| is (?:fine|manageable|doable)| until it's paid off| مناسب| بالكتير)?"
)


def _schedule(text, amount, values, quotes):
    # Preserve the original evidence while checking amount, frequency and
    # surrounding words separately. Extra amounts or conditions fail closed.
    if values.keys() != {"installment_max", "cadence"}:
        return False
    if _value(amount[0]) != values["installment_max"] or amount[0] not in quotes["installment_max"]:
        return False
    cadence = _CADENCE[values["cadence"]]
    form = text[:amount.start()] + "#" + text[amount.end():]
    frequency = cadence.search(form)
    if not frequency or frequency[0] not in quotes["cadence"]:
        return False
    return bool(_PAYMENT.fullmatch(form[:frequency.start()] + "@" + form[frequency.end():]))


_REQUEST = (
    r"(?:(?:could|can|may) (?:i|we) (?:see|view|visit|tour) (?:a |the )?(?:sample |model )?"
    r"(?:unit|apartment|flat)|(?:can|could) (?:you|someone) show (?:me|us) around|"
    r"is there a (?:viewing|visit) slot(?: tomorrow| today)?|"
    r"(?:please |(?:my (?:wife|husband|partner) and i|i|we) want to |(?:could|can) (?:i|we|you) )?"
    r"(?:book|arrange|schedule) (?:a |the )?(?:viewing|tour|visit)|"
    r"(?:i|we)(?:'d| would) like to (?:tour|visit|see) the (?:unit|flat|apartment)"
    r"(?: with (?:my|our) (?:dad|mom|parents|wife|husband|family))?|"
    r"(?:i|we)(?:'d| would) (?:like|love) (?:a tour|a viewing|to visit)|"
    r"happy to come in and look around|"
    r"(?:ممكن|ينفع|عايز[ةه]?|حاب[بة]?|محتاج[ةه]?) (?:[أان]زور (?:الشقة|الوحدة)|"
    r"[أان]شوف (?:الشقة|الوحدة|النموذج)|[أان]عاين|معاينة|أعدي أشوفها|أجيلكم للمعاينة)"
    r"(?: مع (?:أخويا|أختي|مراتي|جوزي|أهلي))?)"
)
_HOME = re.compile(
    rf"(?P<visit>{_REQUEST})(?: (?:for a |a |شقة |لشقة )?(?P<rooms>{_BED}))?"
    rf"(?: (?:in |في )?(?P<area>{_DISTRICT}))?"
    rf"(?: لشقة (?P<arabic_rooms>{_BED}))?[?؟]?"
)
_VISIT_WORD = re.compile(
    r"\b(?:see|view|visit|tour|viewing|show (?:me|us) around|look around|"
    r"[أان]زور|[أان]شوف(?:ها)?|[أان]عاين|(?:لل)?معاينة)\b"
)
_CORRECT_ROOMS = re.compile(rf"(?:actually|correction|تصحيح|تعديل)[،,]? ({_BED})")
_JOINT = re.compile(
    rf"my (?:wife|husband|partner) and i (?:need|want|are looking for) ({_BED}) in ({_DISTRICT})"
)
_AREA_CHOICE = re.compile(rf"({_DISTRICT}) (?:مناسب|مناسبة|works for (?:me|us))")
_DATE = re.compile(
    r"(?:must have |i need |we need )?(?:keys|delivery|handover|move in|[أان]سكن|[أان]ستلم|(?:ال)?تسليم) "
    r"(by|before|قبل|لحد|بحد أقصى) (20\d\d)"
)


def clauses(text: str):
    """Keep visit idioms intact and separate the balance from the deposit."""
    for sentence in re.split(r"[؛;!\n]|(?<=[?؟])|\.(?!\d)", text):
        for part in re.split(r"\s+والباقي\s+|\s+و(?=(?:نقدر ندفع|أقدر أدفع) )", sentence):
            normalized = part.strip().translate(_DIGITS).casefold()
            if _HOME.fullmatch(normalized) or _JOINT.fullmatch(normalized):
                yield part.strip()
            else:
                yield from _parts(part)


def confirms(part: str, facts: list[Fact]) -> bool:
    """Recompute the exact field set. A matching substring alone never suffices."""
    if not facts or any(f.quote not in part for f in facts):
        return False
    values = {f.field: f.value for f in facts}
    if len(values) != len(facts):
        return False
    text = part.casefold().translate(_DIGITS).replace("’", "'")
    quotes = {f.field: f.quote.casefold().translate(_DIGITS) for f in facts}
    if any(f.explicit_correction for f in facts):
        correction = _CORRECT_ROOMS.fullmatch(text)
        return bool(correction and values == {"bedrooms": _bedrooms(correction[1])}
                    and correction[1] in quotes["bedrooms"])
    if amount := _AMOUNT.search(text):
        if not _YEAR.fullmatch(amount[0]) and _schedule(text, amount, values, quotes):
            return True
        pattern = _LIMITS.get(facts[0].field)
        if pattern and len(facts) == 1 and not _YEAR.fullmatch(amount[0]) and amount[0] in quotes[facts[0].field]:
            form = text[:amount.start()] + "#" + text[amount.end():]
            return bool(re.fullmatch(pattern, form) and _value(amount[0]) == facts[0].value)
    if deadline := _DATE.fullmatch(text):
        year = int(deadline[2]) - int(deadline[1] in ("before", "قبل"))
        return values == {"handover_by": f"{year}-12-31"} and deadline[2] in facts[0].quote.translate(_DIGITS)
    if area := _AREA_CHOICE.fullmatch(text):
        return values == {"district": "fifth_settlement"} and area[1] in quotes["district"]
    if joint := _JOINT.fullmatch(text):
        return (values == {"district": "fifth_settlement", "bedrooms": _bedrooms(joint[1])}
                and joint[1] in quotes["bedrooms"] and joint[2] in quotes["district"])
    home = _HOME.fullmatch(text)
    if not home or not _VISIT_WORD.search(quotes.get("wants_visit", "")):
        return False
    if home["rooms"] and home["arabic_rooms"]:
        return False
    expected = {"wants_visit": True}
    if home["area"]:
        if home["area"] not in quotes.get("district", ""):
            return False
        expected["district"] = "fifth_settlement"
    if rooms := home["rooms"] or home["arabic_rooms"]:
        if rooms not in quotes.get("bedrooms", ""):
            return False
        expected["bedrooms"] = _bedrooms(rooms.removesuffix(" نوم"))
    return values == expected
