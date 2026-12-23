import json
from pathlib import Path

from desk.match import load_units
from desk.route import decide
from desk.store import is_stop_request
from evals.capture import DATA, prefixes
from evals.dataset import load, _similar, _tokens


def test_payment_diagnostic_excludes_carried_values_and_ambiguous_proposals():
    from evals.challenge_report import payment_diagnostic

    rows = [{"id": "a", "turns": ["90k monthly", "hello"]}]
    label = {"fields": {"installment_max": 90000, "cadence": "monthly"},
             "evidence": {"installment_max": "90k", "cadence": "monthly"}}
    labels = {"a": {"turns": [label, label]}}
    facts = [{"field": k, "value": v} for k, v in label["fields"].items()]
    replies = {("90k monthly",): {"proposal": {"facts": facts}}}
    assert payment_diagnostic(rows, labels, replies) == {"a/1": True}
    facts.append(facts[0])
    assert payment_diagnostic(rows, labels, replies) == {"a/1": False}


def test_independent_challenge():
    cases, gold = load(DATA)
    previous, _ = load()
    assert len(cases) == 120
    old = [_tokens(c["turns"]) for c in previous]
    units = list(load_units(Path("data/units.json")).values())
    for c in cases:
        target = gold[c["id"]]
        assert not any(_similar(_tokens(c["turns"]), tokens) for tokens in old), c["id"]
        if target["action"] not in ("review", "stopped"):
            assert decide(target["turns"][-1]["fields"], units)["action"] == target["action"], c["id"]


def test_updated_opt_out_policy_only_changes_missed_stops():
    cases, gold = load(DATA)
    for c in cases:
        for i, text in enumerate(c["turns"], 1):
            expected = gold[c["id"]]["action"] == "stopped" and i == len(c["turns"])
            assert is_stop_request(text) == expected
            if not expected:
                assert not is_stop_request(text, legacy=True)


def test_published_comparison_matches_records():
    from evals.challenge_report import render, fingerprint

    cases, gold = load(DATA)
    record = json.loads(Path("reports/challenge.json").read_text("utf8"))
    # Historical Phase 10 predictions came from commit 74f68ab. Verify its code
    # digest and the frozen files without relabelling it as a current run.
    assert record["version"] == fingerprint() | {
        "code": "19549edbc0aec96a35046249dfeb492b85465bfd2414fba907c819985e962bd4"
    }
    assert set(record["results"]) == {"baseline", "live", "hybrid"}
    for mode, rows in record["results"].items():
        assert [r["id"] for r in rows] == [c["id"] for c in cases]
        stopped = [r for r in rows if gold[r["id"]]["action"] == "stopped"]
        hits = sum(r["action"] == gold[r["id"]]["action"] for r in rows)
        requests = sum(t["provider_requested"] for r in rows for t in r["turns"])
        assert record["updated"][mode] == {
            "routes": [hits + sum(r["action"] != "stopped" for r in stopped), len(cases)],
            "stops": len(stopped),
            "requests": requests - sum(r["turns"][-1]["provider_requested"] for r in stopped),
        }
    live = [t for r in record["results"]["live"] for t in r["turns"]]
    hybrid = [t for r in record["results"]["hybrid"] for t in r["turns"]]
    assert sum(t["provider_requested"] for t in live) == len(list(prefixes(cases)))
    assert 0 < sum(t["provider_requested"] for t in hybrid) < len(list(prefixes(cases)))
    for left, right in zip(live, hybrid, strict=True):
        if right["provider_requested"]:
            assert left["provider_requested"] and left["tokens"] == right["tokens"]
            assert left["provider_response"] == right["provider_response"]
    assert Path("reports/challenge.md").read_text("utf8") == render(cases, gold, record)
