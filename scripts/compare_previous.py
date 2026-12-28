"""Replay an archived qualification policy on the same captured Gemini replies."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

import desk
from evals import fieldwise_run as runner
from evals.compare import _predict_case
from evals.run import digest

PREVIOUS = "4f894e9aedb1a1278444a62ca3e3e592137396939b164b16ee871f6a4533a781"
TRANSFER = "a77501702e6ce80c15ed8f66571d986c2e5527fe03b54547f762753a098c3e50"
EGYPTIAN = "8294ffa5f079f65edbe4cfd28e830aec97867e98f7ce8bc208870780d79cdcf0"


def compare(*, egyptian=False, payment=False):
    if payment:
        revision, expected, dataset = "2d797b7", EGYPTIAN, runner.PAYMENT
    elif egyptian:
        revision, expected, dataset = "c5631a3", TRANSFER, runner.EGYPTIAN
    else:
        revision, expected, dataset = "bc17d11", PREVIOUS, runner.TRANSFER_CHECK
    modules = sorted(Path(desk.__file__).parent.glob("*.py"))
    manifest = "".join(f"{p.name} {digest(p)}\n" for p in modules)
    if hashlib.sha256(manifest.encode()).hexdigest() != expected:
        raise SystemExit(f"Expected src/desk from {revision}. See evals/README.md for the replay command.")

    cases, gold = runner.load(dataset)
    report = json.loads((runner.REPORTS / f"{dataset.name}.json").read_text("utf8"))
    if any(digest(dataset / name) != report["versions"][name] for name in ("cases.jsonl", "gold.jsonl")):
        raise SystemExit("The current report uses a different dataset.")
    path = runner.cache_path(cases, report["model"], dataset)
    keys, records = runner.capture.checkpoints(cases, path, legacy_stop=False)
    if len(keys) != len(records) or len(keys) != report["prefixes"]:
        raise SystemExit("A complete matching capture is required.")

    rows = []
    for case, current in zip(cases, report["results"]["hybrid"], strict=True):
        if case["id"] != current["id"]:
            raise SystemExit("Unpaired predictions.")
        old = _predict_case(case, "hybrid", records, False, reasoning=True, fieldwise=True)
        rows.append([case["id"], gold[case["id"]]["action"], old["action"], current["action"]])

    with (runner.REPORTS / f"{dataset.name}_actions.csv").open("w", encoding="utf8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["id", "expected", revision, "current"])
        writer.writerows(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    dataset = parser.add_mutually_exclusive_group()
    dataset.add_argument("--egyptian", action="store_true")
    dataset.add_argument("--payment", action="store_true")
    compare(**vars(parser.parse_args()))
