"""Extract explicit buyer limits from complete, independently quoted clauses."""

import re

from desk.answers import _FREQUENCIES, phone_like
from desk.fields import Fact, _CORRECTION, _DIGITS, _MONEY, _NEGATIVE, _UNCERTAIN, normalize_money
from desk.hybrid import _UNSAFE


_FIX = rf"(?:{_CORRECTION}|\b(?:make that|correct|i mean|تعديل)\b)"
_SPLIT = re.compile(
    r"[؛;!\n]|(?<!correction)(?<!تصحيح)(?<!تعديل)(?<!actually)(?<!i can put down)"
    r"(?:،|[.,](?!\d|\s+no higher\b))|"
    r"(?<=[?؟])|\s+(?:and|with|مع)\s+|"
    r"\s+including\s+(?=(?:[^,;،\n]|,(?=\d))*(?:deposit|down|upfront)\b)|"
    # Keep the thousands component of a compound Arabic amount attached.
    r"(?<!مليون)\s+و(?=\d+\s+[أا]لف\s+مقدم)|"
    r"(?:^|\s+)و(?=مليون|ميزاني|المقدم|الميزاني|آخري|السعر|معايا|هحط|مقدم|القسط|قسط|"
    r"(?:ال)?تسليم|(?:ال)?استلام|عايز(?![ةه]? [أا]سكن هناك)|[أا]ستلم|ممكن|"
    r"\d+(?!\d)(?!\s+[أا]لف\b(?!\s+(?:كل|ربع|شهري|في الربع))))",
    re.I,
)
_PRICE = re.compile(
    r"\b(?:budget|(?:purchase )?price|total|overall|all in|"
    r"for (?:the|a) (?:flat|apartment)|للشقة|(?:ال)?ميزاني(?:ة|ه|ت[ىي])(?: الشقة)?|"
    r"(?:ال)?سعر|(?:ال)?إجمالي|[آا]خري(?: في السعر)?)\b"
)
_DOWN = re.compile(
    r"\b(?:(?:for the |to put |put |(?:i )?can put )?down(?: ?payment)?|up[ -]?front|"
    r"(?:a )?deposit|on signing|first payment|(?:ال|لل|ك)?مقدم|هقدم|(?:ال)?دفعة [أا]ولى)\b"
)
_INSTALLMENT = re.compile(r"\b(?:instal{1,2}ments?|payments?|cheques?|(?:ال)?قسط)\b")
_CADENCE = {
    name: re.compile(rf"\b(?:{pattern}" + ("|في الربع سنة|ربع سنوية" if name == "quarterly" else "") + r")\b")
    for name, pattern in _FREQUENCIES.items()
}
_LIMIT = re.compile(
    r"\b(?:(?:absolute )?(?:cap|ceiling|limit|maximum|max)|up to|at most|tops|"
    r"بالكتير|[بك]?حد [أا]قصى)\b"
)
_CONTEXT = re.compile(
    r"\b(?:i can (?:pay|spare|afford|manage)|i have|then|my|is|of|"
    r"معايا|هحط|[أا]قدر (?:على|[أا]دفع)|لحد|لغاية|"
    r"سقف|عندي|آخره|بتاعي|ينفع معايا)\b"
)
_UNCLEAR = re.compile(
    rf"{_UNCERTAIN}|\b(?:between|بين|if|unless|لو|تقريبا|around|about|instead)\b", re.I
)
_UNRESOLVED = re.compile(
    r"\d\s*(?:m|k)\b|\b(?:million|thousand|مليون|ألف|الف|egp|جنيه)\b|\d{5,}"
)
_VIEWING = re.compile(r"\b(?:visit|tour|viewing|(?:لل|ال)?معاينة|أعاين)\b")


_NUMBERS = {word: i for i, word in enumerate(
    "one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen twenty".split(), 1
)}
_NUMBERS.update({"a": 1, "عشرة": 10})
_THOUSANDS = {
    "عشرين": 20, "تلاتين": 30, "أربعين": 40, "خمسين": 50, "ستين": 60, "سبعين": 70,
    "تمانين": 80, "تسعين": 90, "مية": 100, "متين": 200, "ميتين": 200, "تلتمية": 300,
    "ربعمية": 400, "خمسمية": 500, "ستمية": 600, "سبعمية": 700, "تمنمية": 800, "تسعمية": 900,
}


