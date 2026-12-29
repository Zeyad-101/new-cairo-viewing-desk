"""Reconstruct unresolved requirements from a consecutive run of reviews."""

import re

from desk.answers import phone_like
from desk.clarification import Issue, _parts
from desk.fields import Fact
from desk.hybrid import _UNSAFE
from desk.pending import pending
from desk.qualification import covered
from desk.ready_evidence import both_payments_pending, clauses, deferred
from desk.recovery import satisfies
from desk.selective import find_issue, unsafe, verify


_PAIR = {"installment_max", "cadence"}
_OTHER_SUBJECT = re.compile(
    r"\b(?:(?:another|different|second|other|multiple|both|two|three|[2-9]) "
    r"(?:buyers?|clients?|apartments?|units?|properties|property|flats?|homes?)|"
    r"for (?:an? |the )?(?:office|shop|store|clinic|business)|"
    r"for (?:my|our) \w+['’]s|"
    r"(?:ل|لل)?(?:شقتين|وحدتين|مكتب|محل|عيادة)|"
    r"(?:ل)?(?:شقة|وحدة|عميل|مشتري) (?:تاني[هة]?|آخر|[أا]خرى))\b", re.I
)


def changed_subject(text: str) -> bool:
    """The profile represents one buyer looking for one residential unit."""
    return bool(_OTHER_SUBJECT.search(" ".join(text.split())))


def _coherent(facts: list[Fact]) -> bool:
    fields = {f.field for f in facts}
    return len(fields) == len(facts) and (not fields & _PAIR or _PAIR <= fields)


def _explain(text: str, saved: list[Fact], *, fieldwise=False) -> tuple[list[Issue], list[Fact]]:
    """Account for the entire turn before considering a later answer."""
    if unsafe(text) or changed_subject(text) or _UNSAFE.search(text) or phone_like(text):
        return [], []
    if issue := find_issue(text, saved):
        return [issue], issue.peers

    # Two open decisions cannot safely share a prompt. A buyer can still
    # volunteer both answers, provided each original clause is unambiguous.
    issues = []
    peers = []
    remainder = []
    for part in (clauses(text) if fieldwise else _parts(text)):
        if not part:
            continue
        if fieldwise and both_payments_pending(part):
            issues.extend(Issue(field, (), [], part) for field in ("down_max", "installment_max"))
            continue
        if issue := find_issue(part) or pending(part) or (deferred(part) if fieldwise else None):
            if issue.field == "amount_role":
                return [], []
            issues.append(issue)
            peers.extend(issue.peers)
        else:
            remainder.append(part)
    if remainder and saved and not peers:
        if fieldwise:
            from desk.fieldwise import assess

            checked, rejected = assess(". ".join(remainder), saved, strict=True)
            if not rejected and set(checked) == set(saved):
                return issues, saved
        # A quote may be narrower than the clause that establishes its role.
        # Recheck all remaining clauses together before using stored evidence.
        context = ". ".join(remainder)
        if verify(context, saved) == (saved, False):
            return issues, saved
    for part in remainder:
        local = covered(part)
        if not local or verify(part, local) != (local, False):
            return [], []
        peers.extend(local)
    return issues, peers


def resolve(profile: dict, holds: tuple[tuple[str, list[Fact]], ...], current: list[Fact],
            *, fieldwise=False) -> bool:
    """Check a complete, verified update against every consecutive held turn.

    Walk backwards so only later accepted facts can answer an open decision.
    The profile alone cannot tell us when the buyer supplied a value.
    """
    if not holds or not current or profile.get("manual_hold") or profile.get("stopped"):
        return False
    if not _coherent(current) or any(
        profile.get(f.field) not in (None, f.value) and not f.explicit_correction
        for f in current
    ):
        return False
    later = {f.field: f for f in current}
    for index in reversed(range(len(holds))):
        text, saved = holds[index]
        if fieldwise and index and not saved:
            from desk.fieldwise import aside

            # A request for photos cannot answer or erase an earlier question.
            parts = [p for p in _parts(text) if p]
            if parts and all(aside(p) for p in parts):
                continue
        issues, peers = _explain(text, saved, fieldwise=fieldwise)
        if not (issues or peers) or not _coherent(saved) or not _coherent(peers):
            return False
        expected = {f.field: f.value for f in peers}
        recorded = {f.field: f.value for f in saved}
        if any(f.quote not in text or expected.get(f.field) != f.value
               or profile.get(f.field) != f.value for f in saved):
            return False
        seen = set(expected)
        for issue in issues:
            if issue.field in seen or not satisfies(issue, list(later.values())):
                return False
            seen.add(issue.field)
        for field, value in expected.items():
            if field in recorded:
                continue
            if field not in later or later[field].value != value:
                return False
        # A fully recorded first turn without an identifiable uncertainty
        # leaves the cause of review unknown. Don't release it incidentally.
        if index == 0 and not issues and expected == recorded:
            return False
        for fact in saved:
            later.setdefault(fact.field, fact)
    return True
