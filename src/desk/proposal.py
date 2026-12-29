"""Check model-selected Arabic roles against the original buyer evidence."""

import re

from desk.answers import _bedrooms
from desk.egyptian import _plain, needs_consultant
from desk.explicit import _BED
from desk.fields import Fact, _DIGITS
from desk.risk_money import _AMOUNT, _CADENCE, _YEAR, _evidence


# Context is scoped to the proposed role. An unexplained word may be a
# condition the model omitted, even when all the numbers are verifiable.
_WANT = set("عايز عايزه عايزين عاوز عاوزه عاوزين محتاج محتاجه محتاجين".split())
_BUYER = _WANT | {"انا", "احنا"}
_LIMITS = set("اخري اخرنا اخر بالكتير لحد حد بحد اقصي الاقصي".split())
_PRICE = set("ميزانيتي ميزانيتنا ميزانيه الميزانيه سقفي سقفنا السعر سعر اجمالي الاجمالي للشقه للوحده حدي الحد".split())
_CAP = set("سقف سقفي سقفنا حدي الحد ميزانيتي ميزانيتنا ميزانيه الميزانيه اخري اخرنا بالكتير لحد بحد اقصي مايزيدش ميتعداش".split())
_DOWN = set("مقدم المقدم للمقدم كمقدم مقدمي مقدمنا".split())
_PAYMENT = set("قسطي قسط القسط اقساط الاقساط للاقساط هقسط اقسط نقسط".split())
_PAY = set("اقدر نقدر هقدر هنقدر ادفع ندفع هدفع هندفع اسدد نسدد مناسب يناسبني يناسبنا تمام ماشي".split())
_HOME = set("شقه شقق الشقه وحده الوحده في ف علي طلب طلبنا شراء بنشتري اشتري هشتري بدور بندور مطلوب بخصوص تكون يا ريت".split())
_ROOMS = re.compile(rf"\b(?:{_BED}|[1-9] (?:اوضه|غرفه))\b")
_TOUR = re.compile(
    r"\b(?:[ان]عاين(?:ها)?|[ان]شوفها|(?:ال|لل)?(?:معاينه|زياره)|"
    r"(?:[ان]شوف|[ان]زور|[ان]تفرج)(?= (?:علي )?(?:الشقه|الوحده|النموذج)\b))\b"
)
_REQUEST = set("ممكن ينفع ياريت رتبلي احجزلي حابب حابه حابين نفسي امتي تحددولي نرتب اقدر نقدر".split())
_VISIT = set("ميعاد موعد بنفسي بنفسنا اجي نيجي اعدي نعدي احجز نحجز فيه علي الطبيعه للشقه ليا مع بعض اسرتي".split())
_DELIVERY = set("استلام الاستلام تسليم التسليم استلم نستلم اسكن نسكن انقل ننقل".split())
_BY = set("لحد اخر نهايه بنهايه قبل اقصاه اقصي".split())


def listing_price(part: str) -> bool:
    """An asking price is insufficient evidence of how much the buyer can pay."""
    text = _plain(part)
    words = set(text.split())
    return bool(words & {"سعر", "السعر"} and not (
        words & _CAP or "اخر سعر" in text
    ))


