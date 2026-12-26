"""Measure whether targeted questions prevent unnecessary reviews."""

import json

from desk import calibration, extract
from desk.route import FIELDS
from evals import capture
from evals.compare import _predict_case
from evals.dataset import load
from evals.dialogue_run import summarize
from evals.generalization_run import ERRORS, MODEL, REPORTS, clarified, common_review, comparison_table
from evals.run import ROOT, digest, versions
from evals.semantic_run import PROMPTS, paired_cache, paired_command

DATA = ROOT / "evals/selective"
NAMES = {"baseline": "Rules", "live": "Gemini", "phase17": "Phase 17 hybrid",
         "phase19": "Phase 19 hybrid", "hybrid": "Phase 20 hybrid"}


def cache_path(cases, name):
    return paired_cache(cases, name, DATA, REPORTS, digest)


def review_outcomes(rows, controls, gold):
    """Compare final decisions to the same fixed set of Phase 17 reviews."""
    correct = incorrect = added = required = retained = 0
    for row in rows:
        key, action = row["id"], row["action"]
        expected = gold[key]["action"]
        if expected == "review":
            required += 1
            retained += action == "review"
        if controls[key] == "review" and action != "review":
            correct += action == expected
            incorrect += action != expected
        elif controls[key] != "review" and action == "review":
            added += 1
    return {"avoided_correct": correct, "avoided_incorrect": incorrect,
            "added": added, "required_review": [retained, required]}


def render(record):
    metrics = record["metrics"]
    count = record["prefixes"]
    prior, new = metrics["phase19"], metrics["hybrid"]
    lines = [
        "# Selective clarification benchmark", "",
        f"Five policies replayed {new['routes'][1]} synthetic conversations with {new['turns']} "
        f"buyer turns. Rules ran offline. Strict Gemini and all hybrids shared the standard "
        f"responses from {record['model']}. Only Phase 19 could request the semantic prompt "
        "as a second opinion. See the [paired predictions](selective.json).", "",
        f"Each prompt ran on the same {count} eligible histories. The capture totals include "
        "all attempts, even when a policy handled a turn locally.", "",
        "| Capture | Attempts | Retries |", "|---|---:|---:|",
    ]
    for name, path in PROMPTS.items():
        attempts = record["attempts"][name]
        lines.append(f"| [{name}](../prompts/{path.name}) | {attempts} | {attempts-count} |")
    tokens = prior["fallback_tokens"]
    cost = f"{tokens:,} tokens" if tokens is not None else "an unknown number of tokens"
    lines += [
        "", f"Phase 19 requested {prior['fallback']} additional interpretations, accepted "
        f"{prior['fallback_used']} and spent {cost} on those secondary calls. Its model call "
        "and token totals include both passes.", "",
        "## Reviews and decisions", "",
        f"Of {metrics['phase17']['reviews']} conversations that ended in review under Phase 17, "
        f"Phase 20 moved {new['avoided_correct']} to the correct action and "
        f"{new['avoided_incorrect']} to an incorrect action. It added {new['added']} new reviews. "
        "Required reviews are conversations labeled for a consultant. An avoided review counts "
        "as correct only when the final action matches the label.", "",
    ]
    return "\n".join(lines + comparison_table(record, NAMES, "Phase 17", "selective"))


def write_report(cases, gold, captures):
    rows = {}
    for mode in NAMES:
        adaptive = mode == "phase19"
        hybrid = mode in {"phase17", "phase19", "hybrid"}
        rows[mode] = [_predict_case(c, "hybrid" if hybrid else mode, captures["standard"], False,
                                    reasoning=hybrid, adaptive=adaptive, selective=mode == "hybrid",
                                    secondary=captures["semantic"] if adaptive else None)
                      for c in cases]
    controls = {r["id"]: r["action"] for r in rows["phase17"]}
    metrics = {}
    for mode, predictions in rows.items():
        turns = [turn for row in predictions for turn in row["turns"]]
        for turn in turns:
            turn["fields"] = {k: v for k, v in turn["fields"].items() if k in FIELDS}
            if turn["error"] not in ERRORS:
                turn["error"] = "extraction rejected"
        result = summarize(cases, gold, predictions)
        result.update(review_outcomes(predictions, controls, gold))
        result.update(grounded=sum(t["grounded"] for t in turns),
                      clarified=clarified(predictions, gold),
                      clarifications=sum(t["clarification"] and t["action"] == "ask" for t in turns),
                      calls=result["requests"])
        if mode == "phase19":
            for key in ("fallback", "fallback_used"):
                result[key] = sum(t[key] for t in turns)
            costs = [t["fallback_tokens"] for t in turns if t["fallback"]]
            result["fallback_tokens"] = None if None in costs else sum(costs)
            result["calls"] += result["fallback"]
        metrics[mode] = result
    metrics["baseline"]["tokens"] = 0
    record = {
        "model": MODEL,
        "versions": {"code": versions()["code"], "data/calibration.json": digest(calibration.ARTIFACT),
                     **{key: digest(DATA / key) for key in ("cases.jsonl", "gold.jsonl")},
                     **{f"prompts/{path.name}": digest(path) for path in PROMPTS.values()}},
        "prefixes": len(captures["standard"]),
        "attempts": {k: sum(r["attempts"] for r in data.values()) for k, data in captures.items()},
        "metrics": metrics, "common_review": common_review(rows, gold), "results": rows,
    }
    markdown = render(record)
    (REPORTS / "selective.json").write_text(json.dumps(record, indent=2) + "\n", "utf8")
    (REPORTS / "selective.md").write_text(markdown, "utf8")
    print(markdown)


def main(argv=None):
    paired_command(argv, __doc__, lambda: load(DATA), cache_path, write_report)


if __name__ == "__main__":
    main()
