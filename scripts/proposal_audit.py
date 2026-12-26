"""Measure model suggestions before the qualification checks, offline."""

import argparse
import json
from collections import Counter

from desk.fields import Fact
from desk.route import FIELDS
from evals.capture import checkpoints, prefixes
from evals.dataset import load
from evals.generalization_run import MODEL, REPORTS, RISK, RISK_NAMES, TRANSFER, cache_path
from evals.run import ratio


def _quoted(text, proposal):
    facts = proposal.get("facts") if isinstance(proposal, dict) else None
    if not isinstance(facts, list):
        return {}
    counts = Counter(item["field"] for item in facts
                     if isinstance(item, dict) and item.get("field") in FIELDS)
    values = {}
    for item in facts:
        try:
            fact = Fact.model_validate(item)
        except ValueError:
            continue
        if counts[fact.field] == 1 and fact.quote in text:
            values[fact.field] = fact.value
    return values


def audit(cases, gold, replies):
    if set(prefixes(cases, legacy_stop=False)) != replies.keys():
        raise ValueError("Incomplete or stale capture")
    scores = {field: Counter() for field in FIELDS}
    for case in cases:
        previous = {}
        for turns, label in zip(prefixes([case], legacy_stop=False), gold[case["id"]]["turns"]):
            record = replies[turns]
            values = _quoted(turns[-1], None if record.get("error") else record.get("proposal"))
            current = label["fields"]
            for field, score in scores.items():
                if field in current and previous.get(field) != current[field]:
                    score["changed"] += 1
                    score["matched"] += values.get(field) == current[field]
                if field in values:
                    score["proposed"] += 1
                    if field not in current:
                        score["extra"] += 1
                    elif current[field] != values[field]:
                        score["wrong"] += 1
            previous = current
    return scores


def changes(cases, gold, rows):
    """Score a field once at introduction and once per actual change."""
    counts = {mode: [0, 0] for mode in rows}
    for index, case in enumerate(cases):
        previous = {}
        for i, _ in enumerate(prefixes([case], legacy_stop=False)):
            current = gold[case["id"]]["turns"][i]["fields"]
            for field in FIELDS:
                if field not in current or previous.get(field) == current[field]:
                    continue
                for mode, predictions in rows.items():
                    row = predictions[index]
                    if row["id"] != case["id"]:
                        raise ValueError("Misaligned predictions")
                    counts[mode][0] += row["turns"][i]["fields"].get(field) == current[field]
                    counts[mode][1] += 1
            previous = current
    return counts


def render(scores, histories, profiles=None):
    stem = "risk" if profiles else "transfer"
    lines = [
        "# Gemini suggestions before validation", "",
        f"This offline audit covers {histories} eligible buyer histories from the "
        f"[{stem} replay]({stem}.md) using {MODEL}. Each field must appear once in the "
        "reply, pass the type check and quote an exact substring of the latest buyer message.", "",
        "| Field | Matched new or changed values | Proposals | Wrong value | Extra |",
        "|---|---:|---:|---:|---:|",
    ]
    for field, score in (scores | {"Total": sum(scores.values(), Counter())}).items():
        coverage = ratio([score["matched"], score["changed"]])
        lines.append(f"| {field} | {coverage} | {score['proposed']} | {score['wrong']} | {score['extra']} |")
    lines.extend([
        "", "Coverage counts each newly supplied or revised reference value on the turn it first "
        "appears or changes. The main evaluation also scores retained values on subsequent turns. "
        "Their denominators differ.", "",
        "The last three columns include repeated proposals, even when the model flags uncertainty. "
        "Wrong values disagree with the cumulative reference. Extras have no reference value for "
        "that field on that turn. A matching quote can still refer to another person or payment. "
        "These suggestions remain unverified and cannot authorize a viewing.", "",
    ])
    if profiles:
        lines.extend(["## Correct values in the profile on the same turns", "",
                      "| Pipeline | Matched new or changed values |", "|---|---:|"])
        for mode, name in RISK_NAMES.items():
            lines.append(f"| {name} | {ratio(profiles[mode])} |")
        lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--risk", action="store_true")
    risk = parser.parse_args().risk
    cases, gold = load(RISK if risk else TRANSFER)
    path = cache_path(MODEL, transfer=not risk, risk=risk)
    _, replies = checkpoints(cases, path, legacy_stop=False)
    profiles = None
    if risk:
        record = json.loads((REPORTS / "risk.json").read_text("utf8"))
        profiles = changes(cases, gold, record["results"])
    report = render(audit(cases, gold, replies), len(replies), profiles)
    name = "risk-proposals.md" if risk else "proposal-audit.md"
    (REPORTS / name).write_text(report, encoding="utf8")


if __name__ == "__main__":
    main()
