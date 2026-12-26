"""Validate Gemini's interpretation without giving the provider routing authority."""

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from desk.clarification import Issue, _parts
from desk.extract import ReviewRequired
from desk.fields import Fact
from desk.reasoning import _accounted, joint, question
from desk.route import FIELDS
from desk.semantic_ground import verify


class _Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Concern(_Record):
    kind: Literal["deferred", "choice", "partial", "ambiguous", "conditional", "conflict", "unsupported"]
    field: str
    quote: str


class Resolution(_Record):
    field: str
    prior_quote: str


class Proposal(_Record):
    facts: list[Fact] = Field(max_length=9)
    issues: list[Concern] = Field(max_length=9)
    resolutions: list[Resolution] = Field(max_length=9)


def _parse(text, prior, response):
    message = Proposal.model_validate(response)
    fields = {f.field for f in message.facts}
    if (len(fields) != len(message.facts)
            or any(f.quote not in text for f in message.facts)
            or len({r.field for r in message.resolutions}) != len(message.resolutions)):
        raise ValueError("Inconsistent evidence")
    for item in message.issues:
        if (item.field not in (*FIELDS, "visit_preference", "other")
                or not item.quote.strip() or item.quote not in text):
            raise ValueError("Invalid concern")
    for link in message.resolutions:
        if (not prior or link.field not in fields or not link.prior_quote.strip()
                or link.prior_quote not in prior[-1]):
            raise ValueError("Invalid resolution")
    return message


def interpret(text, prior, response, usage, step, allow_question):
    message = _parse(text, prior, response)
    if any(item.kind in {"unsupported", "conditional", "conflict"} or item.field == "other"
           for item in message.issues):
        # A human must settle unsupported requirements. A subsequent model
        # response must never silently discard such a veto.
        raise ReviewRequired("Unsupported buyer requirement")

    facts = message.facts
    usage["links"] = tuple(message.resolutions)
    if step and not message.issues:
        combined = joint(text, step.issue, facts)
        if combined:
            usage.update(grounded=True, joint=True)
            return combined, False
    if allow_question and len(message.issues) == 1:
        concern = message.issues[0]
        prompt = question(text, facts)
        if prompt and concern.kind != "deferred":
            target = prompt.issue.field
            fields = {"installment_max", "cadence"} if target in {"installment_max", "cadence"} else {target}
            if concern.field in fields and concern.quote in prompt.issue.fragment:
                usage.update(grounded=True, step=prompt)
                return prompt.issue.peers, False

    accepted, review = verify(text, facts)
    incomplete = review or bool(message.issues)
    usage["grounded"] = not incomplete
    return accepted, incomplete


# A resolution must identify a whole deferral, not an arbitrary substring.
# Leave numbers, alternatives, conditions and unrelated terms to other checks.
_TOPICS = {
    "price_max": r"budget|total(?: budget)?|price limit|الميزاني[ةه]|ميزانيتي|السعر",
    "down_max": r"deposit|down payment|upfront limit|المقدم|مبلغ المقدم",
    "handover_by": r"handover(?: date)?|delivery date|موعد الاستلام|ميعاد التسليم",
    "wants_visit": r"visit|viewing|tour|المعاين[ةه]|الزيار[ةه]",
    "bedrooms": r"bedroom count|number of bedrooms|عدد (?:الغرف|الأوض|الاوض)",
    "installment_max": r"payment schedule|installment limit|قيمة القسط|نظام التقسيط",
}


def defers(source: str, field: str) -> bool:
    """Recognize the subject of a postponed decision without releasing a hold."""
    topic = _TOPICS.get(field)
    if not topic:
        return False
    value = " ".join(source.casefold().replace("’", "'").split())
    return bool(re.fullmatch(
        rf"(?:(?:i|we)(?: will|'ll| need to| have to) (?:check|confirm|decide on|work out) "
        rf"(?:my |our |the )?(?:{topic})(?: later| tomorrow| tonight)?|"
        rf"(?:my |our |the )?(?:{topic}) (?:is )?(?:still )?(?:undecided|not confirmed|pending)|"
        rf"(?:هأكد|هاكد|هراجع|هحدد|لسه بحسب|لسه هحدد|هنحدد|هشوف) (?:{topic})(?: بكرة| بعدين| بكره)?|"
        rf"(?:{topic}) (?:لسه )?(?:مش محدد|مش مؤكد|لسه مش عارف))", value
    ))


def linked_issue(previous: str, saved: list[Fact], links: tuple[Resolution, ...]) -> Issue | None:
    if len(links) != 1:
        return None
    link, = links
    parts = [p for p in _parts(previous) if p]
    source = link.prior_quote.strip()
    if (parts.count(source) != 1 or any(f.field == link.field for f in saved)
            or not defers(source, link.field)):
        return None
    parts.remove(source)
    if parts and not _accounted(". ".join(parts), saved):
        return None
    if not parts and saved:
        return None
    return Issue(link.field, (), saved, source)
