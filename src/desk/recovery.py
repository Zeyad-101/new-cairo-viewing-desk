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
    interrupted: bool = False
    split: bool = False


def _complement(text: str, issue: Issue) -> list[Fact]:
    """Pair a single short reply with its original amount or frequency."""
    if issue.field not in _PAIR or len(issue.choices) != 1 or phone_like(text) or len(text) > 64:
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


def _direct(text, issue, fieldwise):
    from desk.selective import direct

    if (reply := direct(text, issue)) or not fieldwise:
        return reply
    from desk.egyptian import standalone

    facts = standalone(text)
    targets = _PAIR if issue.field in _PAIR else {issue.field}
    return facts if {f.field for f in facts} == targets and satisfies(issue, facts) else []


def _independent(text, issue):
    """An interruption supplies its own context and leaves the question open."""
    from desk.selective import local

    facts = local(text)
    fields = {f.field for f in facts}
    targets = _PAIR if issue.field in _PAIR else {issue.field}
    if issue.field == "amount_role" or fields & targets or len(fields) != len(facts):
        return []
    if fields & _PAIR and not _PAIR <= fields:
        return []
    return facts


def plan(text, history, question, retried, targeted, *, saved=None, selective=False,
         stateful=False, reviewing=False, fieldwise=False):
    if selective:
        from desk.extract import ReviewRequired
        from desk.selective import find_issue, unsafe

        if unsafe(text):
            raise ReviewRequired("Disputed or unsupported buyer requirement")
        if fieldwise:
            from desk.egyptian import needs_consultant
            from desk.followup import unconfirmed_price

            if needs_consultant(text) or unconfirmed_price(text):
                raise ReviewRequired("Disputed or unsupported buyer requirement")
    if stateful:
        from desk.ledger import changed_subject

        if changed_subject(text):
            raise ReviewRequired("Buyer or property scope changed")
        if reviewing:
            return None
    if any(_UNSAFE.search(t) or phone_like(t) for t in [text, *(h["text"] for h in history)]):
        return None
    if targeted and history:
        previous = history[-1]["text"]
        prior = find_issue(previous, saved) if selective else detect(previous)
        if fieldwise and not prior:
            from desk.followup import question as followup

            prior = followup(previous, saved)
        if not prior and saved and not selective:
            from desk.reasoning import held_issue

            prior = held_issue(history[-1]["text"], saved, deferred=False)
        if prior:
            if selective:
                reply = _direct(text, prior, fieldwise)
                if fieldwise and not reply:
                    from desk.field_reply import split_reply

                    partial, _ = split_reply(text, prior)
                    if partial:
                        return Step(prior, False, partial, split=True)
                if stateful and not reply and (other := _independent(text, prior)):
                    return Step(prior, False, other, interrupted=True)
                return Step(prior, False, reply or None)
            return Step(prior, False, answer(text, prior) or _complement(text, prior) or None)
    if retried:
        return None
    issue = find_issue(text) if selective else detect(text)
    if fieldwise and not issue:
        from desk.followup import question as followup

        issue = followup(text)
    if not issue:
        return None
    if fieldwise and issue.field == "wants_visit" and issue.fragment.endswith(("?", "؟")):
        from desk.fieldwise import assess
        from desk.ready_evidence import confirms
        from desk.selective import local

        # A direct viewing request can look like uncertainty in isolation.
        # Skip the question only when the entire message is independently clear.
        facts = local(text)
        visit = [f for f in facts if f.field == "wants_visit"]
        if confirms(issue.fragment, visit) and not assess(text, facts, strict=True)[1]:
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
               semantic=False, selective=False, stateful=False, fieldwise=False):
    """Re-derive the prompt and direct answer while holding the conversation lock."""
    def hold():
        return profile | {"review": True}, []

    if profile.get("review") or profile.get("stopped") or incomplete:
        return hold()
    if selective:
        from desk.selective import find_issue, unsafe

        if unsafe(text):
            return hold()
        issue = find_issue(text, facts) if step.asking else find_issue(previous, saved)
        if fieldwise and not issue:
            from desk.followup import question

            issue = question(text, facts) if step.asking else question(previous, saved)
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
    partial = False
    if step.asking:
        if facts != issue.peers:
            return hold()
    else:
        if any(profile.get(f.field) != f.value for f in issue.peers):
            return hold()
        if step.interrupted:
            if not stateful or not facts or facts != _independent(text, issue):
                return profile | {"review": True, "manual_hold": True}, []
            if any(profile.get(f.field) not in (None, f.value) for f in facts):
                return profile | {"review": True, "manual_hold": True}, []
            return profile | {f.field: f.value for f in facts} | {"review": True}, facts
        if step.split:
            from desk.field_reply import split_reply

            checked, partial = split_reply(text, issue)
            if not fieldwise or not checked or facts != checked:
                return hold()
        elif step.local is not None:
            checked = (_direct(text, issue, fieldwise) if selective
                       else answer(text, issue) or _complement(text, issue))
            if facts != checked:
                return hold()
        elif reasoning:
            from desk.reasoning import joint, verify as check
            if semantic:
                from desk.semantic_ground import verify as check
            if selective:
                from desk.selective import verify as check

            if not facts:
                return hold()
            if joint(text, issue, facts, recheck=True) != facts:
                if check(text, facts) != (facts, False):
                    return hold()
                if fieldwise:
                    from desk.fieldwise import assess

                    confirmed, disputed = assess(text, facts)
                    if disputed or {f.field: f.value for f in confirmed} != {f.field: f.value for f in facts}:
                        return hold()
        elif verify(text, facts) != (facts, False):
            return hold()
        if not satisfies(issue, facts):
            return hold()
    updates = {f.field: f.value for f in facts}
    if (len(updates) != len(facts) or
            any(profile.get(k) not in (None, v) for k, v in updates.items())):
        return hold()
    return profile | updates | {"review": partial}, facts
