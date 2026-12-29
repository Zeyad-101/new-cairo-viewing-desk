"""Compare field retention with a shared, model-specific Gemini capture."""

import argparse
import hashlib
import json
import os

from desk import extract
from desk.route import FIELDS
from evals import capture
from evals.compare import _predict_case
from evals.dataset import load
from evals.dialogue_run import summarize
from evals.generalization_run import ERRORS, MODEL, REPORTS, clarified, comparison_table
from evals.metrics import same
from evals.run import ROOT, digest, versions
from evals.selective_run import review_outcomes
from evals.semantic_run import PROMPTS
from evals.stateful_run import exits

DATA = ROOT / "evals/fieldwise"
HOLDOUT = ROOT / "evals/fieldwise_holdout"
READINESS = ROOT / "evals/readiness"
CONFIRMATION = ROOT / "evals/confirmation"
TRANSFER_CHECK = ROOT / "evals/transfer_check"
EGYPTIAN = ROOT / "evals/egyptian"
PAYMENT = ROOT / "evals/payment"
MEANING = ROOT / "evals/meaning"
INTENT = ROOT / "evals/intent"
FOLLOWUP = ROOT / "evals/followup"
RECALL = ROOT / "evals/recall"
ACCEPTANCE = ROOT / "evals/acceptance"
ARABIC_ONLY = {EGYPTIAN.name, PAYMENT.name, MEANING.name, INTENT.name, FOLLOWUP.name, RECALL.name, ACCEPTANCE.name}
MODELS = (MODEL, "gemini-3.1-flash-lite")
NAMES = {"baseline": "Rules", "live": "Gemini", "phase20": "Phase 20 hybrid",
         "phase21": "Phase 21 hybrid", "hybrid": "Phase 22 hybrid"}


def cache_path(cases, model, data=DATA):
    parts = [model, capture.ENDPOINT, digest(PROMPTS["standard"]), digest(data / "cases.jsonl"),
             list(capture.prefixes(cases, legacy_stop=False))]
    key = hashlib.sha256(json.dumps(parts).encode()).hexdigest()
    return REPORTS / ".captures" / data.name / model / (key + ".jsonl")


def field_changes(rows, controls, gold):
    """Compare the same field after the same buyer turn, including review turns."""
    counts = dict.fromkeys(("correct", "known", "gained", "lost", "wrong", "unsupported"), 0)
    for row, control in zip(rows, controls, strict=True):
        if row["id"] != control["id"]:
            raise ValueError("Cannot compare unrelated cases")
        for turn, prior, label in zip(row["turns"], control["turns"], gold[row["id"]]["turns"], strict=True):
            for field in FIELDS:
                value = turn["fields"].get(field)
                expected = label["fields"].get(field)
                if expected is None:
                    counts["unsupported"] += value is not None
                    continue
                right = same(expected, value)
                previous = same(expected, prior["fields"].get(field))
                counts["known"] += 1
                counts["correct"] += right
                counts["wrong"] += value is not None and not right
                counts["gained"] += right and not previous
                counts["lost"] += previous and not right
    return counts


def report_stem(record):
    """Keep the original comparison and each subsequent development replay distinct."""
    dataset = record.get("dataset", DATA.name)
    if not record.get("revised"):
        return dataset
    iteration = record.get("iteration", 1)
    held_out, suffix = {
        1: (READINESS, "_replay"),
        2: (CONFIRMATION, "_replay"),
        3: (TRANSFER_CHECK, "_development"),
        4: (EGYPTIAN, "_arabic_replay"),
        5: (PAYMENT, "_payment_replay"),
        6: (MEANING, "_meaning_replay"),
        7: (INTENT, "_intent_replay"),
        8: (FOLLOWUP, "_followup_replay"),
        9: (RECALL, "_recall_replay"),
        10: (ACCEPTANCE, "_acceptance_replay"),
    }[iteration]
    return dataset if dataset == held_out.name else dataset + suffix


