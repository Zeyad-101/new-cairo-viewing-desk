"""One independent buyer conversation, without database or messaging side effects."""

from pathlib import Path
from time import perf_counter

from desk.extract import ModelTimeout, ReviewRequired, extract
from desk.history import apply_turn
from desk.match import load_units
from desk.route import decide
from desk.store import is_stop_request
from evals.baseline import baseline

_UNITS = Path(__file__).resolve().parents[1] / "data" / "units.json"


def predict(turns: list[str], mode: str) -> dict:
    if mode not in {"baseline", "live"} or not turns:
        raise ValueError("Expected baseline or live and at least one buyer turn")
    profile = {}
    history = []
    results = []
    for text in turns:
        start = perf_counter()
        error = None
        usage = {}
        if profile.get("stopped") or is_stop_request(text):
            profile["stopped"] = True
            if mode == "live":
                usage["total_tokens"] = 0
        else:
            try:
                facts = (baseline(text) if mode == "baseline"
                         else extract(text, history, "live", usage=usage))
            except ReviewRequired as exc:
                error = "timeout" if isinstance(exc, ModelTimeout) else str(exc)
                profile["review"] = True
            else:
                profile = apply_turn(profile, text, facts)
        units = [] if profile.get("stopped") or profile.get("review") else list(load_units(_UNITS).values())
        action = decide(profile, units)["action"]
        elapsed = (perf_counter() - start) * 1000
        profile["review"] = action == "review"
        history.append({"text": text})
        results.append({
            "fields": {k: v for k, v in profile.items() if k not in {"stopped", "review"}},
            "elapsed_ms": elapsed, "tokens": usage.get("total_tokens"), "error": error,
            "provider_response": usage.get("provider_response", False),
            "provider_requested": mode == "live" and not profile.get("stopped", False),
        })
    return {"turns": results, "action": action}
