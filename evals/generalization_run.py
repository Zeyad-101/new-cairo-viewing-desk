"""Capture individual Gemini replies and replay the frozen generalization or transfer set."""

import argparse
import hashlib
import json
import os
import re

from desk import extract
from desk.route import FIELDS
from evals import capture
from evals.compare import _predict_case, compare
from evals.dataset import load
from evals.dialogue_run import summarize
from evals.run import LANGUAGES, ROOT, digest, ratio, versions

DATA = ROOT / "evals/generalization"
REASONING = ROOT / "evals/reasoning"
CLARIFICATION = ROOT / "evals/clarification"
RISK = ROOT / "evals/risk"
TRANSFER = ROOT / "evals/transfer"
REPORTS = ROOT / "reports"
PROMPT = ROOT / "prompts/extract.txt"
TRANSFER_PROMPT = ROOT / "prompts/qualify.txt"
MODEL = "gemini-3.5-flash-lite"
NAMES = {"baseline": "Rules", "live": "Gemini", "phase13": "Phase 13 hybrid",
         "hybrid": "Phase 14 hybrid"}
RISK_NAMES = {"baseline": "Rules", "live": "Gemini", "phase14": "Phase 14 hybrid",
              "hybrid": "Phase 15 hybrid"}
CLARIFICATION_NAMES = {"baseline": "Rules", "live": "Gemini", "phase15": "Phase 15 hybrid",
                       "hybrid": "Phase 16 hybrid"}
REASONING_NAMES = {"baseline": "Rules", "live": "Gemini", "phase16": "Phase 16 hybrid",
                   "hybrid": "Phase 17 hybrid"}
ERRORS = (None, "provider failure", "timeout", "invalid model response")


def _stem(transfer, risk, clarification, reasoning):
    if reasoning:
        return "reasoning"
    return "clarification" if clarification else "risk" if risk else "transfer" if transfer else "generalization"


def corpus(transfer, risk, clarification, reasoning=False):
    if reasoning:
        return REASONING
    if clarification:
        return CLARIFICATION
    return RISK if risk else TRANSFER if transfer else DATA


def inputs(transfer=False, risk=False, clarification=False, reasoning=False):
    data = corpus(transfer, risk, clarification, reasoning)
    prompt = TRANSFER_PROMPT if transfer or risk or clarification or reasoning else PROMPT
    return {"cases.jsonl": digest(data / "cases.jsonl"), "gold.jsonl": digest(data / "gold.jsonl"),
            f"prompts/{prompt.name}": digest(prompt)}


def cache_path(model, *, transfer=False, risk=False, clarification=False, reasoning=False):
    parts = [model, capture.ENDPOINT, inputs(transfer, risk, clarification, reasoning)]
    if transfer or risk or clarification or reasoning:
        # Keep the pre-audit capture intact when the suppression policy changes.
        parts.append(list(capture.prefixes(load(corpus(transfer, risk, clarification, reasoning))[0], legacy_stop=False)))
    key = hashlib.sha256(json.dumps(parts).encode()).hexdigest()
    stem = _stem(transfer, risk, clarification, reasoning)
    return REPORTS / ".captures" / stem / (key + ".jsonl")


def common_review(rows, gold):
    control = next(k for k in ("phase17", "phase16", "phase15", "phase14", "phase13") if k in rows)
    ids = {r["id"] for r in rows[control] if len(r["turns"]) > 1
           and r["turns"][0]["action"] == "review"
           and gold[r["id"]]["action"] not in ("review", "stopped")}
    return {mode: [sum(r["action"] == gold[r["id"]]["action"] for r in predictions
                       if r["id"] in ids), len(ids)] for mode, predictions in rows.items()}


def clarified(rows, gold):
    """Count a prompt only if there is an observed follow-up to evaluate."""
    hits = total = 0
    for row in rows:
        labels = gold[row["id"]]["turns"]
        for i, (asked, reply) in enumerate(zip(row["turns"], row["turns"][1:]), 1):
            if not asked["clarification"] or asked["action"] != "ask":
                continue
            total += 1
            if reply["action"] in {"review", "stopped"}:
                continue
            prior, current = labels[i-1]["fields"], labels[i]["fields"]
            field = asked["question"]
            targets = [field] if field else ["down_max", "price_max", "installment_max"]
            for target in targets:
                fields = ("installment_max", "cadence") if target == "installment_max" else (target,)
                if (any(prior.get(k) is None for k in fields) and
                        all(current.get(k) is not None and current[k] == reply["fields"].get(k)
                            for k in fields)):
                    hits += 1
                    break
    return [hits, total]


