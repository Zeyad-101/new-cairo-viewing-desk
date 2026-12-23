"""Capture Gemini proposals once for the frozen dialogue benchmark, then replay offline."""

import argparse
import hashlib
import json
import os
import re

from desk.route import FIELDS
from evals import capture, recovery_run
from evals.compare import _predict_case, compare
from evals.dataset import load
from evals.metrics import same
from evals.run import LANGUAGES, ROOT, digest, ratio, versions

DATA = ROOT / "evals/dialogue"
REPORTS = ROOT / "reports"
MODEL = "gemini-3.5-flash-lite"
FINANCIAL = ("price_max", "down_max", "installment_max", "cadence")
NAMES = {"baseline": "Rules", "live": "Gemini", "phase11": "Phase 11 hybrid",
         "hybrid": "Dialogue hybrid"}


def cache_path(model):
    parts = [model, capture.ENDPOINT, digest(DATA / "cases.jsonl"),
             digest(ROOT / "prompts/extract.txt"), digest(ROOT / "src/desk/extract.py"),
             digest(ROOT / "src/desk/store.py")]
    key = hashlib.sha256(json.dumps(parts).encode()).hexdigest()
    return REPORTS / ".captures/dialogue" / (key + ".jsonl")


def summarize(cases, gold, rows):
    metrics = recovery_run.summarize(cases, gold, rows)
    # Failure details may contain exception text. Keep aggregates only.
    del metrics["failures"]
    for action, key in (("ready", "ready_hits"), ("stopped", "opt_out_recall")):
        eligible = [r for r in rows if gold[r["id"]]["action"] == action]
        metrics[key] = [sum(r["action"] == action for r in eligible), len(eligible)]
    metrics["financial"] = [sum(metrics["fields"][field][i] for field in FINANCIAL)
                            for i in (0, 1)]
    useful = asked = correct = contextual = 0
    for row in rows:
        labels = gold[row["id"]]["turns"]
        for i, turn in enumerate(row["turns"][1:], 1):
            question = row["turns"][i - 1]["question"]
            if not question:
                continue
            fields = ("installment_max", "cadence") if question == "installment_max" else (question,)
            prior, wanted = labels[i - 1]["fields"], labels[i]["fields"]
            hit = any(prior.get(k) is None for k in fields) and all(
                wanted.get(k) is not None and same(wanted[k], turn["fields"].get(k))
                for k in fields
            )
            asked += 1
            useful += hit
            if turn["contextual"]:
                contextual += 1
                correct += hit
    metrics["question_usefulness"] = [useful, asked]
    metrics["contextual_answers"] = [correct, contextual]
    return metrics


def render(record):
    metrics = record["metrics"]
    lines = [
        "# Dialogue benchmark", "",
        f"Each pipeline replayed the same {metrics['live']['routes'][1]} synthetic conversations "
        f"({metrics['live']['turns']} buyer turns) with the current opt-out detector. "
        f"Model calls used the same frozen {record['model']} replies across "
        f"{record['prefixes']} distinct eligible histories with {record['retries']} recorded retries. "
        "The Phase 11 hybrid is the prior control. Questions may differ across pipelines. "
        "Buyer messages are fixed, with no dynamic buyer simulation.", "",
        "| Measure | " + " | ".join(NAMES.values()) + " |",
        "|---|" + "---:|" * len(NAMES),
    ]

    if record.get("excluded"):
        lines[2:2] = [
            f"**Interim results.** Captured {record['captured']}/{record['required']} histories. "
            f"Excluded {len(record['excluded'])} entire conversations with missing histories "
            "from every column. This subset follows capture order and may be biased. "
            f"Rules scored {ratio(record['full_rules']['routes'])} on the full dataset. "
            "The [prediction file](dialogue.json) lists excluded IDs.", "",
        ]

    def add(label, values):
        cells = [ratio(v) if isinstance(v, list) else str(v) if v is not None else "unknown"
                 for v in values]
        lines.append(f"| {label} | " + " | ".join(cells) + " |")

    for key, label in (
        ("routes", "Correct final action"), ("ready_hits", "Ready recall"),
        ("false_ready", "False ready"), ("opt_out_recall", "Opt-out recall"),
        ("reviews", "Final reviews"), ("review_recovery", "Recovered after review"),
        ("financial", "Financial fields"), ("pairs", "Exact installment and cadence"),
        ("question_usefulness", "Useful questions"), ("contextual_answers", "Correct contextual answers"),
    ):
        add(label, [metrics[mode][key] for mode in NAMES])
    for lang, label in LANGUAGES.items():
        add(f"Correct action in {label}", [metrics[m]["languages"].get(lang, [0, 0]) for m in NAMES])
    for field in FIELDS:
        add(field, [f"{ratio(metrics[m]['fields'][field])}, "
                    f"{metrics[m]['invented'].get(field, 0)} extra" for m in NAMES])
    for key, label in (
        ("requests", "Requested turns"), ("responses", "Parsed replies"),
        ("validation_rejections", "Rejected replies"), ("validation_incomplete", "Incomplete replies"),
        ("timeouts", "Timeouts"), ("tokens", "Tokens"),
    ):
        add(label, [metrics[m][key] for m in NAMES])
    lines += [
        "", "Ready and opt-out recall use expected final actions. False ready counts incorrect "
        "final ready decisions. Recovery measures correct final actions after initial review "
        "in multi-turn cases with a target other than review or stopped.", "",
        "A useful question asks for missing information that the next gold label supplies "
        "and the pipeline confirms exactly. Payment questions require both amount and cadence. "
        "Only questions with a following turn count. Contextual accuracy applies this test "
        "to short answers interpreted using the preceding question.", "",
        "Field scores count exact matches on known cumulative labels and extras on absent labels. "
        "Financial accuracy pools total price, down payment, installment and cadence.", "",
        "Requested turns count each pipeline independently. Failed calls remain in the scores. "
        "Token counts cover final attempts and are unknown for missing usage. These scores "
        "describe the replay including any failures, with no estimate of production performance.", "",
    ]
    return "\n".join(lines)


