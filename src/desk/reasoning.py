"""Reconcile model evidence with a delivered question or a held buyer turn."""

import re

from desk.clarification import Issue, _deferred, _parts, _unknown, answer
from desk.explicit import _BED, _DISTRICT
from desk.fields import Fact, _DIGITS
from desk.finance import _SPLIT
from desk.qualification import covered
from desk.reason_ground import verify
from desk.recovery import Step, _complement


_PEERS = {
    "district": rf"(?:(?:my family is|we are|i'm) looking in|(?:a )?(?:flat|apartment) in|"
                rf"بدور على شقة في|عايزين في) {_DISTRICT}",
    "bedrooms": rf"{_BED} (?:for (?:me|us|my family)|ليا ولابني|لينا)",
    "handover_by": r"(?:(?:move in|handover|delivery|keys) by (?:december |end of )?20\d\d|"
                   r"(?:ال)?(?:تسليم|استلام) (?:لحد )?(?:نهاية|آخر|ديسمبر) 20\d\d(?: بالكتير)?)",
    "wants_visit": r"(?:i|we)'d (?:like|love) to (?:visit|view the apartment|take a look)|"
                   r"(?:i |we )?want to view it",
}


def _complete_clause(part: str, facts: list[Fact]) -> bool:
    selected = [f for f in facts if f.quote in part]
    if not selected:
        return part.casefold() in {"مساء الخير", "مساء النور", "hello", "hi"}
    expected = covered(part)
    if expected:
        return {(f.field, f.value) for f in selected} == {(f.field, f.value) for f in expected}
    value = part.casefold().translate(_DIGITS).replace("’", "'")
    return len(selected) == 1 and bool(re.fullmatch(_PEERS.get(selected[0].field, ""), value))


def _accounted(text: str, facts: list[Fact]) -> bool:
    """Don't discard an independent requirement while explaining a hold."""
    return (bool(facts) and len({f.field for f in facts}) == len(facts)
            and not any(f.explicit_correction for f in facts)
            and all(_complete_clause(part, facts) for part in _parts(text) if part)
            and verify(text, facts) == (facts, False))


def _pending(part, deferred):
    value = part.casefold().replace("’", "'").rstrip("?؟")
    issue = _unknown(re.sub(r" each (?=payment|instal{1,2}ment)", " per ", value))
    if issue or not deferred:
        return issue
    if re.fullmatch(r"can (?:i|we) pay in instal{1,2}ments|ينفع (?:[أا]قسط|نقسط|التقسيط)", value):
        return "installment_max", ()
    if re.fullmatch(r"(?:بفكر لسه|لسه بفكر) في (?:السعر|الميزانية|الميزانيه)", value):
        return "price_max", ()
    if re.fullmatch(r"(?:i'm|we're) still checking how much (?:i|we) can put down", value):
        return "down_max", ()
    if re.fullmatch(r"(?:كنت هقولك على )?المعاينة بس مش ضامن وقتي|"
                    r"(?:i'm )?not sure i can come over", value):
        return "wants_visit", (True, False)
    return _deferred(part)


def held_issue(text: str, saved: list[Fact], *, deferred=True) -> Issue | None:
    """Remove exactly one recognized uncertainty and recheck the saved evidence."""
    from desk.answers import phone_like
    from desk.hybrid import _UNSAFE

    if _UNSAFE.search(text) or phone_like(text):
        return None
    issue = None
    remainder = []
    for part in _parts(text):
        if not part:
            continue
        pending = _pending(part, deferred)
        if not pending:
            remainder.append(part)
            continue
        if issue:
            return None
        issue = Issue(*pending, saved, part)
    if issue and not remainder and deferred and not saved:
        return issue
    if not issue or not _accounted(". ".join(remainder), saved):
        return None
    pair = {"cadence", "installment_max"}
    targets = pair if issue.field in pair else {issue.field}
    return None if any(f.field in targets for f in saved) else issue


def question(text: str, facts: list[Fact]) -> Step | None:
    """A quoted half-schedule may guide a question, never a confirmed limit."""
    issue = held_issue(text, facts, deferred=False)
    if not issue:
        for fact in facts:
            if fact.field not in {"cadence", "installment_max"} or fact.explicit_correction:
                continue
            other = [f for f in facts if f != fact]
            pending = held_issue(text, other, deferred=False)
            if (pending and fact.field == pending.field and fact.value in pending.choices
                    and fact.quote in pending.fragment):
                issue = pending
                break
    return Step(issue, True, issue.peers) if issue else None


def joint(text: str, issue: Issue, facts: list[Fact], *, recheck=False) -> list[Fact]:
    """A direct answer can be followed by separately grounded model facts."""
    boundary = _SPLIT.search(text)
    if not boundary:
        return []
    head, rest = text[:boundary.start()].strip(), text[boundary.end():].strip()
    direct = answer(head, issue) or _complement(head, issue)
    if not direct or len({f.field for f in facts}) != len(facts):
        return []
    known = {f.field: f.value for f in direct}
    peers = []
    for fact in facts:
        if fact.field not in known:
            peers.append(fact)
        elif recheck and fact in direct:
            continue
        elif fact.value != known[fact.field] or fact.explicit_correction or fact.quote not in head:
            return []
    return direct + peers if _accounted(rest, peers) else []
