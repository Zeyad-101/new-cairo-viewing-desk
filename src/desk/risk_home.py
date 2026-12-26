"""Verify model-selected nonfinancial buyer facts."""

import calendar
import re
from collections import Counter
from datetime import date, timedelta

from desk.answers import _COUNTS
from desk.explicit import _BED, _DISTRICT, _DUAL, _ROOM
from desk.fields import Fact, _CORRECTION, _DIGITS, _UNCERTAIN
from desk.partial import _MONTH, _MONTHS


_SPLIT = re.compile(r"[،؛;!\n]|(?<=[?؟])|[.,](?!\d|\s+\d{4}\b)")
_ROOMS = re.compile(rf"\b(?:و?ب?{_BED}|[1-9]\s?br)\b")
_AREA = re.compile(rf"\b{_DISTRICT}\b")
_DELIVERY = re.compile(
    r"\b(?:hand[ -]?over|delivery|deliver|keys|possession|move in|move-in|"
    r"و?(?:(?:ال|لل)?(?:استلام|تسليم)|[أان]ستلم))\b"
)
_TOUR = re.compile(
    r"\b(?:visits?|tour(?:s|ing)?|viewings?|walk[ -]?through|(?:see|view) (?:it|(?:this |the |a )?"
    r"(?:unit|flat|apartment|place|property))|show (?:me|us) around|take a look|"
    r"و?(?:(?:ال|لل)?(?:معاين(?:[ةه]|ات)|زيار[ةه])|[نهأا]عاين|[أان]شوف(?:ها| (?:ال)?شقة)|[أان]تفرج))\b"
)
_SATURDAY = re.compile(r"\b(?:saturday|السبت)\b")
_MARKERS = {
    "district": _AREA,
    "bedrooms": re.compile(rf"\b(?:{_ROOM}|و?ب?{_DUAL}|\d+\s?br)\b"),
    "handover_by": _DELIVERY,
    "wants_visit": _TOUR,
    "visit_preference": _SATURDAY,
}
_AMBIGUOUS = re.compile(
    rf"{_UNCERTAIN}|\b(?:if|unless|either|instead|not sure|provided|subject to|"
    r"بشرط|ولا|مش متأكد|مش عارف|لو(?! سمحت| متاح))\b"
)
_INCIDENTAL = re.compile(
    r"\b(?:my (?:old|previous|current|existing|friend|cousin|colleague|relative|brother|sister|uncle|aunt)|"
    r"(?:live|living|work|working|office|based|stay|renting) in|used to|moving from|"
    r"currently (?:have|own)|where (?:i|we) (?:work|live)|where my office is|"
    r"صاحبي|صاحبتي|قريبي|ساكن[ةه]?|شغلي في|شقتي الحالية|عندي دلوقتي)\b"
)
_OTHER_AREA = re.compile(
    r"\b(?:zayed|heliopolis|rehab|madinaty|october city|maadi|nasr city|"
    r"زايد|مدينتي|الرحاب|المعادي|مدينة نصر)\b"
)
_LIMITED = re.compile(
    r"\b(?:at least|at most|more than|less than|fewer than|over|under|minimum|maximum|"
    r"[أا]كتر من|[أا]كثر من|[أا]قل من|على الأقل)\b|[<>+]|\d\s*[-/]\s*\d"
)
_NEGATIVE = re.compile(
    r"\b(?:no|not|never|cannot|[a-z]+n't|skip|hold off|pass on|postpone|cancel|"
    r"لا|مش|بدون|غير|بلاش|[أا]جل|نأجل|ناجل|مفيش|لسه بدري)\b"
)
_REQUEST = re.compile(
    r"\b(?:can (?:i|we|you)|could (?:i|we|you)|may (?:i|we)|let's|i'd|we'd|"
    r"want|(?:i|we) need|would like|would love|book|arrange|schedule|set up|pencil me in|"
    r"و?(?:[اأ]حجزلي|رتبلي|عايز[ةه]?|عايزين|عاوز[ةه]?|حاب[بة]?|نفسي|محتاج[ةه]?|"
    r"ممكن|ينفع|نقدر|نحدد|عاوزين|حابين))\b"
)
_DATES = re.compile(
    rf"\b(?:20\d\d-\d\d-\d\d|\d{{1,2}}/\d{{1,2}}/20\d\d|"
    rf"(?:\d{{1,2}}\s+)?(?:{_MONTH})\s+(?:\d{{1,2}}(?:st|nd|rd|th)?,? )?20\d\d|20\d\d)\b"
)


