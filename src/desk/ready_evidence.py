"""Closed clause forms for verifying narrow model quotes in buyer messages."""

import re

from desk.answers import _bedrooms
from desk.clarification import Issue, _parts
from desk.egyptian import confirms_arabic, joined_phrase
from desk.explicit import _BED, _DISTRICT
from desk.fields import Fact, _DIGITS
from desk.risk_money import _AMOUNT, _CADENCE, _YEAR, _evidence, _value

_DEFERRED = {
    "district": r"(?:we |i )?can(?:not|'t) (?:agree on|decide on) (?:the )?(?:area|district)",
    "down_max": r"(?:the )?(?:deposit|down payment)|مش متأكد[ةه]? من (?:المقدم|الدفعة الأولى)|المقدم هعرفه بعدين",
    "installment_max": (r"(?:the )?(?:instal{1,2}ments?|payment plan)|لسه مش عارف[ةه]? هقدر [أا]قسط كام|"
                        r"(?:لسه )?مش عارف(?:[ةه]|ين)? القسط (?:يكون )?كام(?: لسه)?"),
    "handover_by": (r"(?:لسه )?(?:هقرر|هنقرر|هأكدلك|هنأكدلك) (?:آخر )?ميعاد "
                    r"(?:لل|ال)(?:تسليم|استلام)"),
    "wants_visit": r"(?:the )?(?:viewing|visit)|(?:لسه بشوف|هشوف) (?:موضوع )?المعاينة",
}
_UNDECIDED = {
    "السعر": "price_max", "الميزانية": "price_max", "المقدم": "down_max",
    "القسط": "installment_max", "الأقساط": "installment_max", "الاقساط": "installment_max",
    "الاستلام": "handover_by", "التسليم": "handover_by", "عدد الغرف": "bedrooms",
    "المنطقة": "district", "المعاينة": "wants_visit",
}


def deferred(part: str) -> Issue | None:
    """Only explicit open topics can be answered by a later verified fact."""
    text = part.casefold().replace("’", "'").removesuffix(" yet")
    if text.startswith("ولسه "):
        text = text[1:]
    if calculating := re.fullmatch(r"(المقدم|القسط|الميزانية) لسه ب(?:ا|ن)?حسبه[ا]?", text):
        return Issue(_UNDECIDED[calculating[1]], (), [], part)
    # Either endpoint could be the buyer's limit. A later reply must
    # explicitly select one amount and give its frequency.
    if text.startswith("القسط "):
        normalized = text.translate(_DIGITS)
        # Separate the alternatives before parsing amounts. The conjunction
        # can also appear inside a compound amount such as مليون وربع.
        match = re.fullmatch(
            r"القسط (?:بين (.+?) و ?(.+)|(.+?) [أا]و (.+)|يا (.+?) يا (.+))", normalized
        )
        amounts = [a for a in match.groups() if a] if match else []
        if amounts and all(_AMOUNT.fullmatch(a) for a in amounts):
            choices = tuple(map(_value, amounts))
            if len(set(choices)) == 2 and all(n and n >= 1000 and not 1900 <= n <= 2100 for n in choices):
                return Issue("installment_max", choices, [], part)
    later = re.fullmatch(
        r"(.+) (?:لسه )?(?:هحدده[ا]?|هنحدده[ا]?|هأكده[ا]?|هعرفه[ا]?|هقرره[ا]?) (?:بعدين|بعد كده)", text
    )
    if later and (field := _UNDECIDED.get(later[1])):
        return Issue(field, (), [], part)
    if pending := re.fullmatch(
        r"(?:لسه ما? ?(?:حددتش|حددناش|قررتش|قررناش)|(?:لسه )?مش محدد(?:ة|ين)?|"
        r"لسه مش متفقين على) (.+?)(?: دلوقتي)?", text
    ):
        if field := _UNDECIDED.get(pending[1]):
            return Issue(field, (), [], part)
    for field, pattern in _DEFERRED.items():
        if field != "district" and text.isascii():
            pattern = rf"(?:(?:i'm |we're )?still (?:checking|figuring out|deciding on)) (?:{pattern})"
        if re.fullmatch(pattern, text):
            return Issue(field, (), [], part)
    return None


