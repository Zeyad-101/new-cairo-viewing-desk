"""Separate independently supported facts from the decision to close a hold."""

import re
from collections import Counter

from desk.answers import phone_like
from desk.fields import Fact, _DIGITS
from desk.grounding import _FILLER, _MEDIA
from desk.hybrid import _UNSAFE
from desk.ledger import changed_subject
from desk.pending import pending
from desk.proposal import listing_price, supports
from desk.qualification import covered
from desk.ready_evidence import clauses, confirms
from desk.risk_home import _AREA, _NEGATIVE
from desk.risk_money import _AMOUNT
from desk.selective import _ASIDE, _BACKGROUND, find_issue, unsafe, verify
from desk.semantic_ground import _composed


_PAIR = {"cadence", "installment_max"}
_MONEY = {"price_max", "down_max", *_PAIR}
_TOPICS = {
    "price_max": r"budget|price|total|ميزاني\w*|السعر",
    "down_max": r"down|deposit|upfront|at signing|مقدم|المقدم",
    "cadence": r"monthly|quarterly|every month|every three months|instal{1,2}ments?|قسط|القسط|شهري|ربع سنوي",
    "bedrooms": r"bedrooms?|beds?|غرف\w*|أوض\w*",
    "handover_by": r"handover|delivery|keys|move in|التسليم|الاستلام",
    "wants_visit": r"viewing|visit|tour|معاينة|أعاين",
}
_DEPENDENT = re.compile(
    r"^(?:only if|if|unless|subject to|pending|provided|depending|actually|instead|or|"
    r"that was|that is|sorry|not(?! sure)|(?:just )?an example|only after|"
    r"(?:(?:the|my|our) )?(?:bank|lender) (?:rejected|declined|has to|needs to|must)|"
    r"scratch that|wrong|incorrect|(?:just )?(?:kidding|joking)|"
    r"(?:i|we) (?:withdraw|retract|cannot|can't|meant)|"
    r"لما|لو(?! سمحت)|ده مثال|بشرط|قصدي|تصحيح|أو|او)\b", re.I
)
_LIMIT = {
    "price_max": r"(?:# in total|(?:overall budget|price ceiling|حدي|ميزانيتي) #)",
    "down_max": r"(?:(?:the |my |our )?(?:deposit|down payment) is #|# on signing)",
}
_QUALIFIED = re.compile(
    r"\b(?:if|unless|provided|depending|pending|or|between|maybe|rather|instead|"
    r"example|mistake|hypothetical|wrong|only after|subject to|لو(?! سمحت)|بشرط|"
    r"مثال|غلط|بين|ولا|أو|او|محتار[ةه]?)\b", re.I
)
_SCHEDULE = re.compile(
    r"(?:i can pay |we can pay |القسط )?# "
    r"(?:(?:per|a|every) (?:quarter|month)|monthly|quarterly|كل (?:3|تلات|ثلاث) شهور|شهري|ربع سنوي)"
    r"(?: is (?:fine|doable)| works for (?:me|us)| تمام| مناسب)?"
)
_DEADLINE = re.compile(
    r"(?: but | و)(?:(?:i|we) need (?:keys|handover|delivery) (?:by|before) (?:december )?|"
    r"(?:نستلم|أستلم) (?:قبل|لحد) )20\d\d"
)


def dependent(text: str) -> bool:
    return bool(_DEPENDENT.match(text.strip()))


def _supported(part, facts):
    if not facts or verify(part, facts) != (facts, False):
        return False
    if any(f.field == "handover_by" for f in facts) and re.search(
        r"\b(?:جايز|يمكن|احتمال)\b", part
    ):
        return False
    # A buyer can retract a location or date after naming it. A negative
    # viewing preference is itself a valid answer, scoped to that field.
    if any(f.field in {"district", "bedrooms", "handover_by"} for f in facts):
        value = part.casefold().replace("’", "'")
        # When the district is the subject of a new assertion, the name
        # alone does not establish the buyer's choice.
        if area := _AREA.search(value):
            tail = value[area.end():].strip()
            if re.match(r"(?:is|was|has|had|would|will|كان|كانت|هو|هي)\b", tail):
                return False
        if (_NEGATIVE.search(value) or re.search(
                r"\b(?:incorrect|wrong|mistake|invalid|unacceptable|impossible|غلط|مرفوض|خطأ)\b", value)):
            return False
    if _composed(part, facts):
        return True
    # A viewing verb inside a longer Arabic request may refer to a remote
    # tour or depend on another condition. Only a complete match can opt in.
    if re.search("[ء-ي]", part) and any(f.field == "wants_visit" and f.value for f in facts):
        return False
    # The housing verifier already checks bedroom counts, district context,
    # deadlines and visit intent. Requiring a second local parse loses valid
    # evidence in code-switched clauses that the deterministic grammar misses.
    if not any(f.field in _MONEY for f in facts) and not _QUALIFIED.search(part):
        return True
    fields = {f.field for f in facts}
    if fields == _PAIR or fields == _PAIR | {"handover_by"}:
        value = part.casefold().translate(_DIGITS)
        if "handover_by" in fields:
            deadline = _DEADLINE.search(value)
            if not deadline or deadline.end() != len(value):
                return False
            value = value[:deadline.start()]
        return bool(_SCHEDULE.fullmatch(_AMOUNT.sub("#", value)))
    # An exact price or deposit expression can have a narrower model quote.
    if len(facts) == 1 and facts[0].field in _LIMIT:
        value = _AMOUNT.sub("#", part.casefold().translate(_DIGITS))
        return bool(re.fullmatch(_LIMIT[facts[0].field], value))
    return False


