"""Collect grouped extraction proposals for the frozen qualification benchmark."""

import argparse
import hashlib
import json
import os
import re
import time
from datetime import UTC, datetime

import httpx

from desk.extract import _parse
from evals import capture, dataset
from evals.capture import CapturePaused
from evals.run import ROOT

DATA = ROOT / "evals/qualification"
PROMPT = ROOT / "prompts/extract.txt"
WRAPPER = """
Apply the instructions above independently to EACH input object. The input
maps string indexes to independent buyers. Never transfer information between
indexes. Return a single JSON object with exactly the same indexes as keys.
Each value is the requested {"facts": [...]} object for that buyer alone.
Include every index even if its facts array is empty. No other keys or prose.
"""


def plan(model, *, original=False):
    if not re.fullmatch(r"gemini-3(?:\.[678]-flash|-flash-preview)", model):
        raise CapturePaused("Expected a supported Gemini Flash model.")
    cases, _ = dataset.load(DATA)
    # Keep all branches sharing an opening together before dealing round-robin.
    openings = {}
    if original:
        # Reconstruct the original request order before the opt-out correction.
        # Only offline replay uses this branch. No labels or field predictions.
        initial = json.loads((ROOT / "reports/qualification-initial.json").read_text("utf8"))
        sizes = {r["id"]: sum(t["provider_requested"] for t in r["turns"])
                 for r in initial["results"]["live"]}
        histories = (tuple(c["turns"][:i]) for c in cases for i in range(1, sizes[c["id"]] + 1))
    else:
        histories = capture.prefixes(cases, legacy_stop=False)
    for turns in histories:
        openings.setdefault(turns[0], {})[turns] = None
    groups = [[] for _ in range(8)]
    for i, turns in enumerate(t for branch in openings.values() for t in branch):
        groups[i % len(groups)].append(turns)
    if any(len(branch) > len(groups) for branch in openings.values()):
        raise ValueError("Too many related histories to separate")
    prompt = PROMPT.read_text("utf8") + WRAPPER
    parts = [model, capture.ENDPOINT, prompt, cases, groups]
    digest = hashlib.sha256(json.dumps(parts).encode()).hexdigest()
    return prompt, groups, capture.CACHE / "grouped" / digest


def decode(response, keys):
    try:
        envelope = _parse(response.content.decode("utf8"))
        match envelope:
            case {"choices": [{"finish_reason": "stop", "message": {
                    "role": "assistant", "content": str(content)} as message}]} if not (
                        message.get("refusal") or message.get("tool_calls")):
                proposals = _parse(content)
            case _:
                raise ValueError
        if not isinstance(proposals, dict) or proposals.keys() != keys:
            raise ValueError
    except (ValueError, TypeError, RecursionError):
        raise CapturePaused("Invalid grouped model response.") from None
    usage = envelope.get("usage")
    tokens = usage.get("total_tokens") if isinstance(usage, dict) else None
    return proposals, tokens if type(tokens) is int and tokens >= 0 else None


def request(model, key, prompt, group):
    items = {str(i): {"history": turns[:-1], "current": turns[-1]}
             for i, turns in enumerate(group)}
    payload = {"model": model, "response_format": {"type": "json_object"},
               "messages": [{"role": "system", "content": prompt},
                            {"role": "user", "content": json.dumps(items, ensure_ascii=False)}]}
    start = time.perf_counter()
    for attempt in range(1, 4):
        delay = 2 ** attempt
        try:
            response = httpx.post(capture.ENDPOINT, headers={"Authorization": f"Bearer {key}"},
                                  json=payload, timeout=180)
        except httpx.TransportError:
            reason = "Transport failure"
        else:
            status = response.status_code
            if status == 200:
                proposals, tokens = decode(response, items.keys())
                return {"proposals": proposals, "tokens": tokens, "attempts": attempt,
                        "elapsed_ms": (time.perf_counter() - start) * 1000,
                        "at": datetime.now(UTC).isoformat()}
            reason = f"HTTP {status}"
            if status == 429:
                if re.search(r"per.?day|daily|limit: 0", response.text, re.I):
                    raise CapturePaused("Daily quota reached. Resume later.")
                delay = 62
            elif status < 500 and status != 408:
                raise CapturePaused(reason)
        if attempt < 3:
            time.sleep(delay)
    raise CapturePaused(f"{reason}. Resume later.")


def read(path, group):
    try:
        row = _parse(path.read_text("utf8"))
        if row["proposals"].keys() != {str(i) for i in range(len(group))}:
            raise ValueError
        return row
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
        raise ValueError("Incomplete or invalid grouped checkpoint") from None


def load_groups(model, *, last_model=None, original=False):
    _, groups, directory = plan(model, original=original)
    models = [model] * len(groups)
    if last_model:
        models[-1] = last_model
    responses = {}
    rows = []
    for i, group in enumerate(groups):
        if models[i] != model:
            _, _, directory = plan(models[i], original=original)
        row = read(directory / f"{i}.json", group)
        rows.append(row)
        for j, turns in enumerate(group):
            # A history belongs to one completed group. Retries are counted per group.
            responses[turns] = {"proposal": row["proposals"][str(j)], "error": None, "group": i + 1,
                                "tokens": None, "elapsed_ms": None, "attempts": 1, "at": row["at"]}
    tokens = [row["tokens"] for row in rows]
    if original:
        eligible = set(capture.prefixes(dataset.load(DATA)[0], legacy_stop=False))
        responses = {k: v for k, v in responses.items() if k in eligible}
    return responses, {"groups": len(groups), "histories": len(responses), "models": models,
                       "total_tokens": None if None in tokens else sum(tokens),
                       "attempts": sum(row["attempts"] for row in rows),
                       "elapsed_ms": sum(row["elapsed_ms"] for row in rows)}


def main(only=None):
    model = os.getenv("MODEL_ID", "")
    key = os.getenv("MODEL_API_KEY", "").strip()
    if os.getenv("MODEL_URL") != capture.ENDPOINT or not key or not key.isascii() or not key.isprintable():
        raise CapturePaused("Configure the Gemini endpoint and API key first.")
    prompt, groups, directory = plan(model)
    directory.mkdir(parents=True, exist_ok=True)
    for i, group in enumerate(groups):
        if only is not None and i + 1 not in only:
            continue
        path = directory / f"{i}.json"
        if path.exists():
            read(path, group)
            continue
        row = request(model, key, prompt, group)
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps(row), encoding="utf8")
        temp.replace(path)
        print(f"Captured group {i + 1}/{len(groups)}", flush=True)


if __name__ == "__main__":
    try:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--only", nargs="+", type=int, choices=range(1, 9))
        main(parser.parse_args().only)
    except (CapturePaused, ValueError, OSError) as exc:
        raise SystemExit(str(exc) if isinstance(exc, CapturePaused) else "Check dataset and cache.") from None
