"""Whole Egyptian Arabic expressions. Normalization never changes stored quotes."""

import re

from desk.answers import _bedrooms
from desk.explicit import _BED
from desk.fields import Fact, _DIGITS
from desk.risk_money import _AMOUNT, _CADENCE, _YEAR, _value


def _plain(text: str) -> str:
    text = text.translate(_DIGITS).translate(str.maketrans("أإآىة", "ااايه"))
    return " ".join(re.sub(r"[\u0640\u064b-\u0652]", "", text).split())


_UNSUPPORTED = re.compile(
    r"\b(?:عن بعد|افتراضيه?|فيديو كول|مكالمه فيديو|بث مباشر|"
    r"(?:ع|ب)?(?:ال)?(?:زوو?م|واتس ?اب|اون ?لاين)|(?:ع|ب)ال(?:نت|فيديو|صور)|"
    r"(?:بس|لكن) (?:لازم|لسه|محتاج|بشرط|لو|مستني|ما?قدرش|مش هقدر)|"
    r"مكان (?:للعربيه|للركنه)|(?:موافقه|هسال|هراجع) البنك)\b"
)


def needs_consultant(text: str) -> bool:
    """A remote tour or unresolved condition cannot authorize an in-person offer."""
    normalized = _plain(text)
    return bool(_UNSUPPORTED.search(normalized) or (
        _VISIT.search(normalized) and re.search(r"\b(?:من البيت|من خلال مكالمه)\b", normalized)
    ))


_DEADLINE = re.compile(
    r"(?:(?:لازم|عايزه?|محتاجه?|عايزين|محتاجين) )?"
    r"(?:(?:ال)?(?:استلام|تسليم)|[ان]ستلم|[ان]سكن|[ان]نقل)"
    r"(?: يكون)? (?P<when>قبل|لحد|بحد اقصي|اخر|نهايه|بنهايه|في موعد اقصاه)"
    r" (?:سنه )?(?P<year>20\d\d)(?: بالكتير| لو سمحت)?"
)
_REQUEST = re.compile(
    r"(?:(?:لو سمحت|من فضلك|تمام) )?"
    r"(?:(?:احجز|احجزو|رتب|رتبو|حدد|حددو)لي (?:ميعاد )?(?:لل)?(?:معاينه|زياره)|"
    r"(?:ممكن|ينفع|عايز(?:ه|ين)?|عاوز(?:ه|ين)?|حاب(?:ه|ب|ين)?|محتاج(?:ه|ين)?|نفسي)"
    r" (?:(?:اجي|نيجي|اعدي|نعدي) )?"
    r"(?:[ان]عاين(?:ها| الشقه| الوحده)?|[ان]زور (?:الشقه|الوحده|النموذج)|"
    r"[ان]شوف(?:ها| الشقه| الوحده| النموذج)|[ان]تفرج علي (?:الشقه|الوحده)|"
    r"(?:(?:تيجوا )?(?:ترتبولي|تحجزولي|[ان]حجز|[ان]حدد) )?(?:ميعاد )?(?:لل)?معاينه))"
    r"(?: علي الطبيعه| بنفسي| بنفسنا| (?:مع |انا و)(?:اهلي|اخويا|اختي|جوزي|مراتي))?[؟?]?"
)
_DECLINE = re.compile(
    r"(?:مش (?:مهتم(?:ه|ين)? بالمعاينه|(?:عايز|عاوز)(?:ه|ين)? (?:معاينه|[ان]عاين))|"
    r"بلاش معاينه)(?: حاليا| دلوقتي| دلوقت)?"
)
_VISIT = re.compile(r"\b(?:[ان]عاين(?:ها)?|[ان]شوف(?:ها)?|[ان]تفرج|[ان]زور|(?:بال|لل)?(?:معاينه|زياره))\b")
_SEARCH = re.compile(
    r"(?:(?:انا|احنا) )?(?:(?:عايز|عاوز|محتاج)(?:ه|ين)?|بن?دور(?: علي)?) "
    rf"(?:شقه )?(?P<rooms>{_BED}) (?:في|ف) (?P<area>التجمع(?: الخامس)?)"
)
_PRICE = re.compile(
    r"(?:(?:ميزانيتي|ميزانيتنا|سقفي|حدي|الحد|اخري|اخرنا)"
    r"(?: لحد| في السعر)? #(?: (?:للشقه|للوحده)(?: كلها)?)?|"
    r"(?:اجمالي السعر|السعر)(?: لحد| في السعر)? #|"
    r"# (?:للشقه|اجمالي|ميزانيتي|للوحده))(?: بالكتير| بس| حد اقصي)?"
)
_DEPOSIT = re.compile(
    r"(?:(?:معايا|معانا|متاح|المتاح|هحط|هنحط|هدفع|هندفع) )?"
    r"(?:(?:المقدم|مقدمي|مقدمنا|للمقدم|مقدم|دفعه اولي) #|# (?:للمقدم|مقدم|دفعه اولي))(?: بس| بالكتير)?"
)
_PAY = r"(?:(?:اقدر|هقدر|هنقدر|نقدر) (?:ادفع|اقسط|ندفع|نقسط)|هدفع|هندفع|هقسط|هنقسط)"
_SCHEDULE = re.compile(
    rf"(?:(?:القسط|قسطي|القسط بتاعي|اخري في القسط|{_PAY}) )?"
    rf"(?:# @|@ (?:{_PAY} )?#)(?: بالكتير| بس| مناسب| تمام| (?:ا|ه|هن|ن)قدر عليهم)?"
)


