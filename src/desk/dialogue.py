"""Interpret one reply to a delivered question, without guessing missing constraints."""

import re
from dataclasses import dataclass

from desk.answers import answer, phone_like
from desk.extract import ReviewRequired
from desk.fields import Fact, _BREAK, _CADENCE, _DIGITS, _MONEY
from desk.hybrid import _UNSAFE, local_facts
from desk.partial import validate_partial
from desk.route import decide


_CLARIFY = {
    "price_max": (
        "What single total price in EGP should I use as your upper limit?",
        "أعلى سعر إجمالي مناسب ليك كام بالجنيه؟ محتاج رقم واحد.",
        "ممكن رقم واحد للـ total budget بالجنيه؟",
    ),
    "down_max": (
        "What is the most you can pay upfront in EGP? Please give one amount.",
        "ممكن تحدد رقم واحد لأقصى مقدم بالجنيه؟",
        "ممكن رقم واحد لأقصى down payment بالجنيه؟",
    ),
    "bedrooms": (
        "Which single bedroom count should I use for the search?",
        "أدور لك على شقة بكام غرفة نوم بالضبط؟",
        "أدور لك على كام bedroom بالضبط؟",
    ),
    "installment_max": (
        "Please send your maximum payment and frequency together, for example 250,000 EGP quarterly.",
        "ممكن تكتب أقصى قسط وكل قد إيه في نفس الرسالة؟ مثلاً ٢٥٠ ألف جنيه كل ٣ شهور.",
        "ممكن تكتب المبلغ والـ frequency مع بعض؟ مثلاً 250k quarterly.",
    ),
    "handover_by": (
        "What is the latest handover date? Please use YYYY-MM-DD.",
        "ممكن تحدد آخر يوم مناسب للاستلام بالسنة والشهر واليوم؟",
        "ممكن تحدد آخر تاريخ للـ handover بصيغة YYYY-MM-DD؟",
    ),
    "wants_visit": (
        "Would you like an in-person viewing? Please reply yes or no.",
        "تحب تعاين الشقة بنفسك؟ ممكن ترد بأيوه أو لا.",
        "تحب تعمل viewing بنفسك؟ ممكن ترد yes أو no.",
    ),
}


def clarification(field, language):
    return _CLARIFY[field][{"en": 0, "ar": 1, "mixed": 2}[language]]


@dataclass(frozen=True)
class Reply:
    field: str
    facts: list[Fact]
    retry: bool = False
    opening: bool = False


def _ambiguous(text: str, field: str) -> bool:
    value = " ".join(text.casefold().translate(_DIGITS).split()).rstrip(".")
    if field in {"price_max", "down_max"}:
        parts = re.split(r"\s+(?:to|or|إلى|الى|لحد|أو|او)\s+|\s*[-–]\s*", value)
        return len(parts) == 2 and all(_MONEY.fullmatch(part) for part in parts)
    if field == "installment_max":
        return bool(_MONEY.fullmatch(value) or any(re.fullmatch(p, value) for p in _CADENCE.values()))
    if field == "bedrooms":
        return bool(re.fullmatch(r"[1-9]\s*(?:or|to|أو|او|[-/])\s*[1-9](?: bedrooms?| beds?| غرف)?", value))
    if field == "handover_by":
        return bool(re.fullmatch(r"20\d\d", value))
    if field == "wants_visit":
        return value in {"maybe", "not sure", "perhaps", "ممكن", "مش متأكد", "يمكن"}
    return False


def _opening(text: str) -> Reply | None:
    if _UNSAFE.search(text) or phone_like(text):
        return None
    if text.casefold().strip().rstrip("!.،") in {
        "hi", "hello", "good morning", "السلام عليكم", "صباح الخير", "مساء الخير", "أهلا"
    }:
        return Reply("district", [], opening=True)
    # A single isolated range can be clarified only when every other detail
    # passes the normal checks and the next missing field is bedrooms.
    parts = [p.strip() for p in _BREAK.split(text) if p.strip()]
    ranges = [p for p in parts if _ambiguous(p, "bedrooms")]
    if len(ranges) != 1 or len(parts) < 2:
        return None
    remaining = ". ".join(p for p in parts if p != ranges[0])
    try:
        facts = local_facts(remaining, [])
    except ValueError:
        return None
    if not facts or validate_partial(remaining, facts)[1]:
        return None
    profile = {f.field: f.value for f in facts}
    if decide(profile, [])["missing_field"] == "bedrooms" and all(f.quote in text for f in facts):
        return Reply("bedrooms", facts, retry=True, opening=True)
    return None


def interpret(text: str, history: list[dict], field: str | None, retried: bool) -> Reply | None:
    if phone_like(text) or any(phone_like(t["text"]) for t in history):
        raise ReviewRequired("Contact-like number needs manual review")
    if not history:
        return _opening(text)
    if not field or any(_UNSAFE.search(t["text"]) for t in history):
        return None
    facts = answer(text, field)
    if facts:
        return Reply(field, facts)
    if len(text) <= 96 and _ambiguous(text, field):
        return Reply(field, [], retry=not retried)
    return None


def apply_reply(profile: dict, text: str, reply: Reply) -> tuple[dict, list[Fact]]:
    """Check the current profile and evidence again inside the worker transaction."""
    if profile.get("stopped") or profile.get("review"):
        return profile, []
    if reply.opening:
        if _opening(text) == reply:
            return profile | {f.field: f.value for f in reply.facts}, reply.facts
        return profile | {"review": True}, []
    if decide(profile, [])["missing_field"] == reply.field:
        if reply.retry and _ambiguous(text, reply.field):
            return profile, []
        if reply.facts and answer(text, reply.field) == reply.facts:
            if all(profile.get(f.field) is None for f in reply.facts):
                return profile | {f.field: f.value for f in reply.facts}, reply.facts
    return profile | {"review": True}, []
