"""Collect once, then evaluate the frozen recovery set offline."""

import argparse
import hashlib
import json
import os
import re

from desk.route import FIELDS
from evals import capture
from evals.compare import compare, _predict_case
from evals.dataset import load
from evals.inference import predict
from evals.metrics import score
from evals.run import LANGUAGES, ROOT, digest, ratio, versions

DATA = ROOT / "evals/recovery"
REPORTS = ROOT / "reports"


def cache_path(model):
    parts = [model, capture.ENDPOINT, digest(DATA / "cases.jsonl"),
             digest(ROOT / "prompts/extract.txt"), digest(ROOT / "src/desk/extract.py"),
             digest(ROOT / "src/desk/store.py")]
    key = hashlib.sha256(json.dumps(parts).encode()).hexdigest()
    return REPORTS / ".captures/recovery" / (key + ".jsonl")


def recovered(rows, gold):
    eligible = [row for row in rows if len(row["turns"]) > 1
                and row["turns"][0]["action"] == "review"
                and gold[row["id"]]["action"] not in ("review", "stopped")]
    return [sum(row["action"] == gold[row["id"]]["action"] for row in eligible),
            len(eligible)]


def summarize(cases, gold, rows):
    metrics = score(cases, gold, rows)
    languages = {}
    for language, matrix in metrics["confusion"].items():
        languages[language] = [sum(counts.get(action, 0) for action, counts in matrix.items()),
                               sum(sum(counts.values()) for counts in matrix.values())]
    return metrics | {
        "languages": languages,
        "review_recovery": recovered(rows, gold),
        "reviews": sum(row["action"] == "review" for row in rows),
        "false_ready": sum(row["action"] == "ready" and gold[row["id"]]["action"] != "ready"
                           for row in rows),
        "validation_incomplete": sum(
            turn["provider_response"] and turn.get("incomplete", False)
            for row in rows for turn in row["turns"]
        ),
        "validation_rejections": sum(
            turn["provider_response"] and bool(turn["error"])
            for row in rows for turn in row["turns"]
        ),
    }


