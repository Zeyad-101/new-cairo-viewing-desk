"""Replay an archived qualification policy on the same captured Gemini replies."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
from unittest.mock import patch

import desk
from evals import fieldwise_run as runner
from evals.compare import _predict_case
from evals.run import digest

PREVIOUS = "4f894e9aedb1a1278444a62ca3e3e592137396939b164b16ee871f6a4533a781"
TRANSFER = "a77501702e6ce80c15ed8f66571d986c2e5527fe03b54547f762753a098c3e50"
EGYPTIAN = "8294ffa5f079f65edbe4cfd28e830aec97867e98f7ce8bc208870780d79cdcf0"
PAYMENT = "b75610ac0bad4ae21989ac1850f5d02e1f01fea681a7bf8977ad5d2c420d4ad6"
MEANING = "897ed80cda1f33d5ab46003a320c8fd405d3f2759bdaabf5b34763b109122990"
INTENT = "678c762a9713106da712f553a13cd86c938ddbec9065f643e1500106ccfdc2ea"
FOLLOWUP = "61cf6be6953bd4d17f74bbc47c8cddf3b51444ac89be351c48575e10ef77be5b"
RECALL = "8220f99312b89e29346e97493a0e4af1236988f743abad92ebc0cd379d169a09"


def compare(*, egyptian=False, payment=False, meaning=False, intent=False, followup=False, recall=False,
            acceptance=False):
    if acceptance:
        revision, expected, dataset = "b1f4a90", RECALL, runner.ACCEPTANCE
    elif recall:
        revision, expected, dataset = "7303b7c", FOLLOWUP, runner.RECALL
    elif followup:
        revision, expected, dataset = "0c2c3dd", INTENT, runner.FOLLOWUP
    elif intent:
        revision, expected, dataset = "9b7b7b5", MEANING, runner.INTENT
    elif meaning:
        revision, expected, dataset = "02b9610", PAYMENT, runner.MEANING
    elif payment:
        revision, expected, dataset = "2d797b7", EGYPTIAN, runner.PAYMENT
    elif egyptian:
        revision, expected, dataset = "c5631a3", TRANSFER, runner.EGYPTIAN
    else:
        revision, expected, dataset = "bc17d11", PREVIOUS, runner.TRANSFER_CHECK
    modules = sorted(Path(desk.__file__).parent.glob("*.py"))
    manifest = "".join(f"{p.name} {digest(p)}\n" for p in modules)
    if hashlib.sha256(manifest.encode()).hexdigest() != expected:
        raise SystemExit(f"Expected src/desk from {revision}. See evals/README.md for the replay command.")

    if meaning or intent or followup or recall or acceptance:
        # Keep intake constant. "desk" points at the verified archive, while
        # "src.desk" resolves to the evaluator checkout's suppression policy.
        from src.desk.store import is_stop_request

        with (patch("evals.capture.is_stop_request", is_stop_request),
              patch("evals.inference.is_stop_request", is_stop_request)):
            return _export(dataset, revision, ("baseline", "live", "phase21"))
    return _export(dataset, revision, ())


def complete_sample(cases, records, report):
    """Pair a quota-limited release only when every eligible turn is present."""
    complete = [c for c in cases if set(runner.capture.prefixes([c], legacy_stop=False)) <= records.keys()]
    keys = set(runner.capture.prefixes(complete, legacy_stop=False))
    if (not keys or len(keys) != report["prefixes"] or len(cases) != report["population"]
            or [c["id"] for c in complete] != [r["id"] for r in report["results"]["hybrid"]]):
        raise SystemExit("The report must cover exactly the complete histories.")
    return complete


def _export(dataset, revision, controls):
    cases, gold = runner.load(dataset)
    report = json.loads((runner.REPORTS / f"{dataset.name}.json").read_text("utf8"))
    if any(digest(dataset / name) != report["versions"][name] for name in ("cases.jsonl", "gold.jsonl")):
        raise SystemExit("The current report uses a different dataset.")
    path = runner.cache_path(cases, report["model"], dataset)
    keys, records = runner.capture.checkpoints(cases, path, legacy_stop=False)
    if dataset == runner.ACCEPTANCE and report["prefixes"] < len(keys):
        cases = complete_sample(cases, records, report)
    elif len(keys) != len(records) or len(keys) != report["prefixes"]:
        raise SystemExit("A complete matching capture is required.")

    results = report["results"]
    rows = []
    turns = []
    for case, current, *other in zip(cases, results["hybrid"], *(results[m] for m in controls), strict=True):
        if case["id"] != current["id"] or any(row["id"] != case["id"] for row in other):
            raise SystemExit("Unpaired predictions.")
        old = _predict_case(case, "hybrid", records, False, reasoning=True, fieldwise=True)
        rows.append([case["id"], gold[case["id"]]["action"], *(row["action"] for row in other),
                     old["action"], current["action"]])
        if dataset in {runner.FOLLOWUP, runner.RECALL, runner.ACCEPTANCE}:
            paired = zip(case["turns"], old["turns"], current["turns"], strict=True)
            for i, (_, before, after) in enumerate(paired, 1):
                turns.append([case["id"], i, before["action"], before["question"], before["clarification"],
                              after["action"], after["question"], after["clarification"]])

    with (runner.REPORTS / f"{dataset.name}_actions.csv").open("w", encoding="utf8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["id", "expected", *controls, revision, "current"])
        writer.writerows(rows)
    if dataset in {runner.FOLLOWUP, runner.RECALL, runner.ACCEPTANCE}:
        with (runner.REPORTS / f"{dataset.name}_turns.csv").open("w", encoding="utf8", newline="") as file:
            writer = csv.writer(file, lineterminator="\n")
            writer.writerow(["id", "turn", "old_action", "old_question", "old_clarification",
                             "current_action", "current_question", "current_clarification"])
            writer.writerows(turns)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    dataset = parser.add_mutually_exclusive_group()
    dataset.add_argument("--egyptian", action="store_true")
    dataset.add_argument("--payment", action="store_true")
    dataset.add_argument("--meaning", action="store_true")
    dataset.add_argument("--intent", action="store_true")
    dataset.add_argument("--followup", action="store_true")
    dataset.add_argument("--recall", action="store_true")
    dataset.add_argument("--acceptance", action="store_true")
    compare(**vars(parser.parse_args()))
