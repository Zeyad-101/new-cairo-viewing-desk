"""Ask about one open requirement only when the rest of the turn is covered."""

import re

from desk.answers import phone_like
from desk.clarification import Issue, _parts, answer, detect
from desk.fields import Fact
from desk.finance import _SPLIT
from desk.grounding import _FILLER
from desk.hybrid import _UNSAFE
from desk.qualification import covered
from desk.reason_ground import verify as verify_turn
from desk.recovery import _complement
from desk.risk import blocked
from desk.selective_issue import identify
from desk.selective_safety import unsafe
from desk.semantic_ground import _ASIDE, _composed, _unaccounted


_PAIR = {"installment_max", "cadence"}
_BACKGROUND = re.compile(
    r"(?:i['’]m|i am|we are|we['’]re) (?:relocating|overseas|abroad)|"
    r"(?:i['’]m |we['’]re )?buying for (?:myself|ourselves|(?:my|our) family)|"
    r"(?:please|(?:could|can) you) email (?:me |us )?(?:a |the )?brochure[?]?|"
    r"(?:شفت|شفنا) [اإ]علانكم"
)
_DECISION = re.compile(
    r"^(?:let['’]s (?:go with|stick to)|(?:we|i) decided on|i choose|خلينا في|اتفقنا على)\s+", re.I
)
_VISIT = re.compile(
    r"(?:(?:i|we)(?:['’]d| would) love to (?:visit|book a viewing)[.!]?|"
    r"(?:can|could) (?:i|we) have a look at the (?:flat|apartment|unit)[?؟]?|"
    r"احجزو?لي معاينة[.!]?)", re.I
)


def verify(text: str, facts: list[Fact]) -> tuple[list[Fact], bool]:
    """Recheck the same facts before saving, including independent conditions."""
    if unsafe(text):
        return [], True
    accepted, review = verify_turn(text, facts)
    if review:
        if facts and not blocked(text) and _composed(text, facts):
            return facts, False
        return accepted, True
    return accepted, _unaccounted(text, facts, adaptive=True, aside=_BACKGROUND)


def local(text: str) -> list[Fact]:
    """A complete deterministic parse can avoid a provider request."""
    facts = covered(text)
    if not facts or any(f.explicit_correction for f in facts):
        return []
    return facts if verify(text, facts) == (facts, False) else []


def find_issue(text: str, proposed: list[Fact] | None = None) -> Issue | None:
    if unsafe(text) or _UNSAFE.search(text) or phone_like(text):
        return None
    known = detect(text)
    if known:
        if known.field in _PAIR and known.fragment.endswith(("?", "؟")):
            return None
        return known

    pending = None
    parts = []
    for part in _parts(text):
        if not part or any(pattern.fullmatch(part.casefold())
                           for pattern in (_FILLER, _ASIDE, _BACKGROUND)):
            continue
        opened = identify(part)
        if not opened:
            parts.append(part)
        elif pending:
            return None
        else:
            pending = (*opened, part)
    if not pending:
        return None

    field, choices, fragment = pending
    targets = _PAIR if field in _PAIR else {field}
    remainder = ". ".join(parts)
    peers = local(remainder) if parts else []
    if parts and not peers:
        if not proposed:
            return None
        peers = [f for f in proposed if f.field not in targets]
        if not peers or blocked(remainder) or not _composed(remainder, peers):
            return None
    if proposed:
        for fact in proposed:
            if fact.field in targets:
                if (fact.field != field or fact.value not in choices or fact.quote not in fragment
                        or fact.explicit_correction):
                    return None
            elif not any((f.field, f.value) == (fact.field, fact.value) for f in peers):
                return None
    if any(f.field in targets or f.explicit_correction or f.quote not in text for f in peers):
        return None
    return Issue(field, choices, peers, fragment)


def direct(text: str, issue: Issue) -> list[Fact]:
    """Only the first clause can borrow context from a delivered question."""
    if unsafe(text):
        return []
    text = _DECISION.sub("", text.strip(), count=1)
    direct_facts = answer(text, issue) or _complement(text, issue)
    if direct_facts:
        return direct_facts
    separator = _SPLIT.search(text)
    if not separator or blocked(text):
        return []
    head = text[:separator.start()].strip()
    first = answer(head, issue) or _complement(head, issue)
    tail = text[separator.end():].strip()
    rest = ([Fact(field="wants_visit", value=True, quote=tail)]
            if _VISIT.fullmatch(tail) else local(tail))
    if not first or not rest or {f.field for f in first} & {f.field for f in rest}:
        return []
    return first + rest