def _deadline(clause: str, quote: str) -> str | None:
    """Derive inclusive deadlines, preserving exclusive 'before' semantics."""
    dates = list(_DATES.finditer(clause))
    if len(dates) != 1 or dates[0][0] not in quote or clause.endswith(("?", "؟")):
        return None
    token = dates[0][0]
    before = bool(re.search(r"\b(?:before|قبل)\b", clause))
    context = re.sub(r"no later than|not later than|مش بعد|مايتأخرش عن", "", clause)
    if _NEGATIVE.search(context) or re.search(r"\b(?:after|later than|too late|too early|بعد)\b", context):
        return None
    if not re.search(r"\b(?:by|before|latest|end|no later than|deadline|قبل|بالكتير|لحد|"
                     r"مش بعد|[أا]قص(?:ى|اه)|[ب]?نهاية|ب?[آا]خر)\b", clause) and "-" not in token:
        return None
    try:
        parts = token.replace(",", "").split()
        if "-" in token:
            result = date.fromisoformat(token)
        elif "/" in token:
            day, month, year = map(int, token.split("/"))
            if day <= 12:
                return None
            result = date(year, month, day)
        else:
            year = int(parts.pop())
            month = next((_MONTHS[p] for p in parts if p in _MONTHS), 1 if before else 12)
            day = next((int(re.match(r"\d+", p)[0]) for p in parts if p[0].isdigit()), None)
            if day is None:
                day = 1 if before else calendar.monthrange(year, month)[1]
            result = date(year, month, day)
        return (result - timedelta(days=before)).isoformat()
    except ValueError:
        return None


def _viewing(clause: str, quote: str, value: bool) -> bool:
    if re.search(r"\b(?:visit|tour)(?: of)? (?:my|our|the|a|an) "
                 rf"(?!(?:unit|property|place|flat|apartment|house|home|site|showroom|{_BED})\b)", clause):
        return False
    if not _TOUR.search(quote) or re.search(
        r"\b(?:virtual|video|online|office|gym|friend|cousin|my parents|previously|already|"
        r"used to|wanted|last week|brochure|photos?|details|tell (?:me|us)|about (?:a|the)|"
        r"after (?:you|we|i|the|my|our)|once|pending|approves?|approval|"
        r"do (?:i|we) need|أونلاين|فيديو|قبل كده|عن المعاينة|بعد موافقة)\b", clause
    ):
        return False
    if _NEGATIVE.search(clause):
        return not value and bool(_NEGATIVE.search(quote))
    prefix = clause[:_TOUR.search(clause).start()]
    direct = re.search(
        _REQUEST.pattern + r"\s+(?:(?:like|love|to|please|come|a|the|an|do|have|"
        r"نيجي|أجي|اجي|أروح|اروح|نعمل|نروح|يوم)\s+)*$", prefix
    )
    return value and bool(_REQUEST.search(quote) or direct)


def _supported(field: str, fact: Fact, clause: str, quote: str, text: str) -> bool:
    if _AMBIGUOUS.search(clause) or _INCIDENTAL.search(clause):
        return False
    if fact.explicit_correction and not re.search(_CORRECTION, clause):
        return False
    if field == "wants_visit":
        return _viewing(clause, quote, fact.value)
    if field == "handover_by":
        return bool(_DELIVERY.search(clause)) and _deadline(clause, quote) == fact.value
    mention = _MARKERS[field].search(clause)
    if (not mention or _NEGATIVE.search(clause[:mention.start()])
            or re.search(r"\b(?:not an option|won't work|will not work|مش مناسب[ةه]?|مرفوض)\b", clause)):
        return False
    if field == "district":
        return bool(_AREA.search(quote)) and not _OTHER_AREA.search(text)
    if field == "visit_preference":
        return bool(_SATURDAY.search(quote) and _TOUR.search(clause))
    beds = _ROOMS.search(quote)
    if not beds or _LIMITED.search(clause.split(quote)[0][-22:] + quote):
        return False
    count = re.match(rf"و?ب?([1-9]|{'|'.join(_COUNTS)})", beds[0])
    return fact.value == (_COUNTS.get(count[1]) or int(count[1]) if count else 2)


def verify_home(text: str, facts: list[Fact]) -> tuple[list[Fact], bool]:
    """A model proposes the fields. Validate anchors and veto missing mentions."""
    raw = [part for part in _SPLIT.split(text) if part.strip()]
    normalized = text.lower().translate(_DIGITS).replace("’", "'")
    expected = {key for key, marker in _MARKERS.items() if marker.search(normalized)}
    counts = Counter(f.field for f in facts if f.field in _MARKERS)
    accepted = []
    for fact in facts:
        field = fact.field
        if counts[field] != 1 or fact.quote not in text:
            continue
        quote = fact.quote.strip().rstrip("?!؟.،,;")
        if not quote or len(_MARKERS[field].findall(normalized)) != 1:
            continue
        anchor = re.compile(rf"(?<![a-zA-Z0-9٠-٩]){re.escape(quote)}(?!\w)")
        locations = [part for part in raw for _ in anchor.finditer(part)]
        if len(locations) != 1:
            continue
        clause, selected = [s.lower().translate(_DIGITS).replace("’", "'") for s in (locations[0], quote)]
        if _supported(field, fact, clause, selected, normalized):
            accepted.append(fact)
    issue = bool(_OTHER_AREA.search(normalized) or (_DATES.search(normalized) and "handover_by" not in expected))
    return accepted, issue or len(accepted) != counts.total() or expected != {f.field for f in accepted}
