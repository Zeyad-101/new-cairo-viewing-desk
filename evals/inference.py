"""One independent buyer conversation, without database or messaging side effects."""

from pathlib import Path
from time import perf_counter

from desk.extract import ModelTimeout, ReviewRequired, extract
from desk.dialogue import apply_reply, interpret
from desk.history import apply_turn, merge_partial
from desk.match import load_units
from desk.route import decide
from desk.store import is_stop_request
from evals.baseline import baseline

_UNITS = Path(__file__).resolve().parents[1] / "data" / "units.json"


def predict(turns: list[str], mode: str, *, legacy_stop: bool = False,
            previous_hybrid: bool = False, phase11: bool = False) -> dict:
    if mode not in {"baseline", "live", "hybrid"} or not turns:
        raise ValueError("Expected baseline, live or hybrid and at least one buyer turn")
    profile = {}
    history = []
    results = []
    question = None
    retried = False
    for text in turns:
        start = perf_counter()
        error = None
        incomplete = False
        reply = None
        usage = {}
        if profile.get("stopped") or is_stop_request(text, legacy=legacy_stop):
            profile["stopped"] = True
            if mode != "baseline":
                usage["total_tokens"] = 0
        else:
            try:
                if mode == "hybrid" and not previous_hybrid:
                    from desk.partial import extract_partial

                    if not phase11:
                        reply = interpret(text, history, question, retried)
                    if reply:
                        usage["total_tokens"] = 0
                        profile, _ = apply_reply(profile, text, reply)
                    else:
                        facts, incomplete = extract_partial(text, history, usage)
                        first = history[0]["text"] if len(history) == 1 else None
                        profile, _ = merge_partial(profile, text, facts, incomplete, first=first,
                                                   clarified=question if retried else None)
                else:
                    facts = (baseline(text) if mode == "baseline"
                             else extract(text, history, mode, usage=usage))
                    profile = apply_turn(profile, text, facts, hybrid=mode == "hybrid")
            except ReviewRequired as exc:
                error = "timeout" if isinstance(exc, ModelTimeout) else str(exc)
                profile["review"] = True
        units = [] if profile.get("stopped") or profile.get("review") else list(load_units(_UNITS).values())
        route = decide(profile, units)
        action = route["action"]
        question = route["missing_field"] if action == "ask" else None
        retried = bool(reply and reply.retry)
        elapsed = (perf_counter() - start) * 1000
        profile["review"] = action == "review"
        history.append({"text": text})
        results.append({
            "action": action,
            "question": question,
            "contextual": bool(reply and reply.facts and not reply.opening),
            "clarification": retried,
            "incomplete": incomplete,
            "fields": {k: v for k, v in profile.items() if k not in {"stopped", "review"}},
            "elapsed_ms": elapsed, "tokens": usage.get("total_tokens"), "error": error,
            "provider_response": usage.get("provider_response", False),
            "provider_requested": usage.get("provider_requested", mode == "live" and not profile.get("stopped", False)),
        })
    return {"turns": results, "action": action}
