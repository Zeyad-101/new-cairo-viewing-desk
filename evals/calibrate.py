"""Fit primary extraction confidence on the three pre-adaptive corpora offline.

Replay the Phase 17 policy to observe verified proposals before profile merging.
Exclude local replies, unanswered provider calls, targeted responses and turns
that generate a clarification. No model responses or buyer text are exported.
"""

import json
from unittest.mock import patch

from desk.calibration import ARTIFACT, BANDS, band, target
from desk.risk import propose
from evals import capture, generalization_run, semantic_run
from evals.compare import _predict_case
from evals.dataset import load
from evals.generalization_run import CLARIFICATION, MODEL, REASONING, TRANSFER_PROMPT
from evals.run import digest


def measure(cases, gold, records):
    counts = {group: [0, 0] for group in BANDS}

    def collect(text, history, usage, **kwargs):
        facts, incomplete = propose(text, history, usage, **kwargs)
        if usage.get("provider_response") and not kwargs.get("step") and not usage.get("step"):
            i = len(history)
            previous = labels[i - 1]["fields"] if i else {}
            outcome = target(facts, labels[i]["fields"], previous)
            pair = counts[band(facts, incomplete)]
            pair[0] += int(outcome)
            pair[1] += 1
        return facts, incomplete

    with patch("desk.risk.propose", collect):
        for case in cases:
            labels = gold[case["id"]]["turns"]
            _predict_case(case, "hybrid", records, False, reasoning=True)
    return counts


def fit():
    sources = {}
    for root in (CLARIFICATION, REASONING, semantic_run.DATA):
        cases, gold = load(root)
        if root == semantic_run.DATA:
            path = semantic_run.cache_path(cases, "standard")
        else:
            path = generalization_run.cache_path(MODEL, clarification=root == CLARIFICATION,
                                                 reasoning=root == REASONING)
        keys, records = capture.checkpoints(cases, path, legacy_stop=False)
        if len(records) != len(keys):
            raise SystemExit(f"Missing or incomplete historical capture for {root.name}")
        sources[root.name] = {
            "inputs": {name: digest(root / name) for name in ("cases.jsonl", "gold.jsonl")},
            "histories": len(records),
            "counts": measure(cases, gold, records),
        }
    return {"model": MODEL, "prompt": digest(TRANSFER_PROMPT), "sources": sources}


if __name__ == "__main__":
    ARTIFACT.write_text(json.dumps(fit(), indent=2) + "\n", encoding="utf8")