def render(record):
    metrics = record["metrics"]
    names = {"baseline": "Rules", "live": "Gemini", "hybrid": "Hybrid"}
    lines = ["# Recovery benchmark", "",
             "This is a follow-up replay after inspecting the first results. "
             "The [independent first pass](https://github.com/Zeyad-101/new-cairo-viewing-desk/blob/7587c49116e81a0b1dcf06463b41c751dbe118b7/reports/recovery.md) "
             "includes four opt-outs missed by the original detector. The revised detector filters "
             "them before extraction. Clarification and validation rules also changed. "
             "These scores measure regression performance on known examples.", ""]
    if record["model"]:
        prior = record["previous_hybrid"]
        lines += [f"The {len(record['results']['live'])} synthetic conversations contain "
                  f"{metrics['live']['turns']} buyer turns. "
                  f"Both model pipelines replayed the same captured {record['model']} proposals. "
                  f"The capture covered {record['prefixes']} distinct eligible histories "
                  f"with {record['retries']} recorded retries.", "",
                  "For a direct comparison, the previous hybrid used the same messages, "
                  "stop detector and model replies. Its whole-turn validation and review hold "
                  f"produced {ratio(prior['routes'])} correct actions and "
                  f"{ratio(prior['pairs'])} correct payment pairs.", ""]
    else:
        lines += ["Offline rules only. The paired model comparison is unverified.", ""]
    lines += [
        "| Pipeline | Correct action | Exact installment and cadence | False ready | Reviews | Recovered |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for mode, m in metrics.items():
        lines.append(f"| {names[mode]} | {ratio(m['routes'])} | {ratio(m['pairs'])} | "
                     f"{m['false_ready']} | {m['reviews']} | {ratio(m['review_recovery'])} |")
    lines += [
        "", "False ready counts incorrect final ready decisions. Recovery counts correct final "
        "actions among multi-turn conversations initially routed to review whose expected "
        "final action was neither review nor stopped.", "",
        "## Final action by language", "",
        "| Pipeline | " + " | ".join(LANGUAGES.values()) + " |",
        "|---|---:|---:|---:|",
    ]
    for mode, m in metrics.items():
        values = [ratio(m["languages"].get(lang, [0, 0])) for lang in LANGUAGES]
        lines.append(f"| {names[mode]} | " + " | ".join(values) + " |")
    lines += [
        "", "## Confirmed fields", "",
        "Each cell shows exact agreement on known values, followed by extra values on absent "
        "labels. Payment pairs require both values on the same cumulative turn.", "",
        "| Field | " + " | ".join(names[mode] for mode in metrics) + " |",
        "|---|" + "---:|" * len(metrics),
    ]
    for field in FIELDS:
        values = [f"{ratio(m['fields'][field])}, {m['invented'].get(field, 0)} extra"
                  for m in metrics.values()]
        lines.append(f"| {field} | " + " | ".join(values) + " |")
    lines += [
        "", "## Provider use and validation", "",
        "| Pipeline | Requests | Parsed replies | Rejected replies | Incomplete replies | Timeouts | Tokens |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for mode, m in metrics.items():
        tokens = 0 if mode == "baseline" else m["tokens"]
        lines.append(f"| {names[mode]} | {m['requests']} | {m['responses']} | "
                     f"{m['validation_rejections']} | {m['validation_incomplete']} | {m['timeouts']} | "
                     f"{tokens if tokens is not None else 'unknown'} |")
    lines += ["", "Requests count turns each pipeline would send independently. Rejections count "
              "parsed replies rejected in full. Incomplete replies triggered hybrid review and may retain supported facts. Timeouts and tokens cover final "
              "attempts. Failed turns remain in the scores.", ""]
    return "\n".join(lines)


def write_report(cases, gold, rows, model, responses):
    # Retain confirmed benchmark fields only, never free-form evidence or provider payloads.
    for predictions in rows.values():
        for row in predictions:
            for turn in row["turns"]:
                turn["fields"] = {k: v for k, v in turn["fields"].items() if k in FIELDS}
                if turn["error"] and turn["error"] not in ("timeout", "provider failure",
                                                          "invalid model response"):
                    turn["error"] = "extraction rejected"
    record = {
        "model": model,
        "versions": {"code": versions()["code"], "cases.jsonl": digest(DATA / "cases.jsonl"),
                     "gold.jsonl": digest(DATA / "gold.jsonl")},
        "prefixes": len(responses),
        "retries": sum(r["attempts"] - 1 for r in responses.values()),
        "metrics": {mode: summarize(cases, gold, predictions) for mode, predictions in rows.items()},
        "results": rows,
    }
    if model:
        prior = [_predict_case(c, "hybrid", responses, False, previous_hybrid=True)
                 for c in cases]
        record["previous_hybrid"] = summarize(cases, gold, prior)
    markdown = render(record)
    REPORTS.mkdir(parents=True, exist_ok=True)
    path = REPORTS / ("recovery" if model else "recovery_rules")
    path.with_suffix(".json").write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", "utf8")
    path.with_suffix(".md").write_text(markdown, "utf8")
    print(markdown)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    collect = commands.add_parser("capture")
    collect.add_argument("--workers", type=int, default=3, choices=range(1, 9))
    offline = commands.add_parser("report")
    offline.add_argument("--rules-only", action="store_true")
    for command in (collect, offline):
        command.add_argument("--model", default=capture.MODEL)
    args = parser.parse_args(argv)
    if not re.fullmatch(r"gemini-[0-9]+\.[0-9]+-flash(?:-lite)?", args.model):
        raise SystemExit("Select a Gemini Flash or Flash Lite model.")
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
            raise SystemExit('Capture interrupted. Check configuration and resume.') from None
        return

    responses = {}
    if args.rules_only:
        rows = {"baseline": [{"id": case["id"], **predict(case["turns"], "baseline")}
                             for case in cases]}
    else:
        keys, responses = capture.checkpoints(cases, cache_path(args.model), legacy_stop=False)
        if len(responses) != len(keys) or any(
            r["error"] not in (None, "provider failure", "timeout", "invalid model response")
            for r in responses.values()
        ):
            raise SystemExit("Incomplete capture. Resume capture before reporting.")
        rows = compare(cases, gold, responses, legacy_stop=False, phase11=True)
    write_report(cases, gold, rows, None if args.rules_only else args.model, responses)


if __name__ == "__main__":
    main()
