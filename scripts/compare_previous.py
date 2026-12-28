"""Compare the frozen bc17d11 qualification code against the current public predictions."""

import csv
import hashlib
import json
from pathlib import Path

import desk
from evals import fieldwise_run as runner
from evals.compare import _predict_case
from evals.run import digest

PREVIOUS = "4f894e9aedb1a1278444a62ca3e3e592137396939b164b16ee871f6a4533a781"


def compare():
    modules = sorted(Path(desk.__file__).parent.glob("*.py"))
    manifest = "".join(f"{p.name} {digest(p)}\n" for p in modules)
    if hashlib.sha256(manifest.encode()).hexdigest() != PREVIOUS:
        raise SystemExit("Expected src/desk from bc17d11. See evals/README.md for the replay command.")

    dataset = runner.TRANSFER_CHECK
    cases, gold = runner.load(dataset)
    report = json.loads((runner.REPORTS / "transfer_check.json").read_text("utf8"))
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

    with (runner.REPORTS / "transfer_check_actions.csv").open("w", encoding="utf8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["id", "expected", "bc17d11", "current"])
        writer.writerows(rows)


if __name__ == "__main__":
    compare()
