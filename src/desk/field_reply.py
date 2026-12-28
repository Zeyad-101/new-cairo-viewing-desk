"""Recover a direct answer without lending its context to later clauses."""

import re

from desk.answers import _bedrooms, phone_like
from desk.clarification import Issue, answer
from desk.fields import Fact, _DIGITS, _NEGATIVE, _UNCERTAIN
from desk.fieldwise import _MONEY, _TOPICS, assess, dependent
from desk.finance import _SPLIT
from desk.hybrid import _UNSAFE
from desk.ledger import changed_subject
from desk.recovery import _complement, satisfies
from desk.risk_money import _AMOUNT
from desk.selective import unsafe
from desk.semantic_ground import _clauses


_QUALIFIER = re.compile(
    rf"{_NEGATIVE}|{_UNCERTAIN}|\b(?:if|unless|subject to|conditional|depends on|provided|assuming|"
    r"only when|instead|rather|or|actually|correction|mistake|example|excluding|"
    r"half|و?نص|و?ربع(?! سنوي)|لو(?! سمحت)|بشرط|شرط|إلا|الا|بدل|تصحيح|قصدي)\b", re.I
)


def split_reply(text: str, issue: Issue) -> tuple[list[Fact], bool]:
    """The caller must verify that the buyer received the targeted question."""
    if not issue or phone_like(text) or _UNSAFE.search(text) or unsafe(text) or changed_subject(text):
        return [], True
    separator = _SPLIT.search(text)
    if not separator or separator[0] not in (".", ",", "،", ";", "؛", "!", "\n"):
        return [], True
    head = text[:separator.start()].strip()
    tail = text[separator.end():].strip()
    first = answer(head, issue) or _complement(head, issue)
    if not first or not tail or _QUALIFIER.search(tail) or dependent(tail):
        return [], True
    targets = {f.field for f in first}
    if any(re.search(rf"\b(?:{_TOPICS[field]})\b", tail, re.I)
           for field in targets if field in _TOPICS):
        return [], True
    if "bedrooms" in targets and any(_bedrooms(part.casefold().translate(_DIGITS))
                                     for part, _ in _clauses(tail)):
        return [], True
    rest, review = assess(tail, [])
    if targets & {f.field for f in rest} or not satisfies(issue, first + rest):
        return [], True
    # An unassigned amount or label could change the meaning of the answer.
    if targets & _MONEY:
        for part, _ in _clauses(tail):
            if any(f.quote in part and f.field in _MONEY | {"handover_by"} for f in rest):
                continue
            if _AMOUNT.search(part.casefold().translate(_DIGITS)) or any(
                re.search(rf"\b(?:{_TOPICS[field]})\b", part, re.I)
                for field in _MONEY if field in _TOPICS
            ):
                return [], True
    return first + rest, review
