"""Deterministic non-financial proposals for the dialogue hybrid."""

import re
from collections import Counter
from datetime import date, timedelta

from desk.answers import _COUNTS
from desk.fields import Fact, _CORRECTION, _DIGITS, _UNCERTAIN
from desk.hybrid import _UNSAFE
from desk.partial import _DATE, _date


# Keep commas inside dates and amounts. Consume an Arabic conjunction only
# when the following word begins a separate constraint.
_SPLIT = re.compile(
    r"[،؛;!?\n؟]|\.(?!\d)|,(?!\d|\s+\d{4}\b)|\s+and\s+|"
    r"\s+with\s+(?=handover|delivery|keys)|\s+بس (?=بسأل)|"
    r"(?:(?<=التجمع)|(?<=الخامس)|(?<=settlement))\s+(?=بحد [أا]قصى)|"
    r"\s+(?=مش [أا]رضي\b)|"
    r"\s+و(?=عايز(?![ةه]? [أا]سكن هناك)|حاب|مش |محتاج|ممكن|[اأ]ستلم|(?:ال)?(?:استلام|تسليم|مقدم|قسط|ميزاني)|"
    r"غرف|[أا]وض|معايا|\d|مليون|بدور|السعر|آخري|مطبخ|ريسبشن|يفضل|مهم|بلكونة|ياريت)", re.I,
)
_DISTRICT = r"(?:ب?التجمع(?: الخامس)?|(?:fifth|5th) settlement|(?:el )?tagamo[au]3)"
_ROOM = r"(?:bedrooms?|beds?|غرف|[أا]وض|حجرات)"
_DUAL = r"(?:غرفتين|[أا]وضتين|حجرتين)"
_COUNT = "|".join(_COUNTS)
_BED = rf"(?:(?:[1-9]|{_COUNT})[ -]?{_ROOM}|[1-9]br|{_DUAL})(?: نوم)?"
LOCATION_DETAIL = (
    r"(?:(?:close to|near|next to) (?:the |my )?(?:main road|office|club|university|mall|schools?)|"
    r"on a quiet street|(?:قريب[ةه]? من|ناحية|جنب) (?:الجامعة|النادي|المكتب|أهلي|مدرسة الولاد|المدارس)|"
    r"عشان قرب المدارس)"
)
_UNIT = r"(?:flat|apartment|unit|property)"
_AREA = rf"(?:in|في) {_DISTRICT}"
_PROPERTY = (
    rf"(?:(?:ل?شقة )?{_BED}(?: {_UNIT})?(?: {LOCATION_DETAIL})?(?: (?:in |في )?{_DISTRICT})?|"
    rf"(?:{_UNIT}|ل?شقة) {_AREA}|{_AREA})"
)
_HOME = re.compile(
    r"(?:مساء الخير )?"
    r"(?:(?:i |we )?(?:need|want|require|looking for|looking|buying|i'm after)|"
    r"moving to|i saw a listing in|i was asking عن|بسأل على|ممكن تفاصيل|"
    r"(?:أنا )?(?:عايز[ةه]?|محتاج(?:[ةه]|ين)?|بدور على|بدور|لازم الشقة تكون)|"
    r"please share photos of)?\s*"
    r"(?:(?:a|an|exactly|in|for|في|شقة في|على) )?"
    rf"(?:{_DISTRICT}(?: (?:for |i'd need |على شقة )?{_BED})?|"
    rf"{_PROPERTY})"
    r"(?: (?:please|only|بس|فقط|لو سمحت|for us|would work|apartment|for my family|"
    rf"myself|would be ideal|for work|is close to work|عشان (?:الأولاد|الولاد|الشغل)|{LOCATION_DETAIL}))?"
)
_INQUIRY = re.compile(
    rf"what does a {_BED} {_UNIT} cost(?: {LOCATION_DETAIL})? {_AREA}|"
    rf"(?:ممكن )?[أا]عرف (?:مساحات|تفاصيل) شقق {_DISTRICT}|"
    rf"[إا]يه المتاح(?: {LOCATION_DETAIL})? {_AREA}|"
    rf"شغلي في {_DISTRICT} وعايز[ةه]? [أا]سكن هناك"
)
_TOUR = r"(?:visit|tour|viewing|walkthrough|معاين[ةه]|زيار[ةه]|[أا]عاين)"
_YES = re.compile(
    r"(?:(?:can i|could i|can we|could we|may i|i want|we want|(?:i|we)(?:['’]d| would) like|"
    r"yes to|let['’]s|please(?= (?:book|arrange|schedule) )) (?:to )?(?:(?:come for |book |arrange |schedule )?(?:a )?"
    rf"(?:tour|visit|viewing|walkthrough)(?: (?:the |this |a )?{_UNIT})?|"
    r"(?:see|view) (?:it|(?:the |this )?(?:place|flat|apartment|unit|property))|come take a look)|"
    r"(?:(?:آه|أيوه|ايوه) )?(?:عايز[ةه]?|عاوز[ةه]?|محتاج[ةه]?|حاب[بة]?|ممكن|ينفع|نفسي|يناسبني) "
    r"(?:[اأآ]جي |[أا]نزل |[أا]روح |[اأ]حجز |(?:نحدد )?م(?:ي)?عاد لل|موعد لل|نحدد )?"
    r"(?:[أا]تفرج(?: على (?:ال)?شقة)?|[أا]شوف(?:ها| الشقة| الوحدة)|"
    rf"{_TOUR}))"
    r"(?: (?:please|this week|next week|over the weekend|today|tomorrow|الخميس|بنفسي|على الطبيعة))?"
    rf"(?: (?:for )?(?:a )?{_PROPERTY})?"
    r"(?: (?P<day>(?:on )?saturday|(?:يوم )?السبت))?"
)
_NO = re.compile(
    r"(?:(?:i['’]m|i am) (?:abroad|travell?ing|away) so )?"
    r"(?:no |(?:i )?(?:can['’]t|cannot) (?:do a )?|(?:i['’]m )?not (?:ready to |interested in a )|"
    r"(?:i )?don['’]t want (?:to |a )|بلاش |(?:(?:لسه|لأ|لا) )?مش (?:جاهز[ةه]? لل|عايز[ةه]? |حاب[بة] |(?=هنعاين)))"
    rf"(?:{_TOUR}s?|هنعاين)(?: (?:yet|for now|right now|now|دلوقتي|حاليًا|حاليا|غير لما نرجع(?: مصر)?))?"
)
_DELIVERY = r"(?:handover|delivery|keys|(?:ال)?(?:استلام|تسليم)|[أا]ستلم)"
_DEADLINE = re.compile(
    r"(?:(?:i |we |my )?(?:need |want |latest |must have )?(?:the )?|"
    r"(?:بس )?(?:عايز[ةه]? |لازم |محتاج[ةه]? |آخر ميعاد لل))"
    rf"{_DELIVERY}(?: deadline is| آخره| يكون في موعد أقصاه)? "
    r"(?:(?P<before>before|قبل(?: سنة)?) |(?P<by>by|no later than|بحد أقصى|بالكتير) )?"
    r"(?P<when>.+?)(?: please| ضروري)?"
)


