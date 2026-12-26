"""A scoped question can supply context for exactly one subsequent turn."""

import re
from dataclasses import dataclass

from desk.answers import phone_like
from desk.clarification import Issue, answer, detect
from desk.fields import Fact, _DIGITS
from desk.finance import _CADENCE, bare_amount
from desk.hybrid import _UNSAFE
from desk.risk import verify

_PAIR = {"installment_max", "cadence"}


@dataclass(frozen=True)
class Step:
    issue: Issue
    asking: bool
    local: list[Fact] | None


def _complement(text: str, issue: Issue) -> list[Fact]:
    """Pair a single short reply with its original amount or frequency."""
    if issue.field not in _PAIR or not issue.choices or phone_like(text) or len(text) > 64:
        return []
    value = " ".join(text.casefold().translate(_DIGITS).split()).rstrip(".!")
    if issue.field == "cadence":
        value = re.sub(r" per instal{1,2}ment$", "", value)
        amount = bare_amount(value)
        if not amount or amount < 1000 or 1900 <= amount <= 2100:
            return []
        new = Fact(field="installment_max", value=amount, quote=text)
    else:
        value = re.sub(r"^كل قد [إا]يه؟ ", "", value)
        value = re.sub(r"(?:, same amount as above| إن شاء الله)$", "", value)
        name = next((k for k, p in _CADENCE.items() if p.fullmatch(value)), None)
        if not name:
            return []
        new = Fact(field="cadence", value=name, quote=text)
    return [Fact(field=issue.field, value=issue.choices[0], quote=issue.fragment), new]


def plan(text, history, question, retried, targeted, *, saved=None, selective=False):
    if selective:
        from desk.extract import ReviewRequired
        from desk.selective import direct, find_issue, unsafe

        if unsafe(text):
            raise ReviewRequired("Disputed or unsupported buyer requirement")
    if any(_UNSAFE.search(t) or phone_like(t) for t in [text, *(h["text"] for h in history)]):
        return None
    if targeted and history:
        previous = history[-1]["text"]
        prior = find_issue(previous, saved) if selective else detect(previous)
        if not prior and saved and not selective:
            from desk.reasoning import held_issue

            prior = held_issue(history[-1]["text"], saved, deferred=False)
        if prior:
            if selective:
                return Step(prior, False, direct(text, prior) or None)
            return Step(prior, False, answer(text, prior) or _complement(text, prior) or None)
    if retried:
        return None
    issue = find_issue(text) if selective else detect(text)
    if not issue:
        return None
    if issue.field == "amount_role" and question in {"price_max", "down_max", "installment_max"}:
        return None
    return Step(issue, True, issue.peers)


def satisfies(issue: Issue, facts: list[Fact]) -> bool:
    values = {f.field: f.value for f in facts}
    if issue.field == "amount_role":
        matches = [k for k in ("down_max", "price_max", "installment_max")
                   if values.get(k) == issue.choices[0]]
        return len(matches) == 1
    if issue.field in _PAIR and not _PAIR <= values.keys():
        return False
    return issue.field in values and (not issue.choices or values[issue.field] in issue.choices)


def apply_step(profile, text, facts, incomplete, step, previous, *, reasoning=False, saved=None,
               semantic=False, selective=False):
    """Re-derive the prompt and direct answer while holding the conversation lock."""
    def hold():
        return profile | {"review": True}, []

    if profile.get("review") or profile.get("stopped") or incomplete:
        return hold()
    if selective:
        from desk.selective import direct, find_issue, unsafe

        if unsafe(text):
            return hold()
        issue = find_issue(text, facts) if step.asking else find_issue(previous, saved)
    else:
        issue = detect(text if step.asking else previous)
    if not issue and reasoning and not selective:
        from desk.reasoning import held_issue

        issue = held_issue(text if step.asking else previous,
                           facts if step.asking else saved or [], deferred=False)
    if not issue or issue != step.issue:
        return hold()
    targets = _PAIR if issue.field in _PAIR else {issue.field}
    if any(profile.get(k) is not None for k in targets):
        return hold()
    if step.asking:
        if facts != issue.peers:
            return hold()
    else:
        if any(profile.get(f.field) != f.value for f in issue.peers):
            return hold()
        if step.local is not None:
            checked = direct(text, issue) if selective else (answer(text, issue) or _complement(text, issue))
            if facts != checked:
                return hold()
        elif reasoning:
            from desk.reasoning import joint, verify as check
            if semantic:
                from desk.semantic_ground import verify as check
            if selective:
                from desk.selective import verify as check

            if not facts or (joint(text, issue, facts, recheck=True) != facts
                             and check(text, facts) != (facts, False)):
                return hold()
        elif verify(text, facts) != (facts, False):
            return hold()
        if not satisfies(issue, facts):
            return hold()
    updates = {f.field: f.value for f in facts}
    if (len(updates) != len(facts) or
            any(profile.get(k) not in (None, v) for k, v in updates.items())):
        return hold()
    return profile | updates | {"review": False}, facts
