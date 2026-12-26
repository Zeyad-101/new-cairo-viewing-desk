"""Recheck proposed facts against all the clauses in the buyer's message."""

import re

from desk.fields import Fact, _DIGITS
from desk.finance import _SPLIT
from desk.grounding import _FILLER, _MEDIA
from desk.reason_ground import _single_limit, verify as verify_turn
from desk.reasoning import _complete_clause
from desk.risk import blocked
from desk.risk_home import _DATES, _DELIVERY


# Preserve the original financial parser's boundaries inside amounts and dates.
_BOUNDARY = re.compile(
    _SPLIT.pattern + r"|\s+و(?=دفعة التعاقد|مش |حاب|ينفع|نقدر|هنقدر|[أا]قدر|"
    r"\d+\s*[أا]لف\s+(?:كل|شهري|ربع سنوي|في الشهر|monthly|quarterly))", re.I
)
_VISIT = re.compile(
    r"(?:(?:can|could) (?:i|we)|(?:i|we)(?:'d| would) like to) "
    r"(?:have|take) a look at (?:the|this) (?:unit|flat|apartment|property)|"
    r"(?:عايز[ةه]?|حاب[بة]?|ممكن|ينفع) [أا]زور (?:الشقة|الوحدة)"
)
_DECLINE = re.compile(
    r"(?:let's |please )?(?:skip|postpone) (?:the |a )?(?:viewing|visit|tour)"
    r"(?: for now| this time)?|مش عايز[ةه]? [أا]زور (?:الشقة|الوحدة)(?: دلوقتي)?"
)
_DEADLINE = re.compile(
    rf"(?:i need |we need |عايز[ةه]? |لازم )?{_DELIVERY.pattern} "
    rf"(?:by|before|no later than|قبل|لحد|بحد أقصى|بالكتير) {_DATES.pattern}"
)


def _visit(text: str, fact: Fact) -> bool:
    if fact.field != "wants_visit" or fact.explicit_correction:
        return False
    value = text.casefold().replace("’", "'").rstrip("?؟")
    quote = fact.quote.casefold().replace("’", "'").rstrip("?؟")
    if fact.value:
        return bool(_VISIT.fullmatch(value) and quote == value)
    return bool(_DECLINE.fullmatch(value) and _DECLINE.fullmatch(quote))


def _clauses(text):
    start = 0
    joined = False
    for separator in _BOUNDARY.finditer(text):
        yield text[start:separator.start()].strip(), joined
        joined = separator[0].endswith("و")
        start = separator.end()
    yield text[start:].strip(), joined


def _composed(text: str, facts: list[Fact]) -> bool:
    """Every proposal must belong to one fully understood clause, exactly once."""
    if len({f.field for f in facts}) != len(facts) or any(f.quote not in text for f in facts):
        return False
    used = set()
    for part, joined in _clauses(text):
        if not part or _FILLER.fullmatch(part.casefold()):
            continue
        selected = []
        for fact in facts:
            if fact.quote in part:
                selected.append(fact)
            elif (joined and fact.quote.startswith("و") and fact.quote[1:].strip()
                  and part.startswith(fact.quote[1:])):
                # A buyer can attach "and" to a label. Strip it for the clause
                # check only when the splitter consumed that exact character.
                selected.append(fact.model_copy(update={"quote": fact.quote[1:]}))
            else:
                continue
            if fact in used:
                return False
            used.add(fact)
        if not selected:
            return False
        if len(selected) == 1 and (_single_limit(part, selected[0]) or _visit(part, selected[0])):
            continue
        deadline = (len(selected) == 1 and selected[0].field == "handover_by"
                    and _DEADLINE.fullmatch(part.casefold().translate(_DIGITS)))
        if not deadline and not _complete_clause(part, selected):
            return False
        if verify_turn(part, selected) != (selected, False):
            return False
    return len(used) == len(facts)


_CONDITION = re.compile(
    r"\b(?:must be|only|strictly|facing|near|next to|essential|provided|mandatory|pet[- ]friendly|"
    r"kitchens?|gated community|private entrance|لازم يكون|ضروري|شرط|مدخل خاص|مخزن|"
    r"فقط|حصرا|قريب[ةه]? من|جنب|مواجه[ةه]?|بجوار)\b", re.I
)


_ASIDE = re.compile(
    r"(?:i|we) (?:double[- ]checked|checked again)|مساء الفل|صباح الفل|"
    r"(?:ابعتلي|ابعتولي|عايز[ةه]?) (?:ال)?(?:صور|فيديو|بروشور)(?: الأول| الاول)?[؟?]?|"
    r"(?:please send|(?:could|can) you send) (?:me |us )?(?:a |some |the )?"
    r"(?:photos|pictures|video|brochures?)[?]?"
)


def _unaccounted(text: str, facts: list[Fact], *, adaptive=False, aside=None) -> bool:
    # A model can omit an entire requirement even when every proposed fact
    # is valid. Check independent clauses before accepting a whole-turn match.
    for part, joined in _clauses(text):
        if not part or _FILLER.fullmatch(part.casefold()):
            continue
        if adaptive and (_MEDIA.fullmatch(part.casefold()) or _ASIDE.fullmatch(part.casefold())):
            continue
        if aside and aside.fullmatch(part.casefold()):
            continue
        source = "و" + part if joined else part
        quotes = [f.quote.rstrip(".,،!؛;") if adaptive else f.quote for f in facts]
        if not any(quote and quote in source for quote in quotes):
            return True
        if _CONDITION.search(part) and not _complete_clause(part, facts):
            if adaptive and part.endswith(" ضروري") and _DEADLINE.fullmatch(
                part.removesuffix(" ضروري").casefold().translate(_DIGITS)
            ) and any(f.field == "handover_by" and f.quote in source for f in facts):
                continue
            return True
    return False


def verify(text: str, facts: list[Fact]) -> tuple[list[Fact], bool]:
    """Keep the original review if bounded decomposition cannot cover every word."""
    result = verify_turn(text, facts)
    if not result[1]:
        return result[0], _unaccounted(text, facts)
    if not facts or blocked(text):
        return result
    if _composed(text, facts):
        return facts, False
    return result