def _money(text, values, quotes):
    amount = _AMOUNT.search(text)
    if not amount or _YEAR.fullmatch(amount[0]):
        return False
    form = text[:amount.start()] + "#" + text[amount.end():]
    for role, pattern in (("price_max", _PRICE), ("down_max", _DEPOSIT)):
        if values.keys() == {role}:
            return bool(pattern.fullmatch(form) and amount[0] in quotes[role]
                        and _value(amount[0]) == values[role])
    if values.keys() != {"installment_max", "cadence"}:
        return False
    frequency = _CADENCE[values["cadence"]].search(form)
    if not frequency or frequency[0] not in quotes["cadence"]:
        return False
    form = form[:frequency.start()] + "@" + form[frequency.end():]
    return bool(_SCHEDULE.fullmatch(form) and amount[0] in quotes["installment_max"]
                and _value(amount[0]) == values["installment_max"])


def confirms_arabic(part: str, facts: list[Fact]) -> bool:
    """The caller checks uniqueness and verbatim evidence before normalization."""
    if not re.search("[ء-ي]", part):
        return False
    text = _plain(part)
    values = {f.field: f.value for f in facts}
    quotes = {f.field: _plain(f.quote) for f in facts}
    if match := _SEARCH.fullmatch(text):
        rooms = match["rooms"].removesuffix(" نوم")
        return (values == {"district": "fifth_settlement", "bedrooms": _bedrooms(rooms)}
                and rooms in quotes["bedrooms"] and match["area"] in quotes["district"])
    if values.keys() & {"price_max", "down_max", "installment_max"}:
        return _money(text, values, quotes)
    if len(facts) != 1:
        return False
    fact = facts[0]
    quote = quotes[fact.field]
    if fact.field == "wants_visit" and _VISIT.search(quote):
        if fact.value:
            return bool(_REQUEST.fullmatch(text))
        return bool(_DECLINE.fullmatch(text) and re.match(r"(?:مش|بلاش)\b", quote))
    if fact.field == "handover_by" and (match := _DEADLINE.fullmatch(text)):
        year = int(match["year"]) - int(match["when"] == "قبل")
        return match["year"] in quote and fact.value == f"{year}-12-31"
    return False


def exclusive_year(parts: list[str], facts: list[Fact]) -> list[Fact]:
    """Repair only the inclusive year-end interpretation of an explicit قبل year."""
    dates = [f for f in facts if f.field == "handover_by"]
    if len(dates) != 1 or dates[0].explicit_correction:
        return facts
    date = dates[0]
    sources = [part for part in parts if date.quote in part]
    if len(sources) != 1:
        return facts
    match = _DEADLINE.fullmatch(_plain(sources[0]))
    if not match or match["when"] != "قبل" or date.value != match["year"] + "-12-31":
        return facts
    if not re.search(rf"\bقبل (?:سنه )?{match['year']}\b", _plain(date.quote)):
        return facts
    fixed = date.model_copy(update={"value": f"{int(match['year']) - 1}-12-31"})
    return [fixed if f is date else f for f in facts]