_LIMITS = {
    "down_max": (
        r"(?:my |our |the )?(?:deposit|down payment|upfront)(?: is| confirmed at| of)? #|"
        r"(?:(?:i|we) can put )?# (?:cash )?(?:(?:as|for) (?:the |a )?)?"
        r"(?:deposit|down payment|down|upfront|at signing|on signing)|"
        r"(?:i|we) have # saved for (?:the )?(?:deposit|down payment)|"
        r"(?:المتاح |معايا |معانا |هن?حط |[أنه]دفع )?"
        r"(?:(?:المقدم|مقدم[يى]?|مقدمنا|دفعة أولى) #|# (?:مقدم|دفعة أولى))(?: بس| بالكتير)?"
    ),
    "price_max": (
        r"(?:my |our |the )?(?:budget|price ceiling|total budget|price limit)(?: is| of)? #|"
        r"# (?:total|overall|all in|max|is (?:my|our) (?:ceiling|limit)|للشقة كلها|إجمالي)|"
        r"(?:الحد|حدي|سقفي|سقفنا|ميزانيتي|ميزانيتنا|آخري|آخرنا)(?: في السعر| للشقة)? #|"
        r"(?:آخر|أقصى) سعر #|السعر (?:لحد|مايزيدش عن) #"
    ),
}
_PROPERTY = re.compile(
    rf" (?:(?:for a |لشقة |في شقة |و)?(?P<rooms>{_BED}) )?"
    rf"(?:in|في) (?P<area>{_DISTRICT})$"
)


def _limit(text, amount, values, quotes):
    """Check one amount with an optional property description, in either language."""
    roles = values.keys() & _LIMITS.keys()
    if len(roles) != 1:
        return False
    role = next(iter(roles))
    if amount[0] not in quotes[role] or _value(amount[0]) != values[role]:
        return False
    form = text[:amount.start()] + "#" + text[amount.end():]
    expected = {role: values[role]}
    if home := _PROPERTY.search(form):
        if home["area"] not in quotes.get("district", ""):
            return False
        expected["district"] = "fifth_settlement"
        if rooms := home["rooms"]:
            if rooms not in quotes.get("bedrooms", ""):
                return False
            expected["bedrooms"] = _bedrooms(rooms.removesuffix(" نوم"))
        form = form[:home.start()]
        if role == "price_max" and form in ("my limit is #", "our limit is #"):
            form = "price limit is #"
    return values == expected and bool(re.fullmatch(_LIMITS[role], form))


_PAYMENT = re.compile(
    r"(?:(?:i|we) can (?:pay|manage|afford) |(?:my |our )?instal{1,2}ments? (?:of |up to )?|"
    r"(?:بالنسبة للقسط |القسط )?(?:آخري |آخرنا |نقدر ندفع |أقدر أدفع )?)"
    r"(?:egp )?#(?: egp| جنيه)? @"
    r"(?: works(?: for (?:me|us))?| is (?:fine|manageable|doable)| until it's paid off| مناسب| بالكتير)?"
)


def _schedule(part, amount, values, facts):
    # Preserve the original evidence while checking amount, frequency and
    # surrounding words separately. Extra amounts or conditions fail closed.
    if values.keys() != {"installment_max", "cadence"}:
        return False
    if not all(_evidence(f, part, amount[0], [values["cadence"]]) for f in facts):
        return False
    cadence = _CADENCE[values["cadence"]]
    text = part.casefold().translate(_DIGITS).replace("’", "'")
    form = text[:amount.start()] + "#" + text[amount.end():]
    frequency = cadence.search(form)
    if not frequency:
        return False
    return bool(_PAYMENT.fullmatch(form[:frequency.start()] + "@" + form[frequency.end():]))


