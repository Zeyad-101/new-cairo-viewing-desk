from pathlib import Path

import pytest

from desk.route import decide
from desk.match import load_units


UNITS = list(load_units(Path(__file__).parents[1] / "data/units.json").values())
BUYER = dict(district="fifth_settlement", bedrooms=2, price_max=10_000_000,
             down_max=1_000_000, installment_max=280_000, cadence="quarterly",
             handover_by="2028-12-31", wants_visit=True)


@pytest.mark.parametrize("changes, action", [
    ({}, "ready"),
    ({"wants_visit": False}, "nurture"),
    ({"wants_visit": None}, "ask"),
    ({"district": "unknown"}, "review"),
    ({"installment_max": 250_000}, "no_match"),
    ({"installment_max": 250_000, "wants_visit": False}, "no_match"),
    ({"bedrooms": 0, "wants_visit": None}, "review"),
    ({"stopped": True, "review": True}, "stopped"),
    ({"review": True, "bedrooms": None}, "review"),
])
def test_priorities(changes, action):
    result = decide(BUYER | changes, UNITS)
    assert result["action"] == action
    if action == "ready":
        assert result["matches"] == ["A"]
        assert result["assessments"]["B"]["margin_egp"] == -35_000


def test_missing_fields():
    assert decide({}, UNITS)["missing_field"] == "district"
    for field in ("cadence", "installment_max"):
        result = decide(BUYER | {field: None}, UNITS)
        assert result["missing_field"] == "installment_max"
        assert result["matches"] == []


def test_incomplete_schedule_requires_review():
    assert decide(BUYER, [UNITS[0] | {"fees": 100}])["action"] == "review"
    assert decide(BUYER, [])["action"] == "no_match"
