"""Reconstruct a single answerable gap from the actual buyer message."""

import re

from desk.answers import phone_like
from desk.clarification import Issue
from desk.fields import Fact, _DIGITS
from desk.hybrid import _UNSAFE
from desk.ledger import changed_subject
from desk.proposal import listing_price
from desk.ready_evidence import clauses, deferred
from desk.risk_money import _AMOUNT, _evidence, _value
from desk.selective import local, unsafe

_PAIR = {"cadence", "installment_max"}
_CEILING = re.compile(
    r"(?:(?:[أا]قص[ىي] قسط|[آا]خري في القسط|حدي في القسط) #|"
    r"(?:قسط|القسط|قسطي) # (?:بالكتير|بحد [أا]قص[ىي]))"
)


def unconfirmed_price(text: str) -> bool:
    """The local parser must respect the same asking-price guard as Gemini."""
    return any(listing_price(part) and _AMOUNT.search(part.translate(_DIGITS))
               for part in clauses(text))


def _unpaired(part: str) -> Issue | None:
    text = part.translate(_DIGITS)
    amount = _AMOUNT.search(text)
    if not amount or not _CEILING.fullmatch(text[:amount.start()] + "#" + text[amount.end():]):
        return None
    value = _value(amount[0])
    if value and value >= 1000 and not 1900 <= value <= 2100:
        return Issue("installment_max", (value,), [], part)
    return None


def question(text: str, proposed: list[Fact] | None = None) -> Issue | None:
    """Ask only when every other clause can be checked independently."""
    if (not re.search("[ء-ي]", text) or unsafe(text) or changed_subject(text)
            or phone_like(text) or _UNSAFE.search(text) or unconfirmed_price(text)):
        return None
    issue = None
    rest = []
    for part in clauses(text):
        if not part:
            continue
        candidate = deferred(part) or _unpaired(part)
        if candidate is None:
            rest.append(part)
        elif issue or candidate.field == "district":
            return None
        else:
            issue = candidate
    if not issue or (not rest and not issue.choices):
        return None
    targets = _PAIR if issue.field in _PAIR else {issue.field}
    context = ". ".join(rest)
    proposals = proposed or []
    if len({f.field for f in proposals}) != len(proposals):
        return None
    for fact in proposals:
        if fact.explicit_correction or fact.quote not in text:
            return None
        if fact.field in targets:
            token = _AMOUNT.search(issue.fragment.translate(_DIGITS))
            if (fact.field != issue.field or issue.choices != (fact.value,)
                    or not token or not _evidence(fact, issue.fragment, token[0], [])):
                return None
    known = [f for f in proposals if f.field not in targets]
    peers = local(context) if rest else []
    if rest and not peers:
        from desk.fieldwise import assess

        peers, held = assess(context, known, strict=True, model_complete=True)
        if held or not peers:
            return None
    if any(f.field in targets or f.explicit_correction or f.quote not in text for f in peers):
        return None
    # A locally verified peer can have a wider quote than Gemini returned.
    # Keep the checked quote and reject any contradictory proposal.
    if any(f.quote not in context or not any(p.field == f.field and p.value == f.value for p in peers)
           for f in known):
        return None
    return Issue(issue.field, issue.choices, peers, issue.fragment)
