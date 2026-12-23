"""Score frozen labels independently of extraction and routing."""

from collections import Counter, defaultdict
from math import ceil, isfinite
from statistics import median

from desk.route import FIELDS


def same(expected, observed):
    return type(expected) is type(observed) and expected == observed


def accuracy(expected: list, observed: list) -> float:
    results = [same(x, y) for x, y in zip(expected, observed, strict=True) if x is not None]
    if not results:
        raise ValueError("No scorable labels")
    return sum(results) / len(results)


def score(cases, gold, predictions):
    by_id = {row["id"]: row for row in predictions}
    if not (len(predictions) == len(by_id) == len(cases) == len(gold)
            and set(by_id) == set(gold) == {case["id"] for case in cases}):
        raise ValueError("Expected one result for every conversation")

    confusion = defaultdict(lambda: defaultdict(Counter))
    failures = defaultdict(list)
    fields = {field: [0, 0] for field in FIELDS}
    invented = Counter()
    pairs = [0, 0]
    routes = [0, len(cases)]
    times, tokens = [], []
    timeouts = 0
    requests = responses = 0
    grouped = False
    for case in cases:
        cid = case["id"]
        expected, actual = gold[cid], by_id[cid]
        target, action = expected["action"], actual["action"] or "abstain"
        confusion[case["language"]][target][action] += 1
        if action == target:
            routes[0] += 1
        else:
            failures[cid].append(f"{target} → {action}")

        turns = zip(case["turns"], expected["turns"], actual["turns"], strict=True)
        for i, (_, label, prediction) in enumerate(turns, 1):
            elapsed = prediction["elapsed_ms"]
            if elapsed is None and prediction.get("grouped") and prediction.get("provider_requested"):
                grouped = True
            elif elapsed is None and prediction.get("error") and prediction.get("provider_requested"):
                pass  # Manually confirmed quota rejection with no measured latency.
            elif not isfinite(elapsed) or elapsed < 0:
                raise ValueError("Invalid elapsed time")
            else:
                times.append(elapsed)
            tokens.append(prediction["tokens"])
            requests += prediction.get("provider_requested", False)
            responses += prediction.get("provider_response", False)
            error = prediction["error"]
            problems = []
            if error:
                timeouts += error == "timeout"
                problems.append(error)
            wanted, got = label["fields"], prediction["fields"]
            for name in FIELDS:
                if wanted.get(name) is None:
                    if got.get(name) is not None:
                        invented[name] += 1
                        problems.append("extra " + name)
                else:
                    fields[name][1] += 1
                    if same(wanted[name], got.get(name)):
                        fields[name][0] += 1
                    else:
                        problems.append(name)
            pair = ("installment_max", "cadence")
            if all(wanted.get(k) is not None for k in pair):
                pairs[1] += 1
                pairs[0] += all(same(wanted[k], got.get(k)) for k in pair)
            if problems:
                failures[cid].append(f"T{i} " + ", ".join(problems))
    return {
        "confusion": confusion, "failures": failures, "fields": fields,
        "invented": invented, "pairs": pairs, "routes": routes,
        "turns": len(tokens) if grouped else len(times), "timeouts": timeouts,
        "requests": requests, "responses": responses,
        "median": None if grouped else median(times),
        "p95": None if grouped else sorted(times)[ceil(0.95 * len(times)) - 1],
        "tokens": None if None in tokens else sum(tokens),
    }
