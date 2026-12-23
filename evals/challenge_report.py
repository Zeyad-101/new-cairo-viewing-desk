"""Score all pipelines against one completed capture. This step is offline."""

import json
from collections import Counter

from evals.capture import DATA, MODEL, cache_path, checkpoints
from evals.compare import compare
from evals.dataset import load
from evals.metrics import same, score
from evals.run import ACTIONS, LANGUAGES, ROOT, ratio, versions


NAMES = {"baseline": "Rules", "live": "Gemini", "hybrid": "Hybrid"}


def fingerprint():
    return {"code": versions()["code"], **json.loads((DATA / "hashes.json").read_text("utf8"))}


def table_row(*items):
    return "| " + " | ".join(map(str, items)) + " |"


def payment_diagnostic(cases, gold, responses):
    """Compare values before quote checks. Never pass these to the router."""
    pairs = {}
    keys = ("installment_max", "cadence")
    for case in cases:
        for i, text in enumerate(case["turns"], 1):
            label = gold[case["id"]]["turns"][i - 1]
            if not all(k in label["evidence"] and label["evidence"][k] in text for k in keys):
                continue
            reply = responses.get(tuple(case["turns"][:i]), {}).get("proposal")
            facts = reply.get("facts") if isinstance(reply, dict) else None
            values = {}
            for key in keys:
                matches = [f.get("value") for f in facts if isinstance(f, dict)
                           and f.get("field") == key] if isinstance(facts, list) else []
                values[key] = matches[0] if len(matches) == 1 else None
            pairs[f"{case['id']}/{i}"] = all(same(label["fields"][k], values[k]) for k in keys)
    return pairs