def _deadline(clause: str) -> str | None:
    if suffix := re.fullmatch(r"by (.+) for (?:the )?(?:delivery|handover|keys)", clause):
        clause = "handover by " + suffix[1]
    match = _DEADLINE.fullmatch(clause)
    if not match:
        return None
    when = match["when"].replace(",", "")
    when = re.sub(r"^(?:the )?end (?:of )?", "end of ", when)
    when = re.sub(r"^بنهاية ", "نهاية ", when)
    if match["before"] and re.fullmatch(r"\d{4}", when):
        when += "-01-01"
    elif match["by"] and re.fullmatch(r"20\d\d", when):
        when += "-12-31"
    elif not match["before"] and (ceiling := re.fullmatch(r"(?:سنة )?(20\d\d) بالكتير", when)):
        when = ceiling[1] + "-12-31"
    elif named := _DATE.fullmatch(when):
        when = _date(named)
    elif numeric := re.fullmatch(r"(\d\d)/(\d\d)/(\d{4})", when):
        if int(numeric[1]) <= 12:
            return None
        when = f"{numeric[3]}-{numeric[2]}-{numeric[1]}"
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", when):
        return None
    try:
        return (date.fromisoformat(when) - timedelta(days=bool(match["before"]))).isoformat()
    except (ValueError, OverflowError):
        return None


