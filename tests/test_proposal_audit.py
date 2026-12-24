import json
from collections import Counter

import pytest

from scripts.proposal_audit import audit, render
from evals.generalization_run import FIELDS, REPORTS, TRANSFER, capture, load


def test_reported_profile_matches_on_new_or_changed_values():
    cases, gold = load(TRANSFER)
    results = json.loads((REPORTS / "transfer.json").read_text("utf8"))["results"]
    hits = Counter()
    total = 0
    for index, case in enumerate(cases):
        previous = {}
        for i, _ in enumerate(capture.prefixes([case], legacy_stop=False)):
            current = gold[case["id"]]["turns"][i]["fields"]
            for field in FIELDS:
                if field in current and current[field] != previous.get(field):
                    total += 1
                    for mode, rows in results.items():
                        fields = rows[index]["turns"][i]["fields"]
                        hits[mode] += fields.get(field) == current[field]
            previous = current
    assert total == 338
    assert hits == {"baseline": 65, "live": 16, "phase13": 156, "hybrid": 149}


def test_audit_counts_changes_and_checks_typed_quotes():
    cases = [{"id": "example", "turns": ["private 2 bedrooms", "3 bedrooms, no visit, 9m"]}]
    gold = {"example": {"turns": [{"fields": {"bedrooms": 2, "district": "fifth_settlement"}},
                                  {"fields": {"bedrooms": 3, "district": "fifth_settlement",
                                              "wants_visit": False}}]}}
    replies = {
        ("private 2 bedrooms",): {"proposal": {"facts": [
            {"field": "bedrooms", "quote": "2 bedrooms", "value": 2},
            {"field": "district", "quote": "not present", "value": "fifth_settlement"},
        ]}},
        tuple(cases[0]["turns"]): {"proposal": {"facts": [
            {"field": "price_max", "quote": "9m", "value": 9000000},
            {"field": "bedrooms", "quote": "3 bedrooms", "value": 2},
            {"field": "wants_visit", "quote": "no visit", "value": 0},
            {"field": "visit_preference", "quote": "no visit", "value": "saturday"},
        ]}},
    }
    result = audit(cases, gold, replies)
    assert sum(result.values(), Counter())["changed"] == 4
    assert sum(result.values(), Counter())["matched"] == 1
    assert sum(result.values(), Counter())["proposed"] == 3
    assert result["bedrooms"]["wrong"] == result["price_max"]["extra"] == 1
    assert "private" not in render(result, 2)
    with pytest.raises(ValueError, match="Incomplete"):
        audit(cases, gold, {})
