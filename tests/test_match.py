import json
from pathlib import Path

import pytest

from desk.match import assess, load_units, margin


PROFILE = {
    "district": "fifth_settlement",
    "bedrooms": 2,
    "price_max": 10_000_000,
    "down_max": 1_000_000,
    "installment_max": 280_000,
    "cadence": "quarterly",
    "handover_by": "2028-12-31",
}


@pytest.fixture
def units():
    return load_units(Path(__file__).parents[1] / "data/units.json")


def test_quarterly_limits():
    assert margin(9_800_000, 980_000, 32, 280_000) == 4375
    assert margin(9_800_000, 980_000, 28, 280_000) == -35000


@pytest.mark.parametrize("args", [
    (-1, 0, 1, 1), (1, -1, 1, 1), (1, 0, 0, 1), (1, 0, -1, 1),
    (1, 0, 1, -1), (1, 2, 1, 1), (3, 0, 2, 1),
    (1, False, 1, 1), (1, 0, 1.0, 1), (1, 0, 1, "1"),
])
def test_invalid_or_indivisible_terms(args):
    with pytest.raises(ValueError):
        margin(*args)


def test_seed_decisions(units):
    decisions = {key: assess(PROFILE, unit) for key, unit in units.items()}
    assert decisions["A"] == {"status": "fit", "margin_egp": 4375, "reasons": []}
    assert decisions["B"] == {
        "status": "no_match", "margin_egp": -35000, "reasons": ["installment"]
    }
    for key, reason in [("C", "unavailable"), ("D", "handover"), ("E", "bedrooms")]:
        assert decisions[key]["status"] == "no_match"
        assert reason in decisions[key]["reasons"]


@pytest.mark.parametrize("bad_id", ["A", "", None])
def test_reject_duplicate_or_invalid_ids(tmp_path, units, bad_id):
    path = tmp_path / "inventory.json"
    path.write_text(json.dumps([units["A"], dict(units["B"], unit_id=bad_id)]))
    with pytest.raises(ValueError):
        load_units(path)


def test_exact_limits_and_one_pound_short(units):
    profile = dict(PROFILE, price_max=9_800_000, down_max=980_000, installment_max=275_625)
    assert assess(profile, units["A"]) == {"status": "fit", "margin_egp": 0, "reasons": []}
    profile["installment_max"] -= 1
    assert assess(profile, units["A"]) == {
        "status": "no_match", "margin_egp": -1, "reasons": ["installment"]
    }


def test_all_violations(units):
    profile = dict(PROFILE, price_max=9_799_999, down_max=979_999, bedrooms=3,
                   district="other", handover_by="2028-12-30")
    decision = assess(profile, dict(units["B"], available=False))
    assert set(decision["reasons"]) == {
        "unavailable", "district", "bedrooms", "price", "down", "handover", "installment"
    }
    assert decision["margin_egp"] == -35000


def test_no_cadence_conversion(units):
    monthly = dict(PROFILE, cadence="monthly")
    assert assess(monthly, units["A"]) == {
        "status": "no_match", "margin_egp": None, "reasons": ["cadence"]
    }
    assert assess(monthly, dict(units["A"], cadence="monthly"))["status"] == "fit"


@pytest.mark.parametrize("change", [
    {"fees": 1}, {"fees": False}, {"balloon": 1}, {"schedule": "stepped"},
    {"periods": 0}, {"periods": 32.0}, {"price": 9_800_001}, {"down": -1},
    {"available": 1}, {"handover": "20281231"}, {"cadence": "weekly"},
])
def test_review_unsupported_unit(units, change):
    result = assess(PROFILE, units["A"] | change)
    assert result["status"] == "review"
    assert result["reasons"]
    assert result["margin_egp"] is None


def test_incomplete_inputs_require_review(units):
    for record in (PROFILE, units["A"]):
        for key in record:
            partial = record.copy()
            del partial[key]
            if record is PROFILE:
                result = assess(partial, units["A"])
            else:
                result = assess(PROFILE, partial)
            assert result["status"] == "review", key


@pytest.mark.parametrize("change", [
    {"price_max": 10_000_000.0}, {"down_max": -1}, {"installment_max": True},
    {"handover_by": "2028-02-30"}, {"district": " "}, {"bedrooms": 2.0},
])
def test_review_invalid_profile(units, change):
    assert assess(PROFILE | change, units["A"])["status"] == "review"


def test_review_keeps_known_violations(units):
    result = assess(PROFILE, dict(units["A"], fees=500, available=False, bedrooms=3))
    assert result["status"] == "review"
    assert {"fees", "unavailable", "bedrooms"} <= set(result["reasons"])


def test_invalid_date_keeps_known_payment_violation(units):
    result = assess(PROFILE, dict(units["B"], handover=None))
    assert result["status"] == "review"
    assert {"handover", "installment"} <= set(result["reasons"])


@pytest.mark.parametrize("limits", [{}, {"installment_max": -1}])
@pytest.mark.parametrize("terms", [{"down": 9_800_001}, {"price": 9_800_001}])
def test_invalid_limit_does_not_hide_invalid_unit_terms(units, limits, terms):
    profile = PROFILE.copy()
    del profile["installment_max"]
    result = assess(profile | limits, units["A"] | terms)
    assert result["status"] == "review"
    assert result["margin_egp"] is None
    assert {"installment_max", "payment_terms"} <= set(result["reasons"])
