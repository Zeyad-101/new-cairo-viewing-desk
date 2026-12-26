"""Run one extraction mode, preserve raw decisions and compare compatible runs."""

import argparse
import hashlib
import json
import os
import platform
from datetime import UTC, datetime
from pathlib import Path

from evals.dataset import load
from evals.inference import predict
from evals.metrics import score

ROOT = Path(__file__).resolve().parents[1]
MODES = ("baseline", "live")
ACTIONS = ("ready", "ask", "review", "no_match", "nurture", "stopped")
LANGUAGES = {"ar": "Egyptian Arabic", "en": "English", "mixed": "Mixed"}


def digest(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def versions():
    paths = sorted([*(ROOT / "src/desk").glob("*.py"), *(ROOT / "evals").glob("*.py"),
                    ROOT / "data/units.json", ROOT / "data/calibration.json", ROOT / "prompts/extract.txt",
                    ROOT / "prompts/qualify.txt", ROOT / "prompts/semantic.txt", ROOT / "uv.lock"])
    fingerprint = "".join(f"{path.relative_to(ROOT).as_posix()} {digest(path)}\n" for path in paths)
    return {"code": hashlib.sha256(fingerprint.encode()).hexdigest(),
            **json.loads((ROOT / "evals/hashes.json").read_text("utf8"))}


def gate(counts, target):
    hits, n = counts
    if not n:
        return "Unverified"
    return "Pass" if 100 * hits >= target * n else "Fail"


def ratio(counts):
    hits, n = counts
    return f"{hits}/{n} ({hits / n:.1%})" if n else "0/0 (unscored)"


def section(mode, result):
    pairs, routes = result["pairs"], result["routes"]
    lines = [f"## {'Rules baseline' if mode == 'baseline' else 'Live model'}", "",
             "| Measure | Correct | Target | Result |", "|---|---:|---:|---|",
             f"| Installment and cadence | {ratio(pairs)} | 95% | {gate(pairs, 95)} |",
             f"| Final action | {ratio(routes)} | 90% | {gate(routes, 90)} |", "",
             f"Across {result['turns']} turns, median decision time was {result['median']:.3f} ms "
             f"and nearest-rank p95 was {result['p95']:.3f} ms. "
             f"Timeouts occurred on {result['timeouts']} turns.", ""]
    if mode == "live":
        responses, requests = result["responses"], result["requests"]
        coverage = "Partial" if responses < requests else "Complete"
        lines[2:2] = [f"**{coverage} provider coverage.** The model returned a completion on "
                      f"{responses} of {requests} requested turns. Scores include failed attempts "
                      "and local opt-out decisions.", ""]
        usage = result["tokens"]
        lines += [f"Total tokens were {usage}." if usage is not None else "Token usage was incomplete.",
                  "Cost is unverified without dated provider rates and complete usage.", ""]
    lines += ["### Field agreement", "", "| Field | Exact on known values | Extra predictions / absent labels |",
              "|---|---:|---:|"]
    for field, counts in result["fields"].items():
        lines.append(f"| {field} | {ratio(counts)} | {result['invented'][field]}/{result['turns'] - counts[1]} |")
    lines += ["", "### Final actions by language", "",
              "Rows give the expected action. Columns give the predicted action.", ""]
    for language, table in result["confusion"].items():
        columns = (*ACTIONS, "abstain")
        lines += [f"#### {LANGUAGES[language]}", "", "| Expected | " + " | ".join(columns) + " |",
                  "|---|" + "---:|" * len(columns)]
        for action in ACTIONS:
            lines.append(f"| {action} | " + " | ".join(str(table[action][col]) for col in columns) + " |")
        lines.append("")
    lines += [f"### Disagreements and processing errors ({len(result['failures'])} conversations)", "",
              "T1 means the first buyer turn. An arrow shows an incorrect final action. "
              "A field name marks a missing or incorrect value. Extra means the buyer gave no definite value. "
              "An extraction rejection can still lead to the correct human review decision.", ""]
    for cid, issues in result["failures"].items():
        lines.append(f"- **{cid}** — " + " · ".join(issues))
    return lines + ["", f"[Predictions and run metadata]({mode}.json)", ""]


def evaluate(mode, directory):
    if mode not in MODES:
        raise ValueError("Unsupported evaluation mode")
    if mode == "live" and not all(os.getenv(k, "").strip() for k in ("MODEL_ID", "MODEL_URL", "MODEL_API_KEY")):
        print("Live evaluation unverified. Configure MODEL_URL, MODEL_ID and MODEL_API_KEY to opt in.")
        return 2

    cases, gold = load()
    version = versions()
    record = {"mode": mode, "versions": version, "python": platform.python_version(),
              "model": os.getenv("MODEL_ID") if mode == "live" else None,
              "started": datetime.now(UTC).isoformat(),
              "predictions": [{"id": case["id"], **predict(case["turns"], mode)} for case in cases]}
    current = score(cases, gold, record["predictions"])
    record["verified"] = mode == "baseline" or current["responses"] > 0
    directory.mkdir(exist_ok=True, parents=True)
    (directory / f"{mode}.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", "utf8")
    results = {mode: current} if record["verified"] else {}
    other = "baseline" if mode == "live" else "live"
    path = directory / f"{other}.json"
    if path.exists():
        previous = json.loads(path.read_text("utf8"))
        if previous["versions"] == version and previous["mode"] == other and previous.get("verified"):
            results[other] = score(cases, gold, previous["predictions"])

    lines = ["# New Cairo buyer qualification", "",
             f"The frozen set contains {len(cases)} synthetic conversations. Each starts with an empty profile. "
             "The baseline uses regular expressions and aliases. Both modes use the same inventory and routing rules.", "",
             "Each language group has 40 conversations with the same mix of decisions. "
             "The examples were written around the desk’s supported vocabulary and checked against its evidence rules. "
             "This tests behavior on controlled inputs. Accuracy on real buyer traffic remains unknown. "
             "See the [dataset notes](../evals/README.md) for labeling decisions and limitations.", ""]
    if "live" not in results:
        lines += ["**Live performance is unverified.** No comparable provider run is available. "
                  "Replay examples are excluded.", ""]
    lines += ["Each turn is scored against the cumulative buyer profile. The installment amount and frequency "
              "must both match on turns where both are known. Missing predictions count as errors. "
              "Only the last decision counts toward routing accuracy.", "",
              "Timing starts when the evaluation process receives a turn and ends at its routing decision. "
              "It excludes the browser, n8n, queue and database. The baseline uses no paid model calls.", "",
              "Release requires zero [invented listing prices](../tests/test_corpus.py), "
              "[duplicate reservations](../tests/test_reservations.py) and [messages after opt-out](../tests/test_stops.py). "
              "These checks run separately. The field tables measure buyer limits.", ""]
    for name in MODES:
        if name in results:
            lines.extend(section(name, results[name]))
    lines += ["## Reproduce", "", "Run from the repository root with uv. Live evaluation sends synthetic "
              "messages to the configured provider and may incur charges.", "", "```powershell",
              "uv run --locked python -m evals.run --mode baseline",
              "uv run --locked --env-file .env python -m evals.run --mode live", "```", "",
              "The [file hashes](../evals/hashes.json) identify the reviewed messages and expected answers. "
              "The report compares runs only when the data, source, inventory, prompt and lockfile hashes agree."]
    (directory / "evaluation.md").write_text("\n".join(lines) + "\n", encoding="utf8")
    if not record["verified"]:
        print("Live performance unverified. No model responses received. See live.json for failures.")
        return 2
    print(f"{mode} | pairs {ratio(current['pairs'])} | actions {ratio(current['routes'])}")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=MODES, required=True)
    raise SystemExit(evaluate(parser.parse_args().mode, ROOT / "reports"))
