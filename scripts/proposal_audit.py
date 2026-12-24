"""Measure model suggestions before the qualification checks, offline."""

from collections import Counter

from desk.fields import Fact
from desk.route import FIELDS
from evals.capture import checkpoints, prefixes
from evals.dataset import load
from evals.generalization_run import MODEL, REPORTS, TRANSFER, cache_path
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


def render(scores, histories):
    lines = [
        "# Gemini suggestions before validation", "",
        f"This offline audit covers {histories} eligible buyer histories from the "
        f"[transfer replay](transfer.md) using {MODEL}. Each field must appear once in the "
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
    return "\n".join(lines)


def main():
    cases, gold = load(TRANSFER)
    _, replies = checkpoints(cases, cache_path(MODEL, transfer=True), legacy_stop=False)
    report = render(audit(cases, gold, replies), len(replies))
    (REPORTS / "proposal-audit.md").write_text(report, encoding="utf8")


if __name__ == "__main__":
    main()