def _financial(raw: str, facts: dict[str, Fact]) -> bool:
    """Recalculate the single monetary token, then verify its role and cadence."""
    text = raw.translate(_DIGITS)
    if text.endswith(("?", "؟")):
        return False
    amounts = list(_AMOUNT.finditer(text))
    if len(amounts) != 1 or _YEAR.fullmatch(amounts[0][0]):
        return False
    amount = amounts[0]
    frequencies = [(name, hit) for name, pattern in _CADENCE.items() for hit in pattern.finditer(text)]
    if not all(_evidence(f, raw, amount[0], [k for k, _ in frequencies]) for f in facts.values()):
        return False
    if frequencies:
        if len(frequencies) != 1 or facts.keys() != {"installment_max", "cadence"}:
            return False
        _, frequency = frequencies[0]
        text = text[:frequency.start()] + " " * len(frequency[0]) + text[frequency.end():]
    text = _plain(text[:amount.start()] + " " + text[amount.end():])
    text = re.sub(r"\bمش اكتر من\b", "بحد اقصي", text)
    context = _LIMITS | {"انا", "احنا", "في", "ده", "جنيه", "اللي"}
    if frequencies:
        # عليّ قسط describes a debt. Only a first-person ability verb
        # can turn this preposition into an affordability statement.
        text = re.sub(r"\b((?:ا|ه|هن|ن)قدر) علي(?:ه|هم)?\b", r"\1", text)
        text = re.sub(r"^(?:ما?قدرش اعدي|قدرتي في الاقساط)$", "بالكتير", text)
        return set(text.split()) <= context | _PAYMENT | _PAY | {"بالنسبه"}
    context |= {"عندي", "عندنا"}
    if facts.keys() == {"price_max"}:
        text = re.sub(r"\bميزانيه الشراء\b", "ميزانيه", text)
        text = re.sub(r"\bمش عايز[ه]? اعدي\b", "حدي", text)
        tokens = set(text.split())
        return bool(not listing_price(text) and tokens & _PRICE and
                    tokens <= context | _PRICE | {"سقف", "اقدر", "عليه", "كلها"})
    if facts.keys() == {"down_max"}:
        text = re.sub(r"\b(?:(?:ال)?دفعه (?:ال)?اولي|اول دفعه|(?:ه|هن)بدا بمقدم)\b", "مقدم", text)
        tokens = set(text.split())
        return bool(tokens & _DOWN and tokens <= context | _DOWN | {
            "مخصص", "المتاح", "متاح", "شايل", "معايا", "معانا", "هحط", "هنحط", "نحط", "نقدر", "هدفع", "هندفع",
        })
    return False


def _housing(text: str, fields: dict[str, Fact]) -> bool:
    allowed = _BUYER | _HOME
    spans = []
    words = set(text.split())
    for field, fact in fields.items():
        quote = _plain(fact.quote)
        if field == "district":
            allowed |= {"اخترنا", "اخترت"}
            marker = re.search(r"\bالتجمع(?: الخامس)?\b", text)
            if not marker or marker[0] not in quote:
                return False
        elif field == "bedrooms":
            marker = _ROOMS.search(text)
            if not marker or marker[0].removesuffix(" نوم") not in quote:
                return False
            rooms = re.sub(r"(?:اوضه|غرفه)$", "غرف", marker[0].removesuffix(" نوم"))
            if _bedrooms(rooms) != fact.value:
                return False
        elif field == "wants_visit":
            marker = _TOUR.search(text)
            if not fact.value or not marker or marker[0] not in quote:
                return False
            if not words & (_WANT | _REQUEST):
                return False
            allowed |= _REQUEST | _VISIT
        elif field == "handover_by":
            marker = _YEAR.search(text)
            if not marker or marker[0] not in quote or text.endswith(("?", "؟")):
                return False
            if not words & _DELIVERY or not words & _BY:
                return False
            if "قبل" in words and (words & (_BY - {"قبل"}) or "قبل" not in quote):
                return False
            year = int(marker[0]) - int("قبل" in words)
            if fact.value != f"{year}-12-31":
                return False
            allowed |= _DELIVERY | _BY | {"سنه", "لازم", "بحد", "بالكتير", "موعد"}
        else:
            return False
        spans.append(marker.span())
    # Resolve all anchors on the unchanged clause. Provider order is irrelevant.
    for start, end in sorted(spans, reverse=True):
        text = text[:start] + " " + text[end:]
    return set(text.split()) <= allowed


def supports(part: str, facts: list[Fact]) -> bool:
    """Only complete provider proposals can take this path. Never generate a new value."""
    if not facts or not re.search("[ء-ي]", part) or needs_consultant(part):
        return False
    fields = {f.field: f for f in facts}
    if len(fields) != len(facts) or any(f.explicit_correction or part.count(f.quote) != 1 for f in facts):
        return False
    if fields.keys() & {"price_max", "down_max", "installment_max", "cadence"}:
        return _financial(part, fields)
    text = _plain(part)
    if "wants_visit" in fields:
        if "handover_by" in fields:
            return False
        text = text.rstrip("?؟")
    return _housing(text, fields)
