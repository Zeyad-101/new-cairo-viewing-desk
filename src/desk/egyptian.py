"""Whole Egyptian Arabic expressions. Normalization never changes stored quotes."""

import re

from desk.answers import _bedrooms, phone_like
from desk.explicit import _BED
from desk.fields import Fact, _DIGITS
from desk.risk_money import _AMOUNT, _CADENCE, _YEAR, _evidence, _value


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
    r"(?:(?:اقصي ميعاد لل|ال)?(?:استلام|تسليم)|[ان]ستلم|[ان]سكن|[ان]نقل)"
    r"(?: يكون)? (?P<when>قبل|لحد(?: نهايه| اخر)?|بحد اقصي|اخر|نهايه|بنهايه|في موعد اقصاه)"
    r" (?:سنه )?(?P<year>20\d\d)(?: بالكتير| لو سمحت)?"
)
_FAMILY = r"(?:اهلي|اخويا|اختي|جوزي|مراتي|والدي|والدتي|ابويا|امي)"
_REQUEST = re.compile(
    r"(?:(?:لو سمحت|من فضلك|تمام) )?"
    r"(?:(?:احجز|احجزو|رتب|رتبو|حدد|حددو)لي (?:ميعاد )?(?:لل)?(?:معاينه|زياره)|"
    r"(?:ممكن|ينفع|اقدر|نقدر|عايز(?:ه|ين)?|عاوز(?:ه|ين)?|حاب(?:ه|ب|ين)?|محتاج(?:ه|ين)?|نفسي)"
    r" (?:(?:اجي|نيجي|اعدي|نعدي) )?"
    r"(?:[ان]عاين(?:ها| الشقه| الوحده)?|[ان]زور (?:الشقه|الوحده|النموذج)|"
    r"[ان]شوف(?:ها| الشقه| الوحده| النموذج)|[ان]تفرج علي (?:الشقه|الوحده)|"
    r"(?:(?:تيجوا )?(?:ترتبولي|تحجزولي|[ان]حجز|[ان]حدد) )?(?:ميعاد )?(?:لل)?معاينه))"
    rf"(?: علي الطبيعه| بنفسي| بنفسنا| (?:مع |انا و){_FAMILY})?"
)
_WHEN = re.compile(
    r" (?:بكره|بكرا|النهارده|بعد الشغل|بعد اذنك|لو سمحت|"
    r"(?:يوم )?(?:السبت|الاحد|الحد|الاتنين|الثلاثاء|التلات|الاربعاء|الخميس|الجمعه))$"
)
_DECLINE = re.compile(
    r"(?:مش (?:مهتم(?:ه|ين)? بالمعاينه|(?:عايز|عاوز)(?:ه|ين)? (?:معاينه|[ان]عاين))|"
    r"بلاش معاينه)(?: حاليا| دلوقتي| دلوقت)?"
)
_VISIT = re.compile(r"\b(?:[ان]عاين(?:ها)?|[ان]شوف(?:ها)?|[ان]تفرج|[ان]زور|(?:بال|لل)?(?:معاينه|زياره))\b")
_SEARCH = re.compile(
    r"(?:(?:انا|احنا) )?(?:(?:عايز|عاوز|محتاج)(?:ه|ين)?|بن?دور(?: علي)?|"
    r"يناسبني|يناسبنا|بن?تفرج علي شقق|"
    r"(?:كنت )?بسال (?:علي|عن)|هشتري|هختار|(?:لو سمحت )?(?:في حاجه|موجود))"
)
_AREA = re.compile(r"\bالتجمع(?: الخامس)?\b")
_ROOMS = re.compile(rf"\b(?:{_BED}|[1-9] (?:غرفه|اوضه)(?: نوم)?)\b")
_HOME = re.compile(r"(?:^| )(?:(?:شقه|وحده) )?(?:#(?: (?:في |ف )?@)?|(?:في |ف )?@(?: (?:شقه )?#)?)$")
_PRICE = re.compile(
    r"(?:(?:ميزانيتي|ميزانيتنا|الميزانيه|سقفي|حدي|الحد(?: الاقصي)?|اخري|اخرنا)"
    r"(?: لحد| في السعر| في الشقه| للشقه| للوحده)? #(?: (?:للشقه|للوحده)(?: كلها)?)?|"
    r"(?:اقدر ادفع|نقدر ندفع) في (?:الشقه|الوحده) كلها #|"
    r"السقف (?:بتاعي|بتاعنا) (?:للشقه|للوحده) #|اقصي ميزانيه #|"
    r"(?:اجمالي )?(?:تمن|ثمن) الشقه # بالكتير|لحد # اجمالي|"
    r"(?:حد الشراء|سقف الشراء|ميزانيه الشراء) #|(?:اجمالي السعر|السعر)(?: لحد| في السعر)? #|"
    r"# (?:للشقه|اجمالي|ميزانيتي|للوحده))(?: بالكتير| بس| حد اقصي)?"
)
_DEPOSIT = re.compile(
    r"# جاهز(?:ه|ين)? للمقدم|"
    r"(?:(?:معايا|معانا|متاح|المتاح|هحط|هنحط|هدفع|هندفع|اقدر ادفع|نقدر ندفع|شايل(?:ه|ين)?) )?"
    r"(?:(?:المقدم|مقدمي|مقدمنا|للمقدم|مقدم|دفعه اولي) #|# (?:للمقدم|مقدم|دفعه اولي))(?: بس| بالكتير)?"
)
_PAY = r"(?:(?:اقدر|هقدر|هنقدر|نقدر) (?:ادفع|اقسط|اسدد|ندفع|نقسط|نسدد)|هدفع|هندفع|هقسط|هنقسط)"
_SCHEDULE = re.compile(
    r"(?:بدفع|بندفع) @ لحد #|"
    r"(?:(?:بالنسبه للاقساط|بالنسبه للقسط|مرتاح مع|مرتاحه مع) )?"
    rf"(?:(?:القسط|قسط|اقصي قسط|قسطي|القسط بتاعي|اخري|اخرنا|"
    rf"(?:اخري|حدي|سقفي|اخرنا) في القسط|{_PAY}) )?"
    rf"(?:# @|@ (?:{_PAY} )?#)(?: بالكتير| بس| مناسب| تمام| ماشي|"
    r" (?:ا|ه|هن|ن)قدر عليهم| ده اخر قسط (?:ا|ن)قدر عليه)?"
)


