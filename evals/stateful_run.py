"""Compare conversation state and review recovery using a single Gemini capture."""

import argparse
import json
import os

from desk import extract
from desk.route import FIELDS
from evals import capture
from evals.compare import _predict_case
from evals.dataset import load
from evals.dialogue_run import summarize
from evals.generalization_run import ERRORS, MODEL, REPORTS, clarified, common_review, comparison_table
from evals.run import ROOT, digest, versions
from evals.selective_run import review_outcomes
from evals.semantic_run import PROMPTS, paired_cache

DATA = ROOT / "evals/stateful"
NAMES = {"baseline": "Rules", "live": "Gemini", "phase17": "Phase 17 hybrid",
         "phase20": "Phase 20 hybrid", "hybrid": "Phase 21 hybrid"}


def cache_path(cases):
    return paired_cache(cases, "standard", DATA, REPORTS, digest)


def exits(rows, gold):
    """Count once per conversation even when a later turn reopens review."""
    result = {"correct": 0, "incorrect": 0, "held": 0}
    for row in rows:
        expected = gold[row["id"]]["action"]
        if expected == "stopped" or not any(t["action"] == "review" for t in row["turns"][:-1]):
            continue
        if row["action"] == "review":
            result["held"] += 1
        elif row["action"] == expected:
            result["correct"] += 1
        else:
            result["incorrect"] += 1
    return result


def render(record):
    metrics = record["metrics"]
    size = metrics["hybrid"]
    count = record["prefixes"]
    attempts = record["attempts"]
    lines = [
        "# Conversation state and review recovery", "",
        f"Five policies replayed {size['routes'][1]} synthetic conversations with "
        f"{size['turns']} buyer messages. Rules ran offline. Gemini and all hybrids shared "
        f"one [qualification prompt](../prompts/qualify.txt) capture from {record['model']} "
        f"covering {count} eligible histories in {attempts} attempts, including "
        f"{attempts-count} retries. See the [paired predictions](stateful.json).", "",
        "## Where reviewed conversations ended", "",
        "Each policy has its own set of conversations that entered review before the final turn. "
        "Each counts once, even after several holds. A correct exit matches the expected final "
        "action. An incorrect exit includes leaving a required review. Cases labeled as opt-outs "
        "are excluded here. The last three columns compare final reviews against the same "
        "Phase 20 decisions, including any avoided before a hold began.", "",
        "| Policy | Correct exits | Incorrect exits | Still held | Correctly avoided | "
        "Incorrectly avoided | New reviews |", "|---|---:|---:|---:|---:|---:|---:|",
    ]
    if size["routes"][1] < record["population"]:
        lines[2:2] = [
            f"**Partial sample.** {size['routes'][1]} of {record['population']} frozen conversations "
            "had every eligible history captured before the daily quota stopped collection. "
            "All five policies use those same complete scripts. Capture order can affect the mix "
            "of cases, so the scores apply only to this subset.", "",
        ]
    for mode, title in NAMES.items():
        result = metrics[mode]["exits"]
        control = metrics[mode]["vs_phase20"]
        lines.append(f"| {title} | {result['correct']} | {result['incorrect']} | {result['held']} | "
                     f"{control['avoided_correct']} | {control['avoided_incorrect']} | {control['added']} |")
    lines += ["", "## Comparison with Phase 17", "",
              "The avoided and new review rows below use Phase 17 as the reference. "
              "Required reviews count final actions labeled for a consultant.", ""]
    return "\n".join(lines + comparison_table(record, NAMES, "Phase 17", "selective"))


def write_report(cases, gold, responses, *, population):
    rows = {}
    for mode in NAMES:
        hybrid = mode in {"phase17", "phase20", "hybrid"}
        rows[mode] = [_predict_case(c, "hybrid" if hybrid else mode, responses, False,
                                    reasoning=hybrid, selective=mode == "phase20", stateful=mode == "hybrid")
                      for c in cases]
    controls = {mode: {r["id"]: r["action"] for r in rows[mode]} for mode in ("phase17", "phase20")}
    metrics = {}
    for mode, predictions in rows.items():
        turns = [turn for row in predictions for turn in row["turns"]]
        for turn in turns:
            turn["fields"] = {k: v for k, v in turn["fields"].items() if k in FIELDS}
            if turn["error"] not in ERRORS:
                turn["error"] = "extraction rejected"
        result = summarize(cases, gold, predictions)
        result.update(review_outcomes(predictions, controls["phase17"], gold))
        result.update(exits=exits(predictions, gold),
                      vs_phase20=review_outcomes(predictions, controls["phase20"], gold),
                      grounded=sum(t["grounded"] for t in turns), clarified=clarified(predictions, gold),
                      clarifications=sum(t["clarification"] and t["action"] == "ask" for t in turns),
                      calls=result["requests"])
        metrics[mode] = result
    metrics["baseline"]["tokens"] = 0
    record = {
        "model": MODEL,
        "population": population,
        "versions": {"code": versions()["code"], "prompts/qualify.txt": digest(PROMPTS["standard"]),
                     **{key: digest(DATA / key) for key in ("cases.jsonl", "gold.jsonl")}},
        "prefixes": len(responses),
        "attempts": sum(r["attempts"] for r in responses.values()),
        "metrics": metrics, "common_review": common_review(rows, gold), "results": rows,
    }
    markdown = render(record)
    (REPORTS / "stateful.json").write_text(json.dumps(record, indent=2) + "\n", "utf8")
    (REPORTS / "stateful.md").write_text(markdown, "utf8")
    print(markdown)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    collect = commands.add_parser("capture")
    collect.add_argument("--workers", type=int, default=3, choices=range(1, 9))
    report = commands.add_parser("report")
    report.add_argument("--complete-only", action="store_true",
                        help="Include only conversations with every eligible history captured")
    args = parser.parse_args(argv)
    cases, gold = load(DATA)
    path = cache_path(cases)
    if args.command == "capture":
        if (os.getenv("MODEL_URL") != capture.ENDPOINT or os.getenv("MODEL_ID") != MODEL
                or not os.getenv("MODEL_API_KEY", "").strip()):
            raise SystemExit(f"Configure the Google endpoint, {MODEL} and a key.")
        try:
            capture.collect(cases, path, args.workers, legacy_stop=False, provider=extract._live)
        except capture.CapturePaused as exc:
            raise SystemExit(str(exc)) from None
        except (RuntimeError, UnicodeError):
            raise SystemExit("Capture interrupted. Check configuration and resume.") from None
        return

    keys, responses = capture.checkpoints(cases, path, legacy_stop=False)
    population = len(cases)
    if args.complete_only:
        cases = [case for case in cases if
                 set(capture.prefixes([case], legacy_stop=False)) <= responses.keys()]
        gold = {case["id"]: gold[case["id"]] for case in cases}
        keys = set(capture.prefixes(cases, legacy_stop=False))
        responses = {key: responses[key] for key in keys}
    if not responses or len(keys) != len(responses) or any(
        "group" in r or r["error"] not in ERRORS for r in responses.values()
    ):
        raise SystemExit("Incomplete capture. Resume capture before reporting.")
    write_report(cases, gold, responses, population=population)


if __name__ == "__main__":
    main()
