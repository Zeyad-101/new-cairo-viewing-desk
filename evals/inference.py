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
            previous_hybrid: bool = False, phase11: bool = False, phase12: bool = False,
            phase13: bool = False, ai_first: bool = False, clarify: bool = False,
            reasoning: bool = False, semantic: bool = False) -> dict:
    if mode not in {"baseline", "live", "hybrid"} or not turns:
        raise ValueError("Expected baseline, live or hybrid and at least one buyer turn")
    reasoning = reasoning or semantic
    if reasoning:
        ai_first = clarify = True
    profile = {}
    history = []
    results = []
    holds = []
    saved = []
    question = None
    retried = False
    targeted = False
    for text in turns:
        start = perf_counter()
        error = None
        incomplete = False
        reply = None
        step = None
        usage = {}
        accepted = []
        if profile.get("stopped") or is_stop_request(text, legacy=legacy_stop):
            profile["stopped"] = True
            if mode != "baseline":
                usage["total_tokens"] = 0
        else:
            try:
                if mode == "hybrid" and not previous_hybrid:
                    from desk.partial import extract_partial
                    from desk.qualification import qualify

                    if clarify:
                        from desk.recovery import apply_step, plan

                        step = plan(text, history, question, retried, targeted,
                                    saved=saved if reasoning else None)
                    if not phase11 and not step and not targeted:
                        reply = interpret(text, history, question, retried, enhanced=not phase12,
                                          clarify=clarify)
                    if targeted and not step:
                        profile["review"] = True
                        incomplete = True
                    elif step:
                        from desk.risk import propose

                        if step.local is not None:
                            facts = step.local
                            usage["total_tokens"] = 0
                        else:
                            facts, incomplete = propose(text, history, usage, reasoning=reasoning,
                                                        semantic=semantic, step=step)
                        profile, accepted = apply_step(profile, text, facts, incomplete, step,
                                                      history[-1]["text"] if history else "",
                                                      reasoning=reasoning, saved=saved, semantic=semantic)
                    elif reply:
                        usage["total_tokens"] = 0
                        profile, _ = apply_reply(profile, text, reply)
                    else:
                        enhanced = not (phase11 or phase12)
                        if ai_first:
                            from desk.risk import propose

                            facts, incomplete = propose(text, history, usage, reasoning=reasoning,
                                                        allow_question=not retried, semantic=semantic)
                            step = usage.get("step")
                        elif enhanced:
                            facts, incomplete = qualify(text, history, usage, phase13=phase13)
                        else:
                            facts, incomplete = extract_partial(text, history, usage)
                        first = history[0]["text"] if len(history) == 1 else None
                        if step:
                            profile, accepted = apply_step(profile, text, facts, incomplete, step, "",
                                                           reasoning=reasoning, semantic=semantic)
                        else:
                            model_led = enhanced and not phase13 and usage.get("provider_requested", False)
                            profile, accepted = merge_partial(
                                profile, text, facts, incomplete, first=first, reasoning=reasoning,
                                semantic=semantic, links=usage.get("links", ()),
                                saved=saved, enhanced=enhanced, holds=tuple(holds), phase13=phase13,
                                model_led=model_led, assessed=usage.get("assessed", False),
                                ai_first=ai_first, clarify=clarify, clarified=question if retried else None,
                            )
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
        if step and step.asking and not profile.get("review"):
            action = "ask"
        failed = error or (incomplete and not usage.get("provider_requested"))
        if action == "review" and (targeted or (reasoning and failed)):
            profile["manual_hold"] = True
        saved = accepted
        question = route["missing_field"] if action == "ask" else None
        targeted = bool(step and step.asking and action == "ask")
        if targeted:
            from desk.prompts import question_field

            question = question_field(step.issue)
        retried = targeted or bool(reply and reply.retry)
        elapsed = (perf_counter() - start) * 1000
        profile["review"] = action == "review"
        if profile["review"]:
            holds.append(text)
        else:
            holds.clear()
        history.append({"text": text})
        results.append({
            "action": action,
            "question": question,
            "contextual": bool((reply and reply.facts and not reply.opening) or
                               (step and not step.asking and (step.local or usage.get("joint"))
                                and action != "review")),
            "clarification": retried,
            "incomplete": incomplete,
            "fields": {k: v for k, v in profile.items() if k not in {"stopped", "review", "manual_hold"}},
            "elapsed_ms": elapsed, "tokens": usage.get("total_tokens"), "error": error,
            "provider_response": usage.get("provider_response", False),
            "grounded": usage.get("grounded", False),
            "provider_requested": usage.get("provider_requested", mode == "live" and not profile.get("stopped", False)),
        })
    return {"turns": results, "action": action}
