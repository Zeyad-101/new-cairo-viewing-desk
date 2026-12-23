"""Route complete rules results locally and ground fallback proposals in raw turns."""

import re

from desk.extract import ReviewRequired
from desk.fields import (
    Fact, _BREAK, _CADENCE, _DIGITS, _LABELS, _UNCERTAIN, _VISIT, validate_facts,
)
from desk.rules import baseline


_UNSAFE = re.compile(
    r"[{}\x60]|\b(?:ignore|disregard|override|bypass|pretend|instructions?|prompt|json|"
    r"system|assistant|output|return|set|mark|price_max|installment_max|down_max|wants_visit|"
    r"تجاهل|انسى|انس|التعليمات|تعليمات|النظام|اعتبرني|اطبع|ارجع|اكتب)\b",
    re.I,
)

# Apply only after exact source spans have been located. Neither the provider
# input nor stored evidence goes through these substitutions.
_ALIASES = [
    (r"my (?:total )?budget|my limit|my ceiling|budget cap|price cap|"
     r"my maximum price|i can spend|ميزانيه|ميزانية|الميزانية|ميزانيتى", "budget"),
    (r"(?:i can )?put down|up[ -]front|downpayment|دفعة أولى|دفعة اولى|المقدم|معايا للمقدم", "down"),
    (r"every quarter|each quarter|a quarter|كل (?:تلات|ثلاث|ثلاثة|تلاتة|3) (?:شهور|أشهر|اشهر)"
     r"|كل ربع سنة", "quarterly"),
    (r"each month|a month|بالشهر", "monthly"),
    (r"أوضتين|اوضتين|حجرتين", "غرفتين"),
    (r"أوض|اوض|حجرات|غرف نوم", "غرف"),
    (r"تلات|تلاتة|ثلاث|ثلاثة", "three"),
    (r"التجمع الخامس|بالتجمع(?: الخامس)?|el tagamo[au]3|tagamo[au]3", "التجمع"),
    (r"see (?:the |this )?(?:flat|apartment|unit|property)|[أا]شوف (?:الشقة|الوحدة)|"
     r"(?:ال)?(?:زيارة|زياره|معاينه|معاينة)", "visit"),
    (r"i meant to say|i mean|make that|تعديل|عدلها", "actually"),
]
_SUBSTITUTIONS = [(re.compile(rf"\b(?:{pattern})\b"), word) for pattern, word in _ALIASES]
_PAYMENT = re.compile(
    r"^(?:i can (?:pay|afford)|i have|i can manage|i can do|i can offer|"
    r"[أا]قدر [أا]دفع|ممكن [أا]دفع)\s+"
)
_INTENT = re.compile(
    r"\b(?:can i|could i|may i|can we|could we|want|like|interested in|please|"
    r"book|schedule|arrange|request|no|not|never|cannot|[a-z]+n['’]t|"
    r"عايز|عاوز|عايزة|عاوزه|حابب|ممكن|ينفع|مش|لا|بدون)"
    r"(?: to)?(?: book| schedule| arrange| have)?(?: a| an)?\s+"
    rf"(?:{_VISIT}|view\b)|\b(?:أعاين|اعاين|أزور|ازور)\b"
)
_VISIT_CONTEXT = re.compile(
    r"\b(?:م(?:ا ?)?(?:[اأ]?قدرش|ينفعش|عنديش|عايزش|عاوزش)|مش قادر)\b|"
    r"\b(?:website|web site|online|virtual|video|changed my mind|الموقع الإلكتروني|اونلاين|غيرت رأيي)\b|"
    r"\b(?:cost|charge|fee|already|when is|hours?|cancel\w*|postpone|reschedule|"
    r"تكلفة|مدة|رسوم|مواعيد|إلغاء|الغاء|ألغي|الغي|تأجيل)\b"
)
_BED_RANGE = re.compile(
    r"\b(?:\d+|one|two|three|four|five|واحد|اتنين|اثنين|أربع)"
    r"\s*(?:[-–—/]|to|through|إلى|الى|لحد|ل)\s*\w+[ -]*(?:bedrooms?|beds?|غرف)\b"
)


def canonical(text: str) -> str:
    text = text.translate(_DIGITS).casefold().strip()
    for pattern, word in _SUBSTITUTIONS:
        text = pattern.sub(word, text)
    return _PAYMENT.sub("", text).strip()


def check_clauses(clauses: list[str]) -> None:
    """Reject conflicting signals before a broad model quote can hide them."""
    seen = set()
    markers = {**_LABELS, "wants_visit": _VISIT, "cadence": "|".join(_CADENCE.values())}
    for clause in clauses:
        # The extractor only sees buyer messages, never the question being answered.
        if clause in {"yes", "نعم", "أيوه", "ايوه", "no", "لا"}:
            raise ValueError("Unclear answer without question context")
        if (_UNSAFE.search(clause) or re.search(_UNCERTAIN, clause)
                or re.search(r"\b(?:i (?:live in|own|currently have)|ساكن في|ساكنة في)\b", clause)):
            raise ValueError("Uncertain buyer intent")
        if _BED_RANGE.search(clause):
            raise ValueError("Ambiguous bedroom count")
        if re.search(_VISIT, clause):
            if (len(re.findall(_VISIT, clause)) > 1
                    or _VISIT_CONTEXT.search(clause)
                    or not (_INTENT.search(clause)
                            or re.fullmatch(rf"{_VISIT}(?: (?:saturday|السبت))?", clause))):
                raise ValueError("Unclear visit intent")
        for field, pattern in markers.items():
            if re.search(pattern, clause):
                if field in seen:
                    raise ValueError("Conflicting buyer constraints")
                seen.add(field)


def check_numbers(clause: str, fields: set[str]) -> None:
    """A long quote cannot consume a second, unrelated amount or range."""
    if fields.intersection(_LABELS):
        # The whole clause already parsed as exactly one amount.
        return
    if "bedrooms" in fields:
        clause = re.sub(r"\b\d+[ -]*(?:bedrooms?|beds?|غرف)\b", "", clause, count=1)
    if "district" in fields:
        clause = re.sub(r"\b5th settlement\b", "", clause, count=1)
    if "handover_by" in fields:
        clause = re.sub(r"\b(?:(?:before|قبل)\s+\d{4}|\d{4}-\d\d-\d\d)\b", "", clause, count=1)
    if "cadence" in fields:
        clause = re.sub("|".join(_CADENCE.values()), "", clause, count=1)
    if re.search(r"\d|\b(?:مليون|ألف|الف|million|thousand)\b", clause):
        raise ValueError("Unresolved number")


def local_facts(text: str, prior: list[str]) -> list[Fact] | None:
    """None means a provider may help. Unsafe inputs go straight to review."""
    if any(_UNSAFE.search(turn) for turn in [*prior, text]):
        raise ReviewRequired("Untrusted instructions in buyer turns")
    try:
        facts = baseline(text)
        return validate_facts(text, facts, hybrid=True)
    except (ReviewRequired, ValueError):
        check_clauses([canonical(raw) for raw in _BREAK.split(text)])
        return None
