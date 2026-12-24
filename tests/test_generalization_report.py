"""Recompute both public benchmarks without private captures or provider access."""

import json

import pytest

from desk.match import load_units
from desk.route import decide
from evals.capture import prefixes
from evals.dataset import _CHECKS, _check_overlap, load
from evals.dialogue_run import summarize
from evals.generalization_run import (
    DATA, ERRORS, MODEL, NAMES, REPORTS, TRANSFER, common_review, render,
)
from evals.run import ACTIONS, ROOT, digest, versions

ORIGINAL_CODE = "4e3ca31e3bbaa52c485630fd378a2588776aefb5d6f48688f490c54d83595875"
TRANSFER_INITIAL_CODE = "7f70847a45fa6ff073892a2dc9e819a70c8b9ef3c3b5c3492887403421e6f7c9"


@pytest.mark.parametrize("data", [DATA, TRANSFER], ids=["original", "transfer"])
def test_frozen_corpus(data):
    cases, gold = load(data)
    earlier = [ROOT / "evals" / name for name in ("", "challenge", "recovery", "dialogue", "qualification")]
    if data == TRANSFER:
        earlier.append(DATA)
    combined = {case["id"]: case for folder in earlier for case in load(folder)[0]}
    combined.update({case["id"]: case for case in cases})
    assert len(cases) == 60
    assert len(combined) == (660 if data == TRANSFER else 600)
    _check_overlap(combined)
    units = list(load_units(ROOT / "data/units.json").values())
    for label in gold.values():
        if label["action"] not in {"review", "stopped"}:
            assert decide(label["turns"][-1]["fields"], units)["action"] == label["action"]


@pytest.mark.parametrize("data,stem,frozen_code", [
    pytest.param(DATA, "generalization", ORIGINAL_CODE, id="original"),
    pytest.param(TRANSFER, "transfer-initial", TRANSFER_INITIAL_CODE, id="transfer-initial"),
    pytest.param(TRANSFER, "transfer", None, id="transfer"),
])
def test_published_results(data, stem, frozen_code):
    cases, gold = load(data)
    record = json.loads((REPORTS / f"{stem}.json").read_text("utf8"))
    prompt = "prompts/qualify.txt" if data == TRANSFER else "prompts/extract.txt"
    assert record["versions"] == {
        "code": frozen_code or versions()["code"],
        **json.loads((data / "hashes.json").read_text("utf8")),
        prompt: digest(ROOT / prompt),
    }
    assert record["model"] == MODEL
    assert not record.get("excluded") and not record.get("grouped")
    assert record["attempts"] == record["prefixes"] + record["retries"]
    assert record["retries"] >= 0
    results = record["results"]
    assert results.keys() == record["metrics"].keys() == NAMES.keys()
    assert record["common_review"] == common_review(results, gold)

    # Preserve the original opt-out decisions even when the current detector changes.
    requested = {tuple(case["turns"][:i])
                 for case, row in zip(cases, results["live"], strict=True)
                 for i, turn in enumerate(row["turns"], 1) if turn["provider_requested"]}
    assert len(requested) == record["prefixes"]
    if stem == "transfer":
        assert requested == set(prefixes(cases, legacy_stop=False))
    elif stem == "transfer-initial":
        assert record["prefixes"] == 105 and record["attempts"] == 133
    else:
        assert record["prefixes"] == 100 and record["attempts"] == 126
        assert record["metrics"]["live"]["responses"] == 100

    for mode, rows in results.items():
        assert [row["id"] for row in rows] == [case["id"] for case in cases]
        metrics = summarize(cases, gold, rows)
        metrics["grounded"] = sum(t["grounded"] for row in rows for t in row["turns"])
        if mode == "baseline":
            assert metrics["requests"] == 0
            metrics["tokens"] = 0
        assert metrics == record["metrics"][mode]
        for row, live in zip(rows, results["live"], strict=True):
            assert row.keys() == {"id", "action", "turns"}
            assert row["action"] == row["turns"][-1]["action"]
            for turn, reference in zip(row["turns"], live["turns"], strict=True):
                assert turn.keys() == {
                    "action", "fields", "question", "contextual", "clarification", "incomplete",
                    "elapsed_ms", "tokens", "error", "provider_response", "provider_requested", "grounded",
                }
                assert turn["action"] in ACTIONS and turn["error"] in (*ERRORS, "extraction rejected")
                assert turn["question"] is None or turn["question"] in _CHECKS
                assert all(_CHECKS[k](v) for k, v in turn["fields"].items())
                assert turn["action"] == "stopped" or reference["provider_requested"]
                if turn["provider_requested"]:
                    assert reference["provider_requested"]
                    assert turn["tokens"] == reference["tokens"]
                    assert turn["provider_response"] == reference["provider_response"]
                if turn["grounded"]:
                    assert mode == "hybrid" and turn["provider_response"]
    markdown = render(record, data.name)
    if stem == "transfer-initial":
        markdown = markdown.replace("(transfer.json)", "(transfer-initial.json)")
    assert (REPORTS / f"{stem}.md").read_text("utf8") == markdown