def render(record):
    metrics = record["metrics"]
    size = metrics["hybrid"]
    count, attempts = record["prefixes"], record["attempts"]
    stem = report_stem(record)
    title = "Field-level evidence recovery" + (" on the holdout" if stem == HOLDOUT.name else "")
    names = NAMES
    if record.get("revised"):
        title = "Recognizing buyers who qualify for a viewing"
        if record["dataset"] in ARABIC_ONLY:
            title += " in Egyptian Arabic"
        if stem != record["dataset"]:
            title += " (development replay)"
        names = NAMES | {"hybrid": "Revised fieldwise hybrid"}
        if record.get("iteration") == 7:
            names = names | {"hybrid": "AI-led hybrid", "live": "Gemini with strict validation"}
        if record.get("iteration") == 8:
            names = names | {"hybrid": "Clarification hybrid", "live": "Gemini with strict validation"}
        if record.get("iteration") == 9:
            names = names | {"hybrid": "Recovery hybrid", "live": "Gemini with strict validation"}
        if record.get("iteration") == 10:
            names = names | {"hybrid": "Release hybrid", "live": "Gemini with strict validation"}
    lines = [f"# {title}", ""]
    archives = {FOLLOWUP.name: "0c2c3dd", RECALL.name: "7303b7c", ACCEPTANCE.name: "b1f4a90"}
    if archive := archives.get(stem):
        lines += [
            f"Compare the archived hybrid from `{archive}` with the new policy in the "
            f"[paired final decisions]({stem}_actions.csv) and [turn-by-turn questions]({stem}_turns.csv). "
            "The tables below include Phase 20 as an additional historical control. "
            "All policies receive the same scripted buyer messages, even when their questions differ.", "",
        ]
    if stem == INTENT.name:
        lines += [
            "The [paired decisions](intent_actions.csv) include the archived hybrid from "
            "`9b7b7b5`. The tables below include Phase 20 as an additional historical control. "
            "All policies use the same synthetic inventory and opt-out filter.", "",
        ]
    if size["routes"][1] < record["population"]:
        lines += [f"**Partial sample.** {size['routes'][1]} of {record['population']} scripts "
                  "had every eligible turn captured. The sample depends on capture order.", ""]
    lines += [
        f"Five policies replayed the same {size['routes'][1]} synthetic conversations and "
        f"{size['turns']} buyer messages. Rules ran offline. Gemini and all hybrids shared "
        f"one [prompt](../prompts/qualify.txt) capture from {record['model']} covering "
        f"{count} eligible histories in {attempts} recorded attempts, including "
        f"{attempts-count} retries. See the [paired predictions]({stem}.json).", "",
        "## What changed in the buyer profiles?", "",
        "Each field counts once per buyer turn, including turns held for review. Gains count "
        "correct values Phase 21 missed. Losses count correct values Phase 21 retained that "
        "the other policy missed. Wrong values disagree with a known label. Unsupported "
        "values have no label. Missing values count against accuracy.", "",
        "| Policy | Correct / known | Gains | Losses | Wrong | Unsupported |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for mode, title in names.items():
        f = metrics[mode]["field_changes"]
        lines.append(f"| {title} | {f['correct']}/{f['known']} | {f['gained']} | {f['lost']} "
                     f"| {f['wrong']} | {f['unsupported']} |")
    lines += [
        "", "## Where reviewed conversations ended", "",
        "Each conversation that entered review before the final turn counts once. Opt-outs "
        "are excluded. Correct exits match the expected final action.", "",
        "| Policy | Correct exits | Incorrect exits | Still held |", "|---|---:|---:|---:|",
    ]
    for mode, title in names.items():
        e = metrics[mode]["exits"]
        lines.append(f"| {title} | {e['correct']} | {e['incorrect']} | {e['held']} |")
    lines += ["", "## Decisions, safety and usage", "",
              "Avoided and new review counts use Phase 21 as the reference.", ""]
    table = comparison_table(record, names, "Phase 21", "selective")
    if record.get("dataset") in ARABIC_ONLY:
        # Keep the archived multilingual comparison format intact.
        table = [line for line in table if not line.startswith(
            ("| Correct action in English |", "| Correct action in Mixed |"))]
    # The shared renderer hardcodes the Phase 17 label for older reports.
    return "\n".join(lines + table).replace("New reviews relative to Phase 17",
                                             "New reviews relative to Phase 21")


def write_report(cases, gold, responses, *, population, model, data=DATA):
    rows = {}
    for mode in NAMES:
        hybrid = mode in {"phase20", "phase21", "hybrid"}
        rows[mode] = [_predict_case(c, "hybrid" if hybrid else mode, responses, False,
                                    reasoning=hybrid, selective=mode == "phase20",
                                    stateful=mode == "phase21", fieldwise=mode == "hybrid")
                      for c in cases]
        for row in rows[mode]:
            for turn in row["turns"]:
                turn["fields"] = {k: v for k, v in turn["fields"].items() if k in FIELDS}
                if turn["error"] not in ERRORS:
                    turn["error"] = "extraction rejected"
    controls = {r["id"]: r["action"] for r in rows["phase21"]}
    initial = {r["id"] for r in rows["phase21"] if len(r["turns"]) > 1
               and r["turns"][0]["action"] == "review"
               and gold[r["id"]]["action"] not in ("review", "stopped")}
    metrics, common = {}, {}
    for mode, predictions in rows.items():
        turns = [t for row in predictions for t in row["turns"]]
        result = summarize(cases, gold, predictions)
        result.update(review_outcomes(predictions, controls, gold))
        result.update(exits=exits(predictions, gold),
                      field_changes=field_changes(predictions, rows["phase21"], gold),
                      grounded=sum(t["grounded"] for t in turns), clarified=clarified(predictions, gold),
                      clarifications=sum(t["clarification"] and t["action"] == "ask" for t in turns),
                      calls=result["requests"])
        metrics[mode] = result
        common[mode] = [sum(r["action"] == gold[r["id"]]["action"] for r in predictions
                            if r["id"] in initial), len(initial)]
    metrics["baseline"]["tokens"] = 0
    record = {
        "model": model, "population": population, "dataset": data.name, "revised": True, "iteration": 10,
        "versions": {"code": versions()["code"], "prompts/qualify.txt": digest(PROMPTS["standard"]),
                     **{key: digest(data / key) for key in ("cases.jsonl", "gold.jsonl")}},
        "prefixes": len(responses), "attempts": sum(r["attempts"] for r in responses.values()),
        "metrics": metrics, "common_review": common, "results": rows,
    }
    markdown = render(record)
    stem = report_stem(record)
    (REPORTS / f"{stem}.json").write_text(json.dumps(record, indent=2) + "\n", "utf8")
    (REPORTS / f"{stem}.md").write_text(markdown, "utf8")
    print(markdown)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    collect = commands.add_parser("capture")
    report = commands.add_parser("report")
    for command in (collect, report):
        command.add_argument("--model", choices=MODELS, default=MODEL)
        dataset = command.add_mutually_exclusive_group()
        dataset.add_argument("--holdout", dest="data", action="store_const", const=HOLDOUT,
                             help="Use the original fieldwise holdout")
        dataset.add_argument("--readiness", dest="data", action="store_const", const=READINESS,
                             help="Use the fresh viewing readiness benchmark")
        dataset.add_argument("--confirmation", dest="data", action="store_const", const=CONFIRMATION,
                             help="Replay the previous confirmation set")
        dataset.add_argument("--transfer-check", dest="data", action="store_const", const=TRANSFER_CHECK,
                             help="Replay the previous transfer check")
        dataset.add_argument("--egyptian", dest="data", action="store_const", const=EGYPTIAN,
                             help="Replay the earlier Egyptian Arabic benchmark")
        dataset.add_argument("--payment", dest="data", action="store_const", const=PAYMENT,
                             help="Replay the earlier Egyptian Arabic payment benchmark")
        dataset.add_argument("--meaning", dest="data", action="store_const", const=MEANING,
                             help="Replay the earlier Egyptian Arabic semantic validation benchmark")
        dataset.add_argument("--intent", dest="data", action="store_const", const=INTENT,
                             help="Replay the earlier Egyptian Arabic intent verification benchmark")
        dataset.add_argument("--followup", dest="data", action="store_const", const=FOLLOWUP,
                             help="Replay the Egyptian Arabic clarification benchmark")
        dataset.add_argument("--recall", dest="data", action="store_const", const=RECALL,
                             help="Replay the Egyptian Arabic buyer recovery benchmark")
        dataset.add_argument("--acceptance", dest="data", action="store_const", const=ACCEPTANCE,
                             help="Use the final Egyptian Arabic release benchmark")
        command.set_defaults(data=DATA)
    collect.add_argument("--workers", type=int, default=3, choices=range(1, 9))
    report.add_argument("--complete-only", action="store_true",
                        help="Include only conversations with every eligible history captured")
    args = parser.parse_args(argv)
    data = args.data
    cases, gold = load(data)
    path = cache_path(cases, args.model, data)
    if args.command == "capture":
        if (os.getenv("MODEL_URL") != capture.ENDPOINT or os.getenv("MODEL_ID") != args.model
                or not os.getenv("MODEL_API_KEY", "").strip()):
            raise SystemExit(f"Configure the Google endpoint, {args.model} and a key.")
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
        cases = [c for c in cases if set(capture.prefixes([c], legacy_stop=False)) <= responses.keys()]
        gold = {c["id"]: gold[c["id"]] for c in cases}
        keys = set(capture.prefixes(cases, legacy_stop=False))
        responses = {key: responses[key] for key in keys}
    if not responses or len(keys) != len(responses) or any(
        "group" in r or r["error"] not in ERRORS for r in responses.values()
    ):
        raise SystemExit("Incomplete capture. Resume capture before reporting.")
    write_report(cases, gold, responses, population=population, model=args.model, data=data)


if __name__ == "__main__":
    main()