_MARKERS = {
    "district": _DISTRICT,
    "bedrooms": rf"{_ROOM}|{_DUAL}|\d+br",
    "handover_by": rf"{_DELIVERY}|ل(?:لاستلام|لتسليم)|before|قبل|\d{{4}}-\d\d-\d\d",
    "wants_visit": rf"{_TOUR}s?|view|see|[أا]شوف(?:ها)?|[أا]تفرج|للمعاينة|هنعاين|take a look",
}
_BED_OPTIONS = re.compile(rf"\b(?:\d|{_COUNT})\s+(?:and\s+|و\s*){_BED}\b", re.I)
_REVISION = re.compile(rf"^(?:معلش )?{_CORRECTION} (?:make it )?")


def explicit_facts(text: str) -> list[Fact]:
    """Accept only complete, unambiguous clauses and return original evidence."""
    if _UNSAFE.search(text):
        return []
    facts = []
    seen = Counter()
    if _BED_OPTIONS.search(text.translate(_DIGITS)):
        seen["bedrooms"] += 1
    for raw in _SPLIT.split(text):
        quote = raw.strip()
        clause = quote.translate(_DIGITS).lower()
        for field, marker in _MARKERS.items():
            if re.search(rf"\b(?:{marker})\b", clause):
                seen[field] += 1
        if re.search(_UNCERTAIN, clause):
            continue
        correction = _REVISION.match(clause)
        if correction:
            quote, clause = quote[correction.end():], clause[correction.end():]
        location = re.search(rf" (?:in|في) ({_DISTRICT})$", clause)
        end = location.start() if location else len(clause)
        if deadline := _deadline(clause[:end]):
            facts.append(Fact(field="handover_by", value=deadline, quote=quote[:end],
                              explicit_correction=bool(correction)))
            if location:
                facts.append(Fact(field="district", value="fifth_settlement",
                                  quote=quote[location.start(1):]))
        elif _NO.fullmatch(clause):
            facts.append(Fact(field="wants_visit", value=False, quote=quote,
                              explicit_correction=bool(correction)))
        elif (visit := _YES.fullmatch(clause)) or _HOME.fullmatch(clause) or _INQUIRY.fullmatch(clause):
            if visit:
                facts.append(Fact(field="wants_visit", value=True, quote=quote,
                                  explicit_correction=bool(correction)))
                if visit["day"]:
                    facts.append(Fact(field="visit_preference", value="saturday",
                                      quote=quote[visit.start("day"):]))
            if district := re.search(rf"\b{_DISTRICT}\b", clause):
                facts.append(Fact(field="district", value="fifth_settlement",
                                  quote=quote[district.start():district.end()],
                                  explicit_correction=bool(correction)))
            if beds := re.search(rf"\b{_BED}\b", clause):
                count = re.match(rf"[1-9]|{_COUNT}", beds[0])
                value = (_COUNTS.get(count[0]) or int(count[0])) if count else 2
                facts.append(Fact(field="bedrooms", value=value, quote=quote[beds.start():beds.end()],
                                  explicit_correction=bool(correction)))
    proposed = Counter(f.field for f in facts)
    return [f for f in facts if seen[f.field] <= 1 and proposed[f.field] == 1]