def joined_phrase(part: str) -> bool:
    """Keep companions, affordability statements and alternative amounts intact."""
    text = _WHEN.sub("", _plain(part).rstrip("?؟"))
    return bool(re.search(rf" مع {_FAMILY}$|^مرتاحه? مع |\bو?بين\b.+[ ،,]و", text))


def _money(part, values, facts):
    # Keep the spelling of compound amounts such as مليون ومية ألف until
    # after the amount and cadence have been checked against their quotes.
    text = part.translate(_DIGITS)
    amount = _AMOUNT.search(text)
    if not amount or _YEAR.fullmatch(amount[0]) or part.endswith(("?", "؟")):
        return False
    form = text[:amount.start()] + "#" + text[amount.end():]
    frequencies = [values["cadence"]] if "cadence" in values else []
    if not all(_evidence(f, part, amount[0], frequencies) for f in facts):
        return False
    form = re.sub(r"^(?:بص |بصي )?(?:انا |احنا )?", "", _plain(form))
    form = re.sub(r"# جنيه\b", "#", form)
    for role, pattern in (("price_max", _PRICE), ("down_max", _DEPOSIT)):
        if values.keys() == {role}:
            return bool(pattern.fullmatch(form))
    if values.keys() != {"installment_max", "cadence"}:
        return False
    # Normalizing ة to ه changes the spelling of سنة in كل ربع سنة.
    frequency = _CADENCE[values["cadence"]].search(form.replace("سنه", "سنة"))
    if not frequency:
        return False
    form = form[:frequency.start()] + "@" + form[frequency.end():]
    return bool(_SCHEDULE.fullmatch(form))