def render(record, stem="generalization"):
    names = {"reasoning": REASONING_NAMES, "clarification": CLARIFICATION_NAMES,
              "risk": RISK_NAMES}.get(stem, NAMES)
    prior = {"reasoning": "Phase 16", "clarification": "Phase 15", "risk": "Phase 14"}.get(stem, "Phase 13")
    metrics = record["metrics"]
    lines = [
        f"# {stem.title()} benchmark", "",
        f"All four pipelines replayed {metrics['live']['routes'][1]} synthetic conversations "
        f"with {metrics['live']['turns']} fixed buyer turns. Each eligible history was sent "
        f"individually to {record['model']}. The shared capture covers {record['prefixes']} "
        f"distinct histories and {record['attempts']} recorded attempts including "
        f"{record['retries']} retries. See the [paired predictions]({stem}.json).", "",
    ]
    return "\n".join(lines + comparison_table(record, names, prior, stem))


def comparison_table(record, names, prior, stem):
    metrics = record["metrics"]
    lines = [
        "| Measure | " + " | ".join(names.values()) + " |",
        "|---|" + "---:|" * len(names),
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
        ("requests", "Requested turns"), ("grounded", "Grounded model turns"),
        ("responses", "Parsed replies"), ("validation_rejections", "Rejected replies"),
        ("validation_incomplete", "Incomplete replies"), ("timeouts", "Timeouts"), ("tokens", "Tokens"),
    ):
        add(label, [metrics[m][key] for m in names])
    add(f"Correct on {prior} initial reviews", [record["common_review"][m] for m in names])
    if stem == "selective":
        for key, label in (
            ("required_review", "Required reviews retained"),
            ("avoided_correct", "Reviews avoided with correct action"),
            ("avoided_incorrect", "Reviews avoided with incorrect action"),
            ("added", "New reviews relative to Phase 17"),
            ("clarifications", "Clarification prompts"),
            ("calls", "Model calls before retries"),
        ):
            add(label, [metrics[m][key] for m in names])
    if stem in {"clarification", "reasoning", "semantic", "adaptive", "selective"}:
        add("Clarifications resolved on the next turn", [metrics[m]["clarified"] for m in names])
    for lang, label in LANGUAGES.items():
        add(f"Correct action in {label}", [metrics[m]["languages"].get(lang, [0, 0]) for m in names])
    for field in FIELDS:
        add(field, [f"{ratio(metrics[m]['fields'][field])}, "
                    f"{metrics[m]['invented'].get(field, 0)} extra" for m in names])
    lines += [
        "", "Recovery counts correct final actions on multi-turn cases initially sent to review "
        "where the target was neither review nor stopped. Each pipeline has its own denominator. "
        f"The shared comparison fixes that subset using {prior}, so avoiding review can also count.", "",
        "Field scores count exact matches on known cumulative labels and extras on absent labels. "
        "Financial scores pool price, down payment, installment and cadence. Useful questions ask for "
        "missing information supplied and correctly captured on the next turn. Payment answers need "
        "both amount and cadence. Contextual answers use this test on replies interpreted in context.", "",
        ("Requested turns count each buyer turn once, even if both prompts ran. Hybrids track fully verified model-led "
         if stem in {"adaptive", "selective"} else
         "Requested turns count model use per pipeline. Both hybrids track fully verified model-led "
         if stem in {"risk", "clarification", "reasoning", "semantic"} else
         "Requested turns count model use per pipeline. Only Phase 14 tracks fully verified model-led ") +
        "turns as grounded. Token counts cover final attempts. Failed calls remain in the scores. "
        "Questions can differ while buyer messages stay fixed, limiting generalization to live dialogue.", "",
    ]
    if stem in {"clarification", "reasoning", "semantic", "adaptive", "selective"}:
        lines += ["Clarification scores include only prompts followed by a buyer turn. "
                  "The reply must supply the missing value correctly without entering review or stopping. "
                  "Unlabeled amounts require a newly confirmed financial role. "
                  "The useful-question row counts only questions with a known target field.", ""]
    return lines


