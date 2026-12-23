"""Check release artifacts without a model key, private capture or network."""

import json

from desk.match import load_units
from desk.route import decide
from evals.capture import prefixes, is_stop_request
from evals.dataset import _similar, _tokens, load
from evals.recovery_run import DATA, REPORTS, ROOT, render, summarize


def test_fresh_recovery_corpus():
    cases, gold = load(DATA)
    previous = [*load()[0], *load(ROOT / "evals/challenge")[0]]
    seen = [_tokens(c["turns"]) for c in previous]
    units = list(load_units(ROOT / "data/units.json").values())
    assert len(cases) == 120
    for case in cases:
        tokens = _tokens(case["turns"])
        assert not any(_similar(tokens, old) for old in seen), case["id"]
        label = gold[case["id"]]
        assert any(map(is_stop_request, case["turns"])) == (label["action"] == "stopped")
        if label["action"] not in {"review", "stopped"}:
            assert decide(label["turns"][-1]["fields"], units)["action"] == label["action"]


def test_recovery_benchmark_is_paired_and_reproducible():
    cases, gold = load(DATA)
    result = json.loads((REPORTS / "recovery.json").read_text("utf8"))
    # Historical Phase 11 release, before contextual replies were introduced.
    assert result["versions"] == {"code": "96fa999194afde48625911b07867fc5539b6ba868bba1c28199d53006d240803",
                                  **json.loads((DATA / "hashes.json").read_text("utf8"))}
    assert result["model"] == "gemini-3.5-flash-lite"
    assert set(result["results"]) == {"baseline", "live", "hybrid"}
    assert result["prefixes"] == len(set(prefixes(cases, legacy_stop=False)))
    assert result["metrics"]["live"]["responses"] > 0
    for mode, rows in result["results"].items():
        assert [row["id"] for row in rows] == [c["id"] for c in cases]
        assert all(row["turns"][-1]["action"] == row["action"] for row in rows)
        assert result["metrics"][mode] == summarize(cases, gold, rows)
    for live, hybrid in zip(result["results"]["live"], result["results"]["hybrid"], strict=True):
        for a, b in zip(live["turns"], hybrid["turns"], strict=True):
            if b["provider_requested"]:
                assert a["provider_requested"]
                assert a["tokens"] == b["tokens"]
                assert a["provider_response"] == b["provider_response"]
    assert (REPORTS / "recovery.md").read_text("utf8") == render(result)
