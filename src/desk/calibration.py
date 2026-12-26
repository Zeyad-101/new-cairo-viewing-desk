"""Estimate primary evidence yield, not the probability of a correct sales route."""

import json
from functools import cache
from pathlib import Path

from desk.fields import Fact
from desk.route import FIELDS


BANDS = ("complete", "partial", "empty")
ARTIFACT = Path(__file__).resolve().parents[2] / "data/calibration.json"


def band(facts: list[Fact], incomplete: bool) -> str:
    """Use only the primary verifier's verdict and the presence of decision facts."""
    if not any(f.field in FIELDS for f in facts):
        return "empty"
    return "partial" if incomplete else "complete"


def target(facts: list[Fact], current: dict, previous: dict) -> bool:
    """Score a nonempty, supported proposal that captures every new or changed label."""
    observed = {}
    for fact in facts:
        if fact.field not in FIELDS:
            continue
        if fact.field in observed or current.get(fact.field) != fact.value:
            return False
        observed[fact.field] = fact.value
    return bool(observed) and all(
        key in observed for key in FIELDS
        if current.get(key) is not None and current[key] != previous.get(key)
    )


@cache
def _estimate(groups: tuple[str, ...]) -> float:
    """Pool historical turn counts with a uniform Beta(1, 1) prior."""
    sources = json.loads(ARTIFACT.read_text("utf8"))["sources"]
    successes = total = 0
    for source in sources.values():
        for group in groups:
            hits, n = source["counts"][group]
            if type(hits) is not int or type(n) is not int or not 0 <= hits <= n:
                raise ValueError("Invalid calibration counts")
            successes += hits
            total += n
    return (successes + 1) / (total + 2)


def confidence(group: str) -> float:
    if group not in BANDS:
        raise ValueError("Unknown evidence band")
    return _estimate((group,))


def base_rate() -> float:
    """Comparison forecast for a predictor without band information."""
    return _estimate(BANDS)
