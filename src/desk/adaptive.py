"""Select at most one additional interpretation before committing a buyer turn."""

from desk.calibration import band, confidence
from desk.clarification import _parts
from desk.extract import ReviewRequired
from desk.fields import Fact
from desk.risk import blocked, propose
from desk.route import FIELDS
from desk.semantic import defers
from desk.semantic_ground import _composed, _unaccounted


# A policy threshold for requesting evidence, never a qualification threshold.
SECOND_PASS_BELOW = 0.85


def assess(text: str, history: list[dict], usage: dict, *, step, allow_question: bool):
    facts, incomplete = propose(text, history, usage, reasoning=True, step=step,
                                allow_question=allow_question)
    if step:
        # Joint answers already check all clauses against the delivered question.
        if not incomplete and not usage.get("joint") and _unaccounted(text, facts, adaptive=True):
            usage["grounded"] = False
            raise ReviewRequired("Unverified clarification")
        return facts, incomplete
    if not usage.get("provider_response") or usage.get("step"):
        return facts, incomplete

    group = band(facts, incomplete)
    score = confidence(group)
    usage.update(primary_band=group, primary_confidence=score,
                 primary_fields={f.field: f.value for f in facts if f.field in FIELDS})
    if not incomplete and _unaccounted(text, facts, adaptive=True):
        usage["grounded"] = False
        raise ReviewRequired("Unverified buyer requirement")
    if blocked(text):
        return facts, True

    # A reliable current answer may still need a link to an earlier deferral.
    linked = bool(history) and any(defers(part, f.field)
                                   for part in _parts(history[-1]["text"]) for f in facts)
    if score >= SECOND_PASS_BELOW and not linked:
        return facts, incomplete

    usage["fallback"] = True
    other = {}
    try:
        candidate, unresolved = propose(text, history, other, semantic=True,
                                        allow_question=allow_question)
    finally:
        usage["fallback_tokens"] = other.get("total_tokens")
        totals = usage.get("total_tokens"), other.get("total_tokens")
        usage["total_tokens"] = sum(totals) if None not in totals else None

    if unresolved or not _agrees(facts, candidate):
        return facts, True
    if linked and not other.get("links"):
        return facts, True
    if not other.get("step") and incomplete and not _composed(text, candidate):
        # The secondary prompt cannot dismiss an unaccounted requirement.
        return facts, True
    usage.update(fallback_used=True, grounded=True, links=other.get("links", ()))
    if other.get("step"):
        usage["step"] = other["step"]
    return candidate, False


def _agrees(primary: list[Fact], candidate: list[Fact]) -> bool:
    by_field = {f.field: (f.value, f.explicit_correction) for f in candidate}
    return bool(candidate) and all(by_field.get(f.field) == (f.value, f.explicit_correction)
                                   for f in primary)