def aside(text: str) -> bool:
    return bool(re.fullmatch(r"what (?:payment )?plans do you have\?|مسا الخير", text, re.I)) or any(
        p.fullmatch(text.casefold()) for p in (_FILLER, _MEDIA, _ASIDE, _BACKGROUND)
    )


def _scoped_revision(text: str, proposed: list[Fact], *, complete: bool) -> list[Fact]:
    """A leading correction applies only to the first complete requirement."""
    marker = re.match(r"^(?:تصحيح|تعديل)[،.]\s+", text)
    changed = {f.field for f in proposed if f.explicit_correction}
    if not marker or not changed or len({f.field for f in proposed}) != len(proposed):
        return []
    # Some proposals mark both the amount and frequency as corrected.
    # Together they describe a single replacement schedule.
    if len(changed) != 1 and changed != _PAIR:
        return []
    target = "installment_max" if changed == _PAIR else next(iter(changed))
    if target not in {"price_max", "down_max", "installment_max", "handover_by"}:
        return []
    parts = [p for p in clauses(text[marker.end():]) if p]
    if len(parts) not in (1, 2) or parts[0].endswith(("?", "؟")) or listing_price(parts[0]):
        return []
    first = _PAIR if target == "installment_max" else {target}
    if {f.field for f in proposed} != first | ({"wants_visit"} if len(parts) == 2 else set()):
        return []
    if target == "down_max":
        # Arabic contracts ل + المقدم to للمقدم. Re-parse the whole
        # clause independently before storing the buyer's literal words.
        deposit = next(f for f in proposed if f.field == target)
        if deposit.quote not in parts[0] and deposit.quote.startswith("المقدم "):
            from desk.egyptian import standalone

            local = standalone(parts[0])
            if (not parts[0].endswith("ل" + deposit.quote[1:]) or len(local) != 1
                    or local[0].field != target or local[0].value != deposit.value):
                return []
            proposed = [f.model_copy(update={"quote": parts[0]}) if f.field == target else f
                        for f in proposed]
    revision = [f.model_copy(update={"explicit_correction": False}) for f in proposed if f.field in first]
    visit = [f for f in proposed if f.field == "wants_visit"]
    if not complete:
        # An uncertain response cannot authorize a visit. Retain only a
        # deadline whose exact wording independently fixes the year boundary.
        if target != "handover_by" or (visit and not confirms(parts[1], visit)):
            return []
        from desk.egyptian import exclusive_year

        corrected = exclusive_year([parts[0]], revision)
        if corrected == revision or not confirms(parts[0], corrected):
            return []
        return [corrected[0].model_copy(update={"explicit_correction": True})]
    if confirms(parts[0], revision) and (not visit or confirms(parts[1], visit)):
        return proposed
    return []


def assess(text: str, proposed: list[Fact], *, strict=False, model_complete=False) -> tuple[list[Fact], bool]:
    """Rebuild the accepted set from whole clauses, rejecting competing values."""
    if phone_like(text) or _UNSAFE.search(text) or unsafe(text) or changed_subject(text):
        return [], True
    if revision := _scoped_revision(text, proposed, complete=model_complete):
        return revision, not model_complete
    accepted = []
    disputed = set()
    review = False
    previous = set()
    conditional = False
    schedule_due = False
    for part in clauses(text):
        if not part:
            continue
        if schedule_due:
            schedule_due = False
            if not confirms(part, [f for f in proposed if f.quote in part and f.field in _PAIR]):
                review = True
        if aside(part):
            continue
        if re.fullmatch(r"(?:about|regarding) (?:the |my |our )?instal{1,2}ments|بالنسبة للقسط", part, re.I):
            schedule_due = True
            continue
        if previous and previous <= _MONEY and re.fullmatch(
            r"that(?:'s|’s| is) (?:my|our) (?:absolute )?(?:limit|ceiling|maximum)", part, re.I
        ):
            continue
        matching = [f for f in proposed if f.quote in part]
        if model_complete and listing_price(part):
            disputed.add("price_max")
            review = True
            continue
        exact = confirms(part, matching)
        if model_complete and not exact:
            exact = supports(part, matching)
        candidates = matching if exact else covered(part) or matching
        if ((exact or _supported(part, candidates))
                and (not strict or exact or _composed(part, candidates))
                and not (part.endswith(("?", "؟")) and any(f.field in _MONEY for f in candidates))):
            previous = {f.field for f in candidates}
            if conditional:
                disputed.update(previous)
                conditional = False
            else:
                accepted.extend(candidates)
            continue

        review = True
        if dependent(part):
            disputed.update(previous)
            conditional = not previous
        # Do not let a clean clause override another statement about the same field.
        issue = find_issue(part) or pending(part)
        if issue:
            disputed.update(_MONEY if issue.field == "amount_role" else {issue.field})
        disputed.update(f.field for f in matching)
        topics = {k for k, pattern in _TOPICS.items() if re.search(rf"\b(?:{pattern})\b", part, re.I)}
        disputed.update(topics)
        if not topics and _AMOUNT.search(part.casefold().translate(_DIGITS)):
            disputed.update(previous & _MONEY)

    counts = Counter(f.field for f in accepted)
    disputed.update(k for k, n in counts.items() if n > 1)
    for fact in proposed:
        if not any(f.field == fact.field and f.value == fact.value and fact.quote in text
                   and f.explicit_correction == fact.explicit_correction for f in accepted):
            disputed.add(fact.field)
    if disputed & _PAIR or (counts.keys() & _PAIR and not _PAIR <= counts.keys()):
        disputed.update(_PAIR)
    safe = [f for f in accepted if f.field not in disputed]
    return safe, review or schedule_due or bool(disputed) or not safe