_REQUEST = (
    r"(?:(?:could|can|may) (?:i|we) (?:see|view|visit|tour) (?:a |the )?(?:sample |model )?"
    r"(?:unit|apartment|flat)|(?:can|could) (?:you|someone) show (?:me|us) around|"
    r"is there a (?:viewing|visit) slot(?: tomorrow| today)?|"
    r"(?:please |(?:my (?:wife|husband|partner) and i|i|we) want to |(?:could|can) (?:i|we|you) )?"
    r"(?:book|arrange|schedule) (?:a |the )?(?:viewing|tour|visit)|"
    r"(?:i|we)(?:'d| would) like to (?:tour|visit|see) the (?:unit|flat|apartment)"
    r"(?: in person| with (?:my|our) (?:dad|mom|parents|wife|husband|family))?|"
    r"(?:i|we)(?:'d| would) (?:like|love) (?:a tour|a viewing|to visit)|"
    r"happy to come in and look around|"
    r"(?:ممكن|ينفع|عايز[ةه]?|حاب[بة]?|محتاج[ةه]?) (?:[أان]زور (?:الشقة|الوحدة)|"
    r"[أان]شوف (?:الشقة|الوحدة|النموذج)|[أان]عاين|معاينة|أعدي أشوفها|أجيلكم للمعاينة)"
    r"(?: مع (?:أخويا|أختي|مراتي|جوزي|أهلي))?)"
)
_HOME = re.compile(
    rf"(?:(?:yes|sure|تمام|أيوه)[,،] )?(?P<visit>{_REQUEST})(?: (?:for a |a |شقة |لشقة )?(?P<rooms>{_BED}))?"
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


def _payment_clauses(text: str):
    """Split a second payment only if the amount has its own frequency.

    The same Arabic conjunction joins the fractions in a compound amount.
    Work on normalized text but keep offsets into the original evidence.
    """
    normalized = text.translate(_DIGITS).lower()
    start = 0
    if len(normalized) == len(text):
        for match in re.finditer(r"\s+(?:و|then\s+)", normalized):
            tail = normalized[match.end():]
            amount = _AMOUNT.match(tail)
            if (amount and any(p.match(tail[amount.end():].lstrip()) for p in _CADENCE.values())
                    and _value(amount[0]) is not None):
                yield text[start:match.start()]
                start = match.end()
    yield text[start:]


def clauses(text: str):
    """Keep visit idioms intact and separate the balance from the deposit."""
    # Keep an affirmation attached to the visit it confirms, just as we
    # keep a correction marker attached to the replacement value.
    boundary = r"[؛;!\n]|(?<=[?؟])|\.(?!\d)|(?<!تصحيح)(?<!تعديل)(?<!أيوه)(?<!تمام)،"
    start = 0
    for match in re.finditer(boundary, text):
        # A comma can precede the second endpoint of an undecided range.
        if (match[0] == "،" and re.search(r"\bو?بين\b", text[start:match.start()])
                and re.match(r"\s*و\s*\d", text[match.end():])):
            continue
        yield from _sentence_clauses(text[start:match.start()])
        start = match.end()
    yield from _sentence_clauses(text[start:])


def both_payments_pending(part: str) -> bool:
    return bool(re.fullmatch(r"(?:المقدم والقسط|القسط والمقدم) لسه ب(?:ا|ن)?حسبهم", part.strip()))


def _sentence_clauses(sentence: str):
    if both_payments_pending(sentence):
        yield sentence.strip()
        return
    for part in re.split(
        r"\s+والباقي\s+|\s+و(?=(?:نقدر ندفع|[أا]قدر أدفع|المتاح|معانا|مقدمي|مقدمنا|"
        r"هنحط|هندفع|هدفع|حدي|سقفي|آخرنا|نستلم|نسكن|ينفع|احجزلي|عاوز[ةه]?|"
        r"لازم [أا]ستلم|الحد|[أا]قص[ىي] قسط|مرتاح[ةه]? مع) )", sentence
    ):
        normalized = part.strip().translate(_DIGITS).casefold()
        if _HOME.fullmatch(normalized) or _JOINT.fullmatch(normalized) or joined_phrase(part):
            yield part.strip()
        else:
            for payment in _payment_clauses(part):
                yield from _parts(payment)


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
    if confirms_arabic(part, facts):
        return True
    if (amount := _AMOUNT.search(text)) and not _YEAR.fullmatch(amount[0]):
        return _schedule(part, amount, values, facts) or _limit(text, amount, values, quotes)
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