def write_report(cases, gold, responses, model, *, interim=False):
    coverage = {}
    if interim:
        included = [c for c in cases if set(capture.prefixes([c], legacy_stop=False)) <= responses.keys()]
        if not included or not responses:
            raise SystemExit("Incomplete capture. No paired results.")
        coverage = {
            "excluded": [c["id"] for c in cases if c not in included],
            "required": len(set(capture.prefixes(cases, legacy_stop=False))),
            "captured": len(responses),
            "full_rules": summarize(cases, gold, [
                _predict_case(c, "baseline", {}, False) for c in cases
            ]),
        }
        cases = included
        gold = {c["id"]: gold[c["id"]] for c in cases}
        responses = {k: responses[k] for k in capture.prefixes(cases, legacy_stop=False)}
    rows = compare(cases, gold, responses, legacy_stop=False)
    rows["phase11"] = [_predict_case(c, "hybrid", responses, False, phase11=True) for c in cases]
    # Retain only typed evidence values and routing metadata. No buyer text,
    # provider proposals, free-form errors or credentials in the public report.
    for predictions in rows.values():
        for row in predictions:
            for turn in row["turns"]:
                turn["fields"] = {k: v for k, v in turn["fields"].items() if k in FIELDS}
                if turn["error"] and turn["error"] not in {
                    "timeout", "provider failure", "invalid model response"
                }:
                    turn["error"] = "extraction rejected"
    record = {
        **coverage,
        "model": model,
        "versions": {"code": versions()["code"], "cases.jsonl": digest(DATA / "cases.jsonl"),
                     "gold.jsonl": digest(DATA / "gold.jsonl")},
        "prefixes": len(responses),
        "retries": sum(r["attempts"] - 1 for r in responses.values()),
        "metrics": {mode: summarize(cases, gold, rows[mode]) for mode in NAMES},
        "results": rows,
    }
    record["metrics"]["baseline"]["tokens"] = 0
    markdown = render(record)
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / "dialogue.json").write_text(json.dumps(record, indent=2) + "\n", "utf8")
    (REPORTS / "dialogue.md").write_text(markdown, "utf8")
    print(markdown)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    collect = commands.add_parser("capture")
    collect.add_argument("--workers", type=int, default=3, choices=range(1, 9))
    report = commands.add_parser("report")
    report.add_argument("--interim", action="store_true", help="Score only complete conversations")
    for command in (collect, report):
        command.add_argument("--model", default=MODEL)
    args = parser.parse_args(argv)
    if not re.fullmatch(r"gemini-[0-9]+\.[0-9]+-flash-lite", args.model):
        raise SystemExit("Select a Gemini Flash Lite model.")
    cases, gold = load(DATA)
    if args.command == "capture":
        if (os.getenv("MODEL_URL") != capture.ENDPOINT or os.getenv("MODEL_ID") != args.model
                or not os.getenv("MODEL_API_KEY", "").strip()):
            raise SystemExit("Configure the Google endpoint, matching Gemini model and key.")
        try:
            capture.collect(cases, cache_path(args.model), args.workers, legacy_stop=False)
        except capture.CapturePaused as exc:
            raise SystemExit(str(exc)) from None
        except (RuntimeError, UnicodeError):
            raise SystemExit("Capture interrupted. Check configuration and resume.") from None
        return

    keys, responses = capture.checkpoints(cases, cache_path(args.model), legacy_stop=False)
    if (len(responses) != len(keys) and not args.interim) or any(
        r["error"] not in (None, "provider failure", "timeout", "invalid model response")
        for r in responses.values()
    ):
        raise SystemExit("Incomplete capture. Resume capture before reporting.")
    write_report(cases, gold, responses, args.model, interim=args.interim)


if __name__ == "__main__":
    main()