def render(cases, gold, record):
    stats = {}
    rows = record["results"]
    expected = Counter(gold[c["id"]]["action"] for c in cases)
    lines = [
        "# Midan qualification challenge", "",
        f"On {record['date']} UTC, three pipelines processed {len(cases)} new synthetic conversations "
        f"({sum(len(c['turns']) for c in cases)} turns). The model was `{record['model']}`. "
        "The messages include colloquial Egyptian Arabic, English and mixed language. "
        "The same number of buyers in each group have each expected action.", "",
        "## Accuracy and workload", "",
        "| Pipeline | Correct action | Exact amount + frequency | Correctly ready | False ready | Sent to review |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for mode, name in NAMES.items():
        result = stats[mode] = score(cases, gold, rows[mode])
        ready = [gold[r["id"]]["action"] == "ready" for r in rows[mode] if r["action"] == "ready"]
        lines.append(table_row(name, ratio(result["routes"]), ratio(result["pairs"]),
                               f"{sum(ready)}/{expected['ready']}", ready.count(False),
                               sum(r["action"] == "review" for r in rows[mode])))
    lines += ["", "Correctly ready counts buyers who qualified for an offer and were recognized. "
              "False ready counts offers the system would recommend to an ineligible buyer. "
              "A consultant still has to approve an offer.", "",
              "| Pipeline | Arabic | English | Mixed | Extra values |", "|---|---:|---:|---:|---:|"]
    for mode, name in NAMES.items():
        result = stats[mode]
        per_language = []
        for language in LANGUAGES:
            matrix = result["confusion"][language]
            per_language.append(ratio([sum(matrix[x][x] for x in ACTIONS),
                                       sum(sum(row.values()) for row in matrix.values())]))
        lines.append(table_row(name, *per_language, sum(result["invented"].values())))
    lines += ["", "Extra values count nonempty predictions for missing labels across the eight cumulative "
              "buyer fields after validation. Rejected model output is excluded from this count.", "",
              "## Confirmed buyer details", "",
              "Each turn with a definite label counts once per field. A missing value counts as a miss. "
              "After a review decision the profile retains its previous confirmed values.", "",
              "| Field | Rules | Gemini | Hybrid |", "|---|---:|---:|---:|"]
    for field in stats["baseline"]["fields"]:
        lines.append(table_row(field, *(ratio(stats[mode]["fields"][field]) for mode in NAMES)))
    pairs = record["payment_diagnostic"]
    lines += ["", f"Before validation, Gemini proposed both correct payment values on "
              f"{sum(pairs.values())} of {len(pairs)} turns where both labeled quotes appeared in "
              "the current message. This narrower check ignores quote quality and other fields. "
              "Midan rejects an entire turn when one fact lacks support. A previous review also "
              "prevents later updates. The gap shows why extracting the right numbers alone is "
              "insufficient for qualification.", "",
              "## Provider use and estimated turn latency", "",
              "| Pipeline | Parsed replies / requested | Tokens reported | Final timeouts | Median | p95 |",
              "|---|---:|---:|---:|---:|---:|"]
    for mode, name in NAMES.items():
        result = stats[mode]
        known = sum(t["tokens"] or 0 for row in rows[mode] for t in row["turns"])
        lines.append(table_row(name, f"{result['responses']}/{result['requests']}",
                               f"{known:,}" if mode != "baseline" else "0", result["timeouts"],
                               f"{result['median']:.2f} ms", f"{result['p95']:.2f} ms"))
    lines += ["", f"The capture requested each unique eligible history and logged {record['retries']} retries. "
              "When both pipelines needed Gemini, "
              "they used the same captured proposal, including any failure. Hybrid request counts show "
              "how often it would call the model on its own. Tokens and timeouts cover final attempts only. "
              "The latency estimate adds observed model time including retries to local processing. "
              "It excludes the browser, orchestration and database.", ""]
    failures = [(r["id"], i, t["error"]) for r in rows["live"]
                for i, t in enumerate(r["turns"], 1)
                if t["provider_requested"] and not t["provider_response"]]
    for cid, i, error in failures:
        lines.append(f"- `{cid}` turn {i} returned no usable response ({error}).")
    if any(error == "daily quota (HTTP 429)" for _, _, error in failures):
        lines.extend(["", "The quota rejection was recorded manually after confirmation. Its timing "
                      "and prior retry count were unavailable and are excluded. All failed turns "
                      "remain in the accuracy scores and route to review."])
    lines += ["",
              "## How to read the comparison", "",
              "Each pipeline starts with an empty profile and uses the same inventory and router. "
              "Rules uses the original extractor. Gemini proposes facts for every eligible turn. "
              "Hybrid checks the local extraction first and uses a broader evidence vocabulary. "
              "All three use the same local stop detector. Differences measure the full pipelines, "
              "including validation. They cannot isolate the effect of the model alone.", "",
              "Each conversation contributes one final action. Every turn where both payment fields "
              "are definite contributes one pair. Both values must match, including after a correction. "
              "Review counts as a miss if a definite different action was expected. "
              "Some scenarios recur across languages. This balanced challenge does not estimate "
              "production prevalence or sales performance.", "",
              "## Opt-out audit", "",
              "The tables above use the original intake policy. It missed several requests to end "
              "contact, so those synthetic turns could reach the provider. We expanded English and "
              "Egyptian Arabic stop detection after seeing these examples. The replay below uses "
              "that fix on the same data. It is a regression check, not independent evidence of accuracy.", "",
              "| Pipeline | Original stops caught | Updated stops caught | Updated final actions correct | Updated model requests |",
              "|---|---:|---:|---:|---:|"]
    for mode, name in NAMES.items():
        updated = record["updated"][mode]
        stops = sum(r["action"] == gold[r["id"]]["action"] == "stopped" for r in rows[mode])
        lines.append(table_row(name, f"{stops}/{expected['stopped']}",
                               f"{updated['stops']}/{expected['stopped']}",
                               ratio(updated["routes"]), updated["requests"]))
    lines += ["",
              "## Routing disagreements", "",
              "Cases where at least one pipeline missed the expected final action. "
              "See [predictions](challenge.json) for per-turn fields, errors and provider use.", "",
              "| Case | Expected | Rules | Gemini | Hybrid |", "|---|---|---|---|---|"]
    for index, c in enumerate(cases):
        correct = gold[c["id"]]["action"]
        actual = [rows[mode][index]["action"] for mode in NAMES]
        if any(action != correct for action in actual):
            lines.append(table_row(c["id"], correct, *actual))
    return "\n".join(lines) + "\n"


def main():
    cases, gold = load(DATA)
    keys, responses = checkpoints(cases, cache_path())
    if len(responses) != len(keys) or not any(r["error"] is None for r in responses.values()):
        raise SystemExit("Complete the Gemini capture first")
    updated = {}
    for mode, predictions in compare(cases, gold, responses, legacy_stop=False,
                                     previous_hybrid=True).items():
        stats = score(cases, gold, predictions)
        updated[mode] = {"routes": stats["routes"], "requests": stats["requests"],
                         "stops": sum(r["action"] == gold[r["id"]]["action"] == "stopped"
                                      for r in predictions)}
    record = {"version": fingerprint(), "model": MODEL, "updated": updated,
              "payment_diagnostic": payment_diagnostic(cases, gold, responses),
              "date": min(r["at"] for r in responses.values() if r["at"])[:10],
              "retries": sum(r["attempts"] - 1 for r in responses.values()),
              "results": compare(cases, gold, responses, previous_hybrid=True)}
    markdown = render(cases, gold, record)
    folder = ROOT / "reports"
    (folder / "challenge.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", "utf8")
    (folder / "challenge.md").write_text(markdown, "utf8")


if __name__ == "__main__":
    main()
