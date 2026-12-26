"""Compare selective semantic fallback against rules and fixed Gemini policies."""

import json

from desk import calibration, extract
from desk.fields import Fact
from desk.route import FIELDS
from evals import capture
from evals.compare import _predict_case
from evals.dataset import load
from evals.dialogue_run import summarize
from evals.generalization_run import ERRORS, MODEL, REPORTS, clarified, common_review, comparison_table
from evals.run import ROOT, digest, versions
from evals.semantic_run import PROMPTS, paired_cache, paired_command

DATA = ROOT / "evals/adaptive"
NAMES = {"baseline": "Rules", "live": "Gemini", "phase17": "Phase 17 hybrid",
         "phase18": "Phase 18 hybrid", "hybrid": "Phase 19 hybrid"}


def cache_path(cases, name):
    return paired_cache(cases, name, DATA, REPORTS, digest)


def calibration_scores(rows, gold, constant):
    """Evaluate the pre-fallback forecast. Gold enters only after inference."""
    bands = {}
    squared = reference = 0.0
    n = 0
    for row in rows:
        previous = {}
        labels = gold[row["id"]]["turns"]
        for turn, label in zip(row["turns"], labels, strict=True):
            current = label["fields"]
            group = turn["primary_band"]
            if group is not None:
                p = turn["primary_confidence"]
                facts = [Fact(field=k, value=v, quote="redacted")
                         for k, v in turn["primary_fields"].items()]
                hit = int(calibration.target(facts, current, previous))
                bucket = bands.setdefault(group, {"p": p, "hits": 0, "n": 0})
                if bucket["p"] != p or not 0 <= p <= 1:
                    raise ValueError("Expected a single probability per band")
                bucket["hits"] += hit
                bucket["n"] += 1
                squared += (p - hit) ** 2
                reference += (constant - hit) ** 2
                n += 1
            previous = current
    error = sum(abs(b["n"] * b["p"] - b["hits"]) for b in bands.values())
    return {"n": n, "bands": bands, "constant": constant,
            "brier": squared / n if n else None, "constant_brier": reference / n if n else None,
            "ece": error / n if n else None}


def render(record):
    scores = record["calibration"]
    metrics = record["metrics"]["hybrid"]
    count = record["prefixes"]
    lines = [
        "# Adaptive routing benchmark", "",
        f"Five policies replayed {metrics['routes'][1]} synthetic conversations with "
        f"{metrics['turns']} fixed buyer turns. Each prompt ran on the same {count} eligible "
        f"histories with {record['model']}. Rules ran offline. Strict Gemini and Phase 17 "
        "used the standard prompt. Phase 18 used the semantic prompt. Phase 19 started with "
        "the standard prompt and selectively requested a second interpretation. "
        "See the [paired predictions](adaptive.json).", "",
        "| Capture | Attempts | Retries |", "|---|---:|---:|",
    ]
    for name, path in PROMPTS.items():
        attempts = record["attempts"][name]
        lines.append(f"| [{name}](../prompts/{path.name}) | {attempts} | {attempts - count} |")
    cost = metrics["fallback_tokens"]
    cost_text = ("The fallback token count is unavailable." if cost is None
                 else f"Secondary calls accounted for {cost:,} tokens.")
    lines += ["", "## Selective routing", "",
              f"Phase 19 requested {metrics['requests']} primary turns and {metrics['fallback']} "
              f"secondary interpretations, using {metrics['fallback_used']} of those fallback results. "
              f"That amounts to {metrics['requests'] + metrics['fallback']} calls before retries. "
              f"{cost_text} Phase 19 token totals include both prompts where requested. Capture counts above "
              "include all histories, even when a policy handled a turn locally.", "",
              "## Primary evidence calibration", "",
              "A success requires at least one verified decision field, agreement with the buyer’s "
              "cumulative labels for every proposed value, and coverage of every new or changed "
              "label. The forecast applies before fallback and profile merging. It does not "
              "estimate the probability of a correct final action.", ""]
    if scores["n"]:
        lines += [
            f"Across {scores['n']} scored turns, the Brier score was {scores['brier']:.4f}. "
            f"Always predicting the smoothed [historical rate](../data/calibration.json) "
            f"of {scores['constant']:.1%} scored {scores['constant_brier']:.4f}. "
            f"Expected calibration error was {scores['ece']:.1%}, weighting each band’s "
            "absolute forecast gap by its turn count. Lower is better for both metrics.", "",
            "| Evidence band | Forecast | Observed successes | Observed rate |",
            "|---|---:|---:|---:|",
        ]
        for group in calibration.BANDS:
            if b := scores["bands"].get(group):
                lines.append(f"| {group} | {b['p']:.1%} | {b['hits']}/{b['n']} | {b['hits']/b['n']:.1%} |")
    else:
        lines.append("No eligible primary forecasts were recorded.")
    lines += ["", "## Qualification results", ""]
    return "\n".join(lines + comparison_table(record, NAMES, "Phase 17", "adaptive"))


def write_report(cases, gold, captures):
    rows = {}
    metrics = {}
    for mode in NAMES:
        semantic = mode == "phase18"
        adaptive = mode == "hybrid"
        hybrid = mode in {"phase17", "phase18", "hybrid"}
        responses = captures["semantic" if semantic else "standard"]
        rows[mode] = [_predict_case(c, "hybrid" if hybrid else mode, responses, False,
                                    reasoning=hybrid, semantic=semantic, adaptive=adaptive,
                                    secondary=captures["semantic"] if adaptive else None)
                      for c in cases]
        turns = [turn for row in rows[mode] for turn in row["turns"]]
        for turn in turns:
            turn["fields"] = {k: v for k, v in turn["fields"].items() if k in FIELDS}
            if turn["error"] not in ERRORS:
                turn["error"] = "extraction rejected"
        metrics[mode] = summarize(cases, gold, rows[mode]) | {
            "grounded": sum(t["grounded"] for t in turns),
            "clarified": clarified(rows[mode], gold)}
        if adaptive:
            for key in ("fallback", "fallback_used"):
                metrics[mode][key] = sum(t[key] for t in turns)
            costs = [t["fallback_tokens"] for t in turns if t["fallback"]]
            metrics[mode]["fallback_tokens"] = None if None in costs else sum(costs)
    metrics["baseline"]["tokens"] = 0
    record = {
        "model": MODEL,
        "versions": {"code": versions()["code"], "data/calibration.json": digest(calibration.ARTIFACT),
                     **{key: digest(DATA / key) for key in ("cases.jsonl", "gold.jsonl")},
                     **{f"prompts/{path.name}": digest(path) for path in PROMPTS.values()}},
        "prefixes": len(captures["standard"]),
        "attempts": {k: sum(r["attempts"] for r in data.values()) for k, data in captures.items()},
        "metrics": metrics, "calibration": calibration_scores(rows["hybrid"], gold, calibration.base_rate()),
        "common_review": common_review(rows, gold), "results": rows,
    }
    markdown = render(record)
    (REPORTS / "adaptive.json").write_text(json.dumps(record, indent=2) + "\n", "utf8")
    (REPORTS / "adaptive.md").write_text(markdown, "utf8")
    print(markdown)


def main(argv=None):
    paired_command(argv, __doc__, lambda: load(DATA), cache_path, write_report)


if __name__ == "__main__":
    main()
