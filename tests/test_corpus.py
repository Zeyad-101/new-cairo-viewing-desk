"""Guard the reviewed fixtures and the boundary between buyer facts and inventory."""

import json
from pathlib import Path

from desk.fields import Fact, validate_facts
from desk.match import load_units
from desk.queries import _units
from desk.route import decide
from desk.store import is_stop_request
from evals.dataset import load
from evals.inference import predict
from evals.metrics import score
from evals.run import gate, section, versions

INVENTORY = Path(__file__).parents[1] / "data/units.json"


def test_frozen_labels_have_supporting_evidence_and_consistent_decisions():
    cases, gold = load()
    units = list(load_units(INVENTORY).values())
    assert len(cases) == 120
    for case in cases:
        cid = case["id"]
        target = gold[cid]
        previous = {}
        for text, turn in zip(case["turns"], target["turns"], strict=True):
            facts = []
            for field, quote in turn["evidence"].items():
                value = turn["fields"][field]
                if field not in previous or value != previous[field]:
                    facts.append(Fact(field=field, value=value, quote=quote,
                                      explicit_correction=field in previous))
                    previous[field] = value
            validate_facts(text, facts)
            assert previous == {k: v for k, v in turn["fields"].items() if v is not None}, cid
        assert any(map(is_stop_request, case["turns"])) == (target["action"] == "stopped"), cid
        if target["action"] not in {"stopped", "review"}:
            assert decide(previous, units)["action"] == target["action"], cid


def test_listing_prices_always_come_from_inventory():
    _, gold = load()
    expected = {uid: unit["price"] for uid, unit in load_units(INVENTORY).items()}
    for label in gold.values():
        for turn in label["turns"]:
            facts = {key: {"value": value} for key, value in turn["fields"].items() if value is not None}
            shown = _units(facts)
            assert {item["unit_id"]: item["price"] for item in shown} == expected


def test_published_baseline_reproduces_without_gold_input():
    cases, gold = load()
    root = INVENTORY.parents[1] / "reports"
    saved = json.loads((root / "baseline.json").read_text("utf8"))
    rows = saved["predictions"]
    assert saved["mode"] == "baseline"
    assert saved["versions"] == versions()
    observed = score(cases, gold, rows)
    assert gate(observed["pairs"], 95) == "Pass"
    assert gate(observed["routes"], 90) == "Pass"
    assert not observed["invented"]["price_max"]
    for case, row in zip(cases, rows, strict=True):
        result = predict(case["turns"], "baseline")
        assert row["id"] == case["id"]
        assert result["action"] == row["action"]
        for new, old in zip(result["turns"], row["turns"], strict=True):
            assert new | {"elapsed_ms": old["elapsed_ms"]} == old
    report = (root / "evaluation.md").read_text("utf8")
    assert "supported vocabulary" in report
    assert "\n".join(section("baseline", observed)) in report