def _home(text, values, quotes):
    """Bind each housing marker to its own evidence before checking intent."""
    text = text.rstrip("?؟")
    if values.get("wants_visit") is True:
        text = _WHEN.sub("", text)
    expected = {}
    if area := _AREA.search(text):
        if area[0] not in quotes.get("district", ""):
            return False
        expected["district"] = "fifth_settlement"
        text = _AREA.sub("@", text, count=1)
    if rooms := _ROOMS.search(text):
        count = rooms[0].removesuffix(" نوم")
        if count not in quotes.get("bedrooms", ""):
            return False
        expected["bedrooms"] = _bedrooms(count.removesuffix("ه"))
        text = _ROOMS.sub("#", text, count=1).replace("# للنوم", "#")
    if expected:
        # The location and room count may occur in either order.
        home = _HOME.search(text)
        if not home:
            return False
        text = text[:home.start()].strip()
        if values.get("wants_visit") is True:
            text = text.removesuffix(" حاجه")
    if values.get("wants_visit") is True:
        return bool((expected | {"wants_visit": True}) == values and _REQUEST.fullmatch(text)
                    and _VISIT.search(quotes["wants_visit"]))
    return bool(expected and values == expected and (not text or _SEARCH.fullmatch(text)))


def confirms_arabic(part: str, facts: list[Fact]) -> bool:
    """The caller checks uniqueness and verbatim evidence before normalization."""
    if not re.search("[ء-ي]", part) or "#" in part or "@" in part:
        return False
    text = _plain(part)
    values = {f.field: f.value for f in facts}
    quotes = {f.field: _plain(f.quote) for f in facts}
    if values.keys() & {"price_max", "down_max", "installment_max"}:
        return _money(part, values, facts)
    if values.keys() & {"district", "bedrooms"} or values.get("wants_visit") is True:
        return _home(text, values, quotes)
    if len(facts) != 1:
        return False
    fact = facts[0]
    quote = quotes[fact.field]
    if fact.field == "wants_visit" and _VISIT.search(quote):
        return bool(_DECLINE.fullmatch(text) and re.match(r"(?:مش|بلاش)\b", quote))
    if fact.field == "handover_by" and (match := _DEADLINE.fullmatch(text)):
        year = int(match["year"]) - int(match["when"] == "قبل")
        return match["year"] in quote and fact.value == f"{year}-12-31"
    return False


def standalone(text: str) -> list[Fact]:
    """Read a self-contained reply only if one complete Arabic expression fits."""
    part = text.strip().removesuffix(".").strip()
    if len(part) > 128 or phone_like(part) or needs_consultant(part):
        return []
    plain = _plain(part)
    if _REQUEST.fullmatch(plain.rstrip("?؟")):
        return [Fact(field="wants_visit", value=True, quote=part)]
    if deadline := _DEADLINE.fullmatch(plain):
        year = int(deadline["year"]) - int(deadline["when"] == "قبل")
        return [Fact(field="handover_by", value=f"{year}-12-31", quote=part)]
    raw = part.translate(_DIGITS)
    token = _AMOUNT.search(raw)
    if not token or not (value := _value(token[0])) or value < 1000 or 1900 <= value <= 2100:
        return []
    for field in ("price_max", "down_max", "installment_max"):
        # A quoted unit price, even if exact, is not a buyer's ceiling.
        if field == "price_max" and not re.search(
            r"\b(?:ميزانيتي|ميزانيتنا|الميزانيه|سقفي|حدي|الحد|اخري|اخرنا|"
            r"(?:حد|سقف|ميزانيه) الشراء|بالكتير|حد اقصي|اقصي ميزانيه|"
            r"اقدر ادفع|نقدر ندفع|السقف بتاعي|السقف بتاعنا)\b", plain
        ):
            continue
        # Digit translation preserves offsets. Store the original spelling
        # of each payment component while validating the full reply.
        quote = part[token.start():token.end()] if field == "installment_max" else part
        facts = [Fact(field=field, value=value, quote=quote)]
        if field == "installment_max":
            for name, pattern in _CADENCE.items():
                if match := pattern.search(raw):
                    facts.append(Fact(field="cadence", value=name, quote=part[match.start():match.end()]))
        if confirms_arabic(part, facts):
            return facts
    return []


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