def write_report(cases, gold, responses, model, *, transfer=False, risk=False, clarification=False, reasoning=False):
    rows = compare(cases, gold, responses, legacy_stop=False)
    if reasoning:
        rows["phase16"] = [_predict_case(c, "hybrid", responses, False, ai_first=True, clarify=True)
                           for c in cases]
        rows["hybrid"] = [_predict_case(c, "hybrid", responses, False, ai_first=True,
                                        clarify=True, reasoning=True) for c in cases]
    elif clarification:
        rows["phase15"] = [_predict_case(c, "hybrid", responses, False, ai_first=True) for c in cases]
        rows["hybrid"] = [_predict_case(c, "hybrid", responses, False, ai_first=True, clarify=True)
                          for c in cases]
    elif risk:
        rows["phase14"] = rows["hybrid"]
        rows["hybrid"] = [_predict_case(c, "hybrid", responses, False, ai_first=True) for c in cases]
    else:
        rows["phase13"] = [_predict_case(c, "hybrid", responses, False, phase13=True) for c in cases]
    metrics = {}
    for mode in rows:
        grounded = 0
        for row in rows[mode]:
            for turn in row["turns"]:
                grounded += turn.get("grounded", False)
                turn["fields"] = {k: v for k, v in turn["fields"].items() if k in FIELDS}
                if turn["error"] not in ERRORS:
                    turn["error"] = "extraction rejected"
        metrics[mode] = summarize(cases, gold, rows[mode]) | {"grounded": grounded}
        if clarification or reasoning:
            metrics[mode]["clarified"] = clarified(rows[mode], gold)
    metrics["baseline"]["tokens"] = 0
    attempts = sum(r["attempts"] for r in responses.values())
    record = {
        "model": model,
        "versions": {"code": versions()["code"], **inputs(transfer, risk, clarification, reasoning)},
        "prefixes": len(responses),
        "attempts": attempts,
        "retries": attempts - len(responses),
        "metrics": metrics,
        "common_review": common_review(rows, gold),
        "results": rows,
    }
    stem = _stem(transfer, risk, clarification, reasoning)
    markdown = render(record, stem)
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / f"{stem}.json").write_text(json.dumps(record, indent=2) + "\n", "utf8")
    (REPORTS / f"{stem}.md").write_text(markdown, "utf8")
    print(markdown)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    collect = commands.add_parser("capture")
    collect.add_argument("--workers", type=int, default=3, choices=range(1, 9))
    for command in (collect, commands.add_parser("report")):
        command.add_argument("--model", default=MODEL)
        dataset = command.add_mutually_exclusive_group()
        dataset.add_argument("--reasoning", action="store_true", help="Compare against Phase 16")
        dataset.add_argument("--clarification", action="store_true", help="Compare against Phase 15")
        dataset.add_argument("--risk", action="store_true", help="Compare AI-first against Phase 14")
        dataset.add_argument("--transfer", action="store_true", help="Use the transfer set and qualification prompt")
    args = parser.parse_args(argv)
    if not re.fullmatch(r"gemini-[0-9]+\.[0-9]+-flash-lite", args.model):
        raise SystemExit("Select a Gemini Flash Lite model.")
    selected = dict(transfer=args.transfer, risk=args.risk, clarification=args.clarification,
                    reasoning=args.reasoning)
    cases, gold = load(corpus(**selected))
    path = cache_path(args.model, **selected)
    if args.command == "capture":
        if (os.getenv("MODEL_URL") != capture.ENDPOINT or os.getenv("MODEL_ID") != args.model
                or not os.getenv("MODEL_API_KEY", "").strip()):
            raise SystemExit("Configure the Google endpoint, matching Gemini model and key.")
        try:
            if any(selected.values()):
                capture.collect(cases, path, args.workers, legacy_stop=False, provider=extract._live)
            else:
                capture.collect(cases, path, args.workers, legacy_stop=False)
        except capture.CapturePaused as exc:
            raise SystemExit(str(exc)) from None
        except (RuntimeError, UnicodeError):
            raise SystemExit("Capture interrupted. Check configuration and resume.") from None
        return

    keys, responses = capture.checkpoints(cases, path, legacy_stop=False)
    if len(responses) != len(keys) or any(
        "group" in r or r["error"] not in ERRORS for r in responses.values()
    ):
        raise SystemExit("Incomplete capture. Resume capture before reporting.")
    write_report(cases, gold, responses, args.model, **selected)


if __name__ == "__main__":
    main()
