"""Collect one model proposal per distinct, non-suppressed buyer prefix."""

import hashlib
import json
import os
import re
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import UTC, datetime
from functools import partial
from pathlib import Path

import httpx

from desk.extract import ReviewRequired, _live as _provider
from desk.store import is_stop_request
from evals.dataset import load
from evals.run import ROOT, digest

DATA = ROOT / "evals/challenge"
# Historical benchmarks use the original extraction prompt.
_live = partial(_provider, coverage=False)
CACHE = ROOT / "reports/.captures"
MODEL = "gemini-3.1-flash-lite"
ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"


class CapturePaused(RuntimeError):
    """A provider status that can be safely reported without the response body."""


def prefixes(cases, *, legacy_stop=True):
    for case in cases:
        prior = []
        for text in case["turns"]:
            # Reproduce the intake policy frozen before the challenge audit.
            if is_stop_request(text, legacy=legacy_stop):
                break
            prior.append(text)
            yield tuple(prior)


def request(turns, *, provider=None):
    if provider is None:
        provider = _live
    start = time.perf_counter()
    proposal = error = None
    usage = {}
    for attempt in range(1, 5):
        usage = {}
        try:
            proposal = provider(turns[-1], list(turns[:-1]), usage)
            error = None
            break
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            if status == 429:
                body = exc.response.text
                if re.search(r"per.?day|daily|limit: 0", body, re.I):
                    raise CapturePaused("Daily quota reached. Resume with the same cache.") from None
                delay = re.search(r"retry in ([\d.]+)s", body, re.I)
                if attempt == 4:
                    raise CapturePaused("Rate limit persists. Resume later.") from None
                time.sleep(float(delay[1]) + 2 if delay else 62)
                continue
            if status < 500:
                raise CapturePaused(f"Model configuration rejected (HTTP {status})") from None
            error = "provider failure"
        except httpx.TransportError as exc:
            error = "timeout" if isinstance(exc, httpx.TimeoutException) else "provider failure"
        except (ReviewRequired, ValueError, TypeError, RecursionError):
            error = "invalid model response"
            break
        if attempt < 4:
            time.sleep(2 ** attempt)
    return {"proposal": proposal, "error": error, "attempts": attempt,
            "elapsed_ms": (time.perf_counter() - start) * 1000,
            "tokens": usage.get("total_tokens"), "at": datetime.now(UTC).isoformat()}


def checkpoints(cases, path: Path, *, legacy_stop=True):
    keys = {hashlib.sha256(json.dumps(turns).encode()).hexdigest(): turns
            for turns in prefixes(cases, legacy_stop=legacy_stop)}
    results = {}
    if path.exists():
        for line in path.read_text("utf8").splitlines():
            row = json.loads(line)
            key = row.pop("key")
            if key not in keys or keys[key] in results:
                raise ValueError("Unexpected or duplicate checkpoint")
            results[keys[key]] = row
    return keys, results


def collect(cases, path: Path, workers=3, *, legacy_stop=True, provider=None):
    # Each prefix is independent. Only the coordinator writes checkpoints.
    keys, results = checkpoints(cases, path, legacy_stop=legacy_stop)
    path.parent.mkdir(parents=True, exist_ok=True)
    remaining = iter(k for k in keys if keys[k] not in results)
    submit = request if provider is None else partial(request, provider=provider)
    with path.open("a", encoding="utf8") as out, ThreadPoolExecutor(workers) as pool:
        active = {}
        failure = None
        while True:
            while failure is None and len(active) < workers:
                key = next(remaining, None)
                if key is None:
                    break
                active[pool.submit(submit, keys[key])] = key
            if not active:
                if failure is not None:
                    raise failure
                return results
            for job in wait(active, return_when=FIRST_COMPLETED).done:
                key = active.pop(job)
                try:
                    result = job.result()
                except RuntimeError as exc:
                    # Drain successful in-flight calls before pausing for quota.
                    failure = failure or exc
                    continue
                results[keys[key]] = result
                print(json.dumps({"key": key, **result}), file=out, flush=True)
                if len(results) % 10 == 0 or len(results) == len(keys):
                    print(f"Captured {len(results)}/{len(keys)}", flush=True)


def cache_path():
    parts = [MODEL, ENDPOINT, digest(DATA / "cases.jsonl"), digest(ROOT / "prompts/extract.txt"),
             digest(ROOT / "src/desk/extract.py")]
    return CACHE / (hashlib.sha256(json.dumps(parts).encode()).hexdigest() + ".jsonl")


if __name__ == "__main__":
    if (os.getenv("MODEL_ID") != MODEL or os.getenv("MODEL_URL") != ENDPOINT
            or not os.getenv("MODEL_API_KEY", "").strip()):
        raise SystemExit("Configure the Gemini challenge model, endpoint and key first.")
    cases, _ = load(DATA)
    collect(cases, cache_path())
