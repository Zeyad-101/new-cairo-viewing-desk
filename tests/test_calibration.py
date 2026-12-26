"""Verify the historical calibration artifact without private provider replies."""

import json

import pytest

from desk.fields import Fact
from evals.run import ROOT, digest


PRICE = Fact(field="price_max", value=9000000, quote="9m")
VISIT = Fact(field="wants_visit", value=False, quote="not now")
PREFERENCE = Fact(field="visit_preference", value="saturday", quote="Saturday")


def test_predictors_use_only_verified_decision_fields():
    from desk.calibration import band

    assert band([], True) == band([PREFERENCE], False) == "empty"
    assert band([VISIT], True) == "partial"
    assert band([VISIT], False) == "complete"


def test_yield_counts_all_new_fields_and_rejects_extras():
    from desk.calibration import target

    current = {"price_max": PRICE.value, "wants_visit": False}
    assert target([PRICE, VISIT, PREFERENCE], current, {})
    assert target([VISIT], current, {"price_max": PRICE.value, "wants_visit": True})
    assert not target([VISIT], current, {"price_max": 10000000})
    assert not target([PRICE], current, {"wants_visit": None})
    assert not target([PREFERENCE], {}, {})
    assert not target([PRICE, VISIT], {"price_max": PRICE.value}, {})
    assert not target([PRICE, PRICE], {"price_max": PRICE.value}, {})


def test_cohort_uses_only_primary_provider_replies():
    from evals.calibrate import measure

    cases = [{"id": "sample", "turns": ["Hello", "Budget 9m", "STOP"]}]
    labels = {"sample": {"turns": [
        {"fields": {}}, {"fields": {"price_max": PRICE.value}}, {"fields": {}}
    ]}}
    records = {("Hello", "Budget 9m"): {
        "error": None, "elapsed_ms": 1, "tokens": 10,
        "proposal": {"facts": [PRICE.model_dump()], "unresolved": False},
    }}
    assert measure(cases, labels, records) == {
        "complete": [1, 1], "partial": [0, 0], "empty": [0, 0]
    }


def test_published_counts_and_laplace_smoothing():
    from desk.calibration import base_rate, confidence
    from evals.generalization_run import MODEL

    data = json.loads((ROOT / "data/calibration.json").read_text("utf8"))
    assert data["model"] == MODEL
    assert data["prompt"] == digest(ROOT / "prompts/qualify.txt")
    assert set(data["sources"]) == {"clarification", "reasoning", "semantic"}
    totals = {group: [0, 0] for group in ("complete", "partial", "empty")}
    for name, source in data["sources"].items():
        path = ROOT / "evals" / name
        assert source["inputs"] == {f: digest(path / f) for f in ("cases.jsonl", "gold.jsonl")}
        assert set(source["counts"]) == set(totals)
        assert 0 < sum(pair[1] for pair in source["counts"].values()) <= source["histories"]
        for group, (hits, n) in source["counts"].items():
            assert 0 <= hits <= n
            totals[group][0] += hits
            totals[group][1] += n
    for group, (hits, n) in totals.items():
        assert confidence(group) == (hits + 1) / (n + 2)
    hits, n = map(sum, zip(*totals.values()))
    assert base_rate() == (hits + 1) / (n + 2)
    with pytest.raises(ValueError):
        confidence("unknown")