def bare_amount(text: str) -> int | None:
    """Normalize a standalone amount without assigning a financial role."""
    if phone_like(text):
        return None
    value = " ".join(text.translate(_DIGITS).casefold().split()).removesuffix(".")
    return _amount(value)


def _amount(value: str) -> int | None:
    value = value.removeprefix("بالجنيه ")
    value = re.sub(r"^مليونين\b", "2 مليون", value)
    first, _, rest = value.partition(" ")
    if first in _NUMBERS and rest in {"million", "مليون", "مليون ونص", "مليون وربع"}:
        value = f"{_NUMBERS[first]} {rest}"
    value = re.sub(r"\bو?([ء-ي]+) (?=[أا]لف\b)",
                   lambda m: m[0].replace(m[1], str(_THOUSANDS.get(m[1], m[1]))), value)
    value = re.sub(r"^(\d+) ونص مليون$", r"\1.5m", value)
    if match := re.fullmatch(r"(?:(\d{1,3}) )?مليون و(نص|ربع|\d{1,3} [أا]لف)", value):
        fraction = match[2].split()[0]
        thousands = {"نص": "500", "ربع": "250"}.get(fraction, fraction)
        return int(match[1] or 1) * 1_000_000 + int(thousands) * 1000
    if _MONEY.fullmatch(value):
        try:
            return normalize_money(value)
        except ValueError:
            return None
    return None


def _parse(quote: str) -> list[Fact]:
    value = " ".join(quote.translate(_DIGITS).casefold().split())
    correction = bool(re.match(_FIX, value))
    value = re.sub(rf"^{_FIX}[،,]?\s+", "", value)
    value = re.sub(r"(?:, no higher| only| ومش هزود جنيه)$", "", value)
    value = re.sub(r"^i (?:only )?know (?:what|the amount) i can put down,\s+", "down ", value)
    value = re.sub(r"^a (?=\d)", "", value)
    frequencies = [key for key, pattern in _CADENCE.items() for _ in pattern.finditer(value)]
    if len(frequencies) > 1:
        return []
    if frequencies:
        value = _CADENCE[frequencies[0]].sub(" ", value)
    labels = []
    for name, pattern in (
        ("price_max", _PRICE), ("down_max", _DOWN), ("installment_max", _INSTALLMENT)
    ):
        if pattern.search(value):
            labels.append(name)
            value = pattern.sub(" ", value)
    if len(labels) > 1:
        return []
    if frequencies:
        if labels and labels != ["installment_max"]:
            return []
        field = "installment_max"
    elif labels:
        field = labels[0]
        if field == "installment_max":
            return []
    elif _LIMIT.search(value) and re.search(r"\d\s*(?:m|k)\b|\b(?:million|مليون|egp|جنيه)\b", value):
        field = "price_max"
    else:
        return []
    for pattern in (_LIMIT, _CONTEXT):
        value = pattern.sub(" ", value)
    amount = _amount(" ".join(value.split()))
    if amount is None:
        return []
    facts = [Fact(field=field, value=amount, quote=quote, explicit_correction=correction)]
    if frequencies:
        facts.append(Fact(field="cadence", value=frequencies[0], quote=quote,
                          explicit_correction=correction))
    return facts


def financial_facts(text: str) -> list[Fact]:
    """Never choose one of competing limits or join a payment across clauses."""
    if _UNSAFE.search(text) or phone_like(text) or _UNCLEAR.search(text):
        return []
    result = {}
    for raw in _SPLIT.split(text):
        quote = raw.strip()
        if not quote:
            continue
        facts = _parse(quote)
        if not facts:
            value = quote.translate(_DIGITS).casefold()
            markers = (_PRICE, _DOWN, _INSTALLMENT, _LIMIT, _UNRESOLVED, *_CADENCE.values())
            if _amount(value) is not None or any(p.search(value) for p in markers):
                return []
            if re.search(_NEGATIVE, value) and not _VIEWING.search(value):
                return []
            continue
        for fact in facts:
            if fact.field in result:
                return []
            result[fact.field] = fact
    return list(result.values())
