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

QUALIFICATION = ROOT / "evals/qualification"
DATA = ROOT / "evals/dialogue"
REPORTS = ROOT / "reports"
MODEL = "gemini-3.5-flash-lite"
FINANCIAL = ("price_max", "down_max", "installment_max", "cadence")
NAMES = {"baseline": "Rules", "live": "Gemini", "phase11": "Phase 11 hybrid",
         "hybrid": "Dialogue hybrid"}


def cache_path(model, qualification=False):
    data = QUALIFICATION if qualification else DATA
    parts = [model, capture.ENDPOINT, digest(data / "cases.jsonl"),
             digest(ROOT / "prompts/extract.txt"), digest(ROOT / "src/desk/extract.py"),
             digest(ROOT / "src/desk/store.py")]
    key = hashlib.sha256(json.dumps(parts).encode()).hexdigest()
    return REPORTS / ".captures" / ("qualification" if qualification else "dialogue") / (key + ".jsonl")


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


def common_review(rows, gold):
    """Keep the same prior-review cohort even when the new hybrid avoids a hold."""
    ids = {r["id"] for r in rows["phase12"] if len(r["turns"]) > 1
           and r["turns"][0]["action"] == "review"
           and gold[r["id"]]["action"] not in ("review", "stopped")}
    return {mode: [sum(r["action"] == gold[r["id"]]["action"] for r in results
                       if r["id"] in ids), len(ids)] for mode, results in rows.items()}


def single_model_scores(rows, gold, models):
    """Exclude entire scripts requiring any secondary-model history, for all modes."""
    ids = {r["id"] for r in rows["live"] if all(
        models[t["group"] - 1] == models[0] for t in r["turns"] if t["provider_requested"]
    )}
    return {mode: [sum(r["action"] == gold[r["id"]]["action"] for r in results
                       if r["id"] in ids), len(ids)] for mode, results in rows.items()}


def followup(cases, gold, rows):
    subset = cases[30:]
    labels = {c["id"]: gold[c["id"]] for c in subset}
    return {m: {key: value for key, value in summarize(subset, labels, predictions[30:]).items()
                if key in {"routes", "ready_hits", "false_ready", "review_recovery"}}
            for m, predictions in rows.items()}


