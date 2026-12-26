"""Compare two Gemini prompts on identical, independently captured histories."""

import argparse
import hashlib
import json
import os
from functools import partial

from desk import extract
from desk.route import FIELDS
from evals import capture
from evals.compare import _predict_case
from evals.dataset import load
from evals.dialogue_run import summarize
from evals.generalization_run import ERRORS, MODEL, REPORTS, clarified, common_review, comparison_table
from evals.run import ROOT, digest, versions

DATA = ROOT / "evals/semantic"
PROMPTS = {"standard": ROOT / "prompts/qualify.txt", "semantic": ROOT / "prompts/semantic.txt"}
NAMES = {"baseline": "Rules", "live": "Gemini", "phase17": "Phase 17 hybrid", "hybrid": "Phase 18 hybrid"}


def cache_path(cases, name):
    return paired_cache(cases, name, DATA, REPORTS, digest)


def paired_cache(cases, name, data, reports, checksum):
    parts = [MODEL, capture.ENDPOINT, name, checksum(PROMPTS[name]), checksum(data / "cases.jsonl"),
             list(capture.prefixes(cases, legacy_stop=False))]
    key = hashlib.sha256(json.dumps(parts).encode()).hexdigest()
    return reports / ".captures" / data.name / name / (key + ".jsonl")


def render(record):
    size = record["metrics"]["live"]
    count = record["prefixes"]
    lines = [
        "# Semantic benchmark", "",
        f"All four policies replayed {size['routes'][1]} synthetic conversations with "
        f"{size['turns']} fixed buyer turns. Rules ran offline. Strict Gemini and Phase 17 shared "
        "responses from the qualification prompt. Phase 18 used an independent capture with the "
        "semantic prompt. The comparison measures both prompt and policy changes. "
        "See the [paired predictions](semantic.json).", "",
        f"Each prompt ran on the same {count} distinct eligible histories using {record['model']}. "
        "The table below counts all capture attempts. The pipeline metrics count only the "
        "histories each policy requested during replay.", "",
        "| Prompt | Attempts | Retries |", "|---|---:|---:|",
    ]
    for key, prompt in PROMPTS.items():
        attempts = record["attempts"][key]
        lines.append(f"| [{key}](../prompts/{prompt.name}) | {attempts} | {attempts - count} |")
    return "\n".join(lines + [""] + comparison_table(record, NAMES, "Phase 17", "semantic"))


def write_report(cases, gold, captures):
    rows = {}
    metrics = {}
    for mode in NAMES:
        semantic = mode == "hybrid"
        hybrid = semantic or mode == "phase17"
        responses = captures["semantic" if semantic else "standard"]
        predictions = [_predict_case(c, "hybrid" if hybrid else mode, responses, False,
                                     reasoning=hybrid, semantic=semantic) for c in cases]
        rows[mode] = predictions
        grounded = 0
        for row in predictions:
            for turn in row["turns"]:
                grounded += turn["grounded"]
                turn["fields"] = {k: v for k, v in turn["fields"].items() if k in FIELDS}
                if turn["error"] not in ERRORS:
                    turn["error"] = "extraction rejected"
        metrics[mode] = summarize(cases, gold, predictions) | {
            "grounded": grounded, "clarified": clarified(predictions, gold)}
    metrics["baseline"]["tokens"] = 0
    record = {
        "model": MODEL,
        "versions": {"code": versions()["code"],
                     **{key: digest(DATA / key) for key in ("cases.jsonl", "gold.jsonl")},
                     **{f"prompts/{path.name}": digest(path) for path in PROMPTS.values()}},
        "prefixes": len(captures["standard"]),
        "attempts": {k: sum(r["attempts"] for r in data.values()) for k, data in captures.items()},
        "metrics": metrics,
        "common_review": common_review(rows, gold),
        "results": rows,
    }
    markdown = render(record)
    (REPORTS / "semantic.json").write_text(json.dumps(record, indent=2) + "\n", "utf8")
    (REPORTS / "semantic.md").write_text(markdown, "utf8")
    print(markdown)


def paired_command(argv, description, dataset, path, report):
    parser = argparse.ArgumentParser(description=description)
    commands = parser.add_subparsers(dest="command", required=True)
    collect = commands.add_parser("capture")
    collect.add_argument("--workers", type=int, default=3, choices=range(1, 9))
    collect.add_argument("--prompt", choices=PROMPTS, help="Collect only one prompt")
    commands.add_parser("report")
    args = parser.parse_args(argv)
    cases, gold = dataset()
    if args.command == "capture":
        if (os.getenv("MODEL_URL") != capture.ENDPOINT or os.getenv("MODEL_ID") != MODEL
                or not os.getenv("MODEL_API_KEY", "").strip()):
            raise SystemExit(f"Configure the Google endpoint, {MODEL} and a key.")
        for name in ([args.prompt] if args.prompt else PROMPTS):
            provider = extract._live if name == "standard" else partial(extract._live, semantic=True)
            print(f"Collecting {name} histories", flush=True)
            try:
                capture.collect(cases, path(cases, name), args.workers,
                                legacy_stop=False, provider=provider)
            except capture.CapturePaused as exc:
                raise SystemExit(str(exc)) from None
            except (RuntimeError, UnicodeError):
                raise SystemExit("Capture interrupted. Check configuration and resume.") from None
        return

    captures = {}
    for name in PROMPTS:
        keys, records = capture.checkpoints(cases, path(cases, name), legacy_stop=False)
        if len(keys) != len(records) or any(
            "group" in r or r["error"] not in ERRORS for r in records.values()
        ):
            raise SystemExit("Incomplete capture. Resume capture before reporting.")
        captures[name] = records
    report(cases, gold, captures)


def main(argv=None):
    paired_command(argv, __doc__, lambda: load(DATA), cache_path, write_report)


if __name__ == "__main__":
    main()
