"""Qualify fully covered buyer messages and resolve one outstanding ambiguity."""

import re

from desk.answers import _FREQUENCIES, phone_like
from desk.explicit import LOCATION_DETAIL, _SPLIT as separate, explicit_facts
from desk.extract import ReviewRequired
from desk.fields import Fact, _DIGITS, _MONEY, normalize_money
from desk.finance import _SPLIT, financial_facts
from desk.hybrid import _UNSAFE
from desk.partial import extract_partial


def covered(text: str) -> list[Fact]:
    """Every substantive clause must match in full, with each field stated once."""
    if _UNSAFE.search(text) or phone_like(text) or re.search(LOCATION_DETAIL, text, re.I):
        return []
    facts = []
    for raw in _SPLIT.split(text):
        clause = raw.strip()
        if clause.casefold() in {"", "hi", "hello", "please", "thanks", "شكرا", "السلام عليكم"}:
            continue
        group = financial_facts(clause)
        if not group:
            # The explicit parser also splits on Arabic conjunctions. Validate
            # all pieces so one supported phrase cannot hide a condition.
            for part in separate.split(clause):
                if part.strip():
                    found = explicit_facts(part.strip())
                    if not found:
                        return []
                    group.extend(found)
        if not group:
            return []
        if clause.endswith(("?", "؟")) and not any(f.field == "wants_visit" for f in group):
            return []
        facts.extend(group)
    if len({f.field for f in facts}) != len(facts):
        return []
    return facts


def _issue(raw):
    value = " ".join(raw.casefold().translate(_DIGITS).split()).rstrip(".!?؟")
    if re.fullmatch(r"maybe(?: a)? (?:visit|viewing|tour)|ممكن (?:معاينة|أعاين|اعاين)", value):
        return "wants_visit", (True, False)
    if pair := re.fullmatch(r"([1-9])\s*(?:or|أو|او|/)\s*([1-9]) (?:beds?|bedrooms?|غرف|أوض)", value):
        return "bedrooms", (int(pair[1]), int(pair[2]))
    if re.fullmatch(r"(?:i have |i can pay )?(?:100|[1-9]\d?)\s*[%٪] (?:for the deposit|down|upfront|مقدم)", value):
        return "down_max", None
    for cadence, pattern in _FREQUENCIES.items():
        if re.fullmatch(rf"(?:{pattern})(?: install?ments?| payments?)?", value):
            return "cadence", (cadence,)
    amount = re.fullmatch(r"(?:instal{1,2}ment|(?:ال)?قسط) (.+)", value)
    if amount and _MONEY.fullmatch(amount[1]):
        try:
            return "installment_max", (normalize_money(amount[1]),)
        except ValueError:
            return None
    return None


def pending_issue(text):
    parts = [p.strip() for p in _SPLIT.split(text) if p.strip()]
    issues = [(i, issue) for i, part in enumerate(parts) if (issue := _issue(part))]
    if len(issues) != 1 or _UNSAFE.search(text) or phone_like(text):
        return None
    index, (field, choices) = issues[0]
    parts.pop(index)
    peers = covered(". ".join(parts))
    if (parts and not peers) or any(f.field == field or f.quote not in text for f in peers):
        return None
    return field, choices, peers


def check_frequency(history: list[dict], text: str) -> None:
    """An unconfirmed cadence survives a conflicting payment or an unrelated reply."""
    pending = set()
    for turn in history:
        prior = turn["text"]
        if (issue := pending_issue(prior)) and issue[0] == "cadence":
            pending.update(issue[1])
        elif pending and _confirms_frequency(prior, pending):
            pending.clear()
    if pending and not _confirms_frequency(text, pending):
        raise ReviewRequired("Restate the installment and confirm its frequency")


def _confirms_frequency(text, pending):
    return any(f.field == "cadence" and (pending == {f.value} or f.explicit_correction)
               for f in financial_facts(text))


def qualify(text: str, history: list[dict], usage: dict | None = None, *, phase13=False):
    from desk.grounding import uncertain_limit

    if not phase13 and (uncertain_limit(text) or re.search(
        r"\b(?:my (?:cousin|friend|relative|colleague|neighbor|neighbour)|"
        r"صاحبي|صاحبتي|زميلي|قريبي|ابن عمي|بنت عمي)\b", text, re.I
    )):
        return [], True
    if any(_UNSAFE.search(turn["text"]) or re.search(LOCATION_DETAIL, turn["text"], re.I)
           for turn in [*history, {"text": text}]):
        return [], True
    for clause in _SPLIT.split(text):
        if clause.rstrip().endswith(("?", "؟")):
            proposals = explicit_facts(clause)
            if any(f.field != "wants_visit" for f in proposals) and not any(
                f.field == "wants_visit" for f in proposals
            ):
                return [], True
    if issue := pending_issue(text):
        if usage is not None:
            usage["total_tokens"] = 0
        return issue[2], True
    facts = covered(text)
    if facts and (len(facts) > 1 or facts[0].explicit_correction or facts[0].field != "price_max"):
        if usage is not None:
            usage["total_tokens"] = 0
        return facts, False
    return extract_partial(text, history, usage, model_led=not phase13)


def resolved(previous: str | None, profile: dict, accepted: list[Fact]) -> bool:
    """Only a direct answer to a single, identifiable issue may release review."""
    if not previous:
        return False
    if issue := pending_issue(previous):
        field, choices, peers = issue
        return (any(f.field == field and (choices is None or f.value in choices) for f in accepted)
                and all(profile.get(f.field) == f.value for f in peers))
    previous_facts = covered(previous)
    conflicts = {f.field for f in previous_facts if profile.get(f.field) != f.value}
    corrected = {f.field for f in accepted if f.explicit_correction}
    return bool(conflicts) and conflicts <= corrected