def render(record):
    metrics = record["metrics"]
    current = "phase12" in metrics
    names = qualification_names() if current else NAMES
    title = "Qualification" if current else "Dialogue"
    prior = 12 if current else 11
    lines = [
        f"# {title} benchmark", "",
        f"Each pipeline replayed the same {metrics['live']['routes'][1]} synthetic conversations "
        f"({metrics['live']['turns']} buyer turns) with the current opt-out detector. "
        f"Model calls used the same frozen {record['model']} replies across "
        f"{record['prefixes']} distinct eligible histories with {record['retries']} recorded retries. "
        f"The Phase {prior} hybrid is the prior control. Questions may differ across pipelines. "
        "Buyer messages are fixed, with no dynamic buyer simulation.", "",
        "| Measure | " + " | ".join(names.values()) + " |",
        "|---|" + "---:|" * len(names),
    ]

    if group := record.get("grouped"):
        models = group["models"]
        lines[4:4] = [
            f"Gemini processed {group['groups']} groups with {group['total_tokens']} tokens "
            "across completed responses. "
            + " ".join(f"{model} handled {models.count(model)} of {len(models)} groups."
                       for model in dict.fromkeys(models)) +
            " Each group contained independent histories, "
            "with at most one turn per conversation. Grouping can affect model output. "
            "Per-turn cost and live request latency cannot be inferred from this run.", "",
        ]
    if record.get("excluded"):
        lines[2:2] = [
            f"**Interim results.** Captured {record['captured']}/{record['required']} histories. "
            f"Excluded {len(record['excluded'])} entire conversations with missing histories "
            "from every column. This subset follows capture order and may be biased. "
            f"Rules scored {ratio(record['full_rules']['routes'])} on the full dataset. "
            f"The [prediction file]({title.lower()}.json) lists excluded IDs.", "",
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
        add(label, [metrics[mode][key] for mode in names])
    if current:
        add("Correct on Phase 12 initial reviews", [record["common_review"][m] for m in names])
    if "single_model" in record:
        add(f"Correct action using only {record['grouped']['models'][0]}",
            [record["single_model"][m] for m in names])
    if "followup" in record:
        lines[2:2] = [
            "**Post-fix replay.** The [initial run](qualification-initial.md) preceded inspection "
            "of the first 30 scripts and an opt-out correction. The first 30 informed development. "
            "The remaining 30 were reserved for a follow-up check after the initial aggregate "
            "scores were known. One previously captured opt-out was removed before replay. "
            "Group totals include that original call.", "",
        ]
        for key, label in (("routes", "Correct action"), ("ready_hits", "Ready recall"),
                           ("false_ready", "False ready"), ("review_recovery", "Recovered after review")):
            add(f"{label} on cases 31–60", [record["followup"][m][key] for m in names])
    for lang, label in LANGUAGES.items():
        add(f"Correct action in {label}", [metrics[m]["languages"].get(lang, [0, 0]) for m in names])
    for field in FIELDS:
        add(field, [f"{ratio(metrics[m]['fields'][field])}, "
                    f"{metrics[m]['invented'].get(field, 0)} extra" for m in names])
    for key, label in (
        ("requests", "Requested turns"), ("responses", "Parsed replies"),
        ("validation_rejections", "Rejected replies"), ("validation_incomplete", "Incomplete replies"),
        ("timeouts", "Timeouts"), ("tokens", "Tokens"),
    ):
        add(label, [metrics[m][key] for m in names])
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
    if current:
        lines += ["The common comparison uses eligible conversations that Phase 12 initially "
                  "sent to review. A correct final action here can reflect avoiding a review "
                  "or recovering from one. Each pipeline's own recovery rate uses its own "
                  "initial reviews, so the denominators differ.", ""]
    return "\n".join(lines)


def qualification_names():
    return {"baseline": "Rules", "live": "Gemini", "phase12": "Phase 12 hybrid",
            "hybrid": "Phase 13 hybrid"}


def write_report(cases, gold, responses, model, *, interim=False, qualification=False, grouped=None):
    data = QUALIFICATION if qualification else DATA
    stem = "qualification" if qualification else "dialogue"
    names = qualification_names() if qualification else NAMES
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
    rows = compare(cases, gold, responses, legacy_stop=False, phase12=not qualification,
                   phase13=qualification)
    if qualification:
        rows["phase12"] = [_predict_case(c, "hybrid", responses, False, phase12=True) for c in cases]
    else:
        rows["phase11"] = [_predict_case(c, "hybrid", responses, False, phase11=True) for c in cases]
    # Retain only typed evidence values and routing metadata. No buyer text,
    # provider proposals, free-form errors or credentials in the public report.
    buyers = {c["id"]: c["turns"] for c in cases}
    for predictions in rows.values():
        for row in predictions:
            for i, turn in enumerate(row["turns"], 1):
                if grouped and turn["provider_requested"]:
                    turn["grouped"] = True
                    turn["group"] = responses[tuple(buyers[row["id"]][:i])]["group"]
                turn["fields"] = {k: v for k, v in turn["fields"].items() if k in FIELDS}
                if turn["error"] and turn["error"] not in {
                    "timeout", "provider failure", "invalid model response"
                }:
                    turn["error"] = "extraction rejected"
    record = {
        **coverage,
        "model": model,
        "versions": {"code": versions()["code"], "cases.jsonl": digest(data / "cases.jsonl"),
                     "gold.jsonl": digest(data / "gold.jsonl")},
        "prefixes": len(responses),
        "retries": sum(r["attempts"] - 1 for r in responses.values()),
        "metrics": {mode: summarize(cases, gold, rows[mode]) for mode in names},
        "results": rows,
    }
    record["metrics"]["baseline"]["tokens"] = 0
    if qualification:
        record["common_review"] = common_review(rows, gold)
    if grouped:
        record["grouped"] = grouped
        record["single_model"] = single_model_scores(rows, gold, grouped["models"])
        record["retries"] = grouped["attempts"] - grouped["groups"]
        if grouped.get("original_layout"):
            record["followup"] = followup(cases, gold, rows)
    markdown = render(record)
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / f"{stem}.json").write_text(json.dumps(record, indent=2) + "\n", "utf8")
    (REPORTS / f"{stem}.md").write_text(markdown, "utf8")
    print(markdown)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    collect = commands.add_parser("capture")
    collect.add_argument("--workers", type=int, default=3, choices=range(1, 9))
    report = commands.add_parser("report")
    report.add_argument("--grouped", action="store_true")
    report.add_argument("--original-groups", action="store_true", help="Replay pre-fix group layout")
    report.add_argument("--last-model", help="Use a separate model for the final group")
    report.add_argument("--interim", action="store_true", help="Score only complete conversations")
    for command in (collect, report):
        command.add_argument("--model")
        command.add_argument("--qualification", action="store_true")
    args = parser.parse_args(argv)
    if args.command == "report" and (args.last_model or args.original_groups) and not args.grouped:
        raise SystemExit("Group options require --grouped.")
    if args.command == "report" and args.grouped:
        from evals.grouped import load_groups

        if not args.qualification or args.interim:
            raise SystemExit("Grouped results require a complete qualification run.")
        model = args.model or "gemini-3.7-flash"
        cases, gold = load(QUALIFICATION)
        responses, metadata = load_groups(model, last_model=args.last_model, original=args.original_groups)
        if args.original_groups:
            metadata["original_layout"] = True
        if responses.keys() != set(capture.prefixes(cases, legacy_stop=False)):
            raise SystemExit("Missing grouped histories.")
        label = " + ".join(dict.fromkeys(metadata["models"]))
        write_report(cases, gold, responses, label, qualification=True, grouped=metadata)
        return
    args.model = args.model or ("gemini-3.5-flash" if args.qualification else MODEL)
    if args.qualification and args.model != "gemini-3.5-flash":
        raise SystemExit("Qualification uses Gemini 3.5 Flash.")
    if not args.qualification and not re.fullmatch(r"gemini-[0-9]+\.[0-9]+-flash-lite", args.model):
        raise SystemExit("Select a Gemini Flash Lite model.")
    cases, gold = load(QUALIFICATION if args.qualification else DATA)
    if args.command == "capture":
        if (os.getenv("MODEL_URL") != capture.ENDPOINT or os.getenv("MODEL_ID") != args.model
                or not os.getenv("MODEL_API_KEY", "").strip()):
            raise SystemExit("Configure the Google endpoint, matching Gemini model and key.")
        try:
            capture.collect(cases, cache_path(args.model, args.qualification), args.workers, legacy_stop=False)
        except capture.CapturePaused as exc:
            raise SystemExit(str(exc)) from None
        except (RuntimeError, UnicodeError):
            raise SystemExit("Capture interrupted. Check configuration and resume.") from None
        return

    keys, responses = capture.checkpoints(cases, cache_path(args.model, args.qualification), legacy_stop=False)
    if (len(responses) != len(keys) and not args.interim) or any(
        r["error"] not in (None, "provider failure", "timeout", "invalid model response")
        for r in responses.values()
    ):
        raise SystemExit("Incomplete capture. Resume capture before reporting.")
    write_report(cases, gold, responses, args.model, interim=args.interim, qualification=args.qualification)


if __name__ == "__main__":
    main()
