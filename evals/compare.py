"""Compare independent predictions using the same captured provider attempts."""

from unittest.mock import patch

from desk.extract import ModelTimeout, ReviewRequired
from evals.inference import predict


def _predict_case(case, mode, responses, legacy_stop, *, previous_hybrid=False, phase11=False,
                  phase12=False, phase13=False, ai_first=False, clarify=False, reasoning=False,
                  semantic=False, adaptive=False, secondary=None, selective=False, stateful=False,
                  fieldwise=False):
    latency = {}
    expected_semantic = semantic

    def captured(text, prior, usage, *, semantic=False):
        if not adaptive and semantic != expected_semantic:
            raise RuntimeError("Wrong prompt selected for replay")
        key = (*prior, text)
        source = secondary if adaptive and semantic else responses
        record = source.get(key) if source is not None else None
        if not isinstance(record, dict) or not {"proposal", "error", "elapsed_ms", "tokens"} <= record.keys():
            # A KeyError would be converted into a review by the extractor.
            raise RuntimeError(f"Missing capture for {case['id']} turn {len(key)}")
        previous, duration = latency.get(len(prior), 0), record["elapsed_ms"]
        latency[len(prior)] = None if previous is None or duration is None else previous + duration
        if usage is not None:
            usage["total_tokens"] = record["tokens"]
            usage["provider_response"] = record["error"] is None
        if record["error"] == "timeout":
            raise ModelTimeout("Model request timed out")
        if record["error"] is not None:
            raise ReviewRequired(record["error"])
        return record["proposal"]

    with patch("desk.extract._live", captured):
        prediction = predict(case["turns"], mode, legacy_stop=legacy_stop,
                             previous_hybrid=previous_hybrid, phase11=phase11, phase12=phase12,
                             phase13=phase13, ai_first=ai_first, clarify=clarify, reasoning=reasoning,
                             semantic=semantic, adaptive=adaptive, selective=selective, stateful=stateful,
                             fieldwise=fieldwise)
    for index, elapsed in latency.items():
        turn = prediction["turns"][index]
        turn["elapsed_ms"] = None if elapsed is None else turn["elapsed_ms"] + elapsed
    return {"id": case["id"], **prediction}


def compare(cases, gold, responses, *, legacy_stop=True, previous_hybrid=False, phase11=False,
            phase12=False, phase13=False):
    """Return raw predictions. Only check label alignment before inference."""
    if len(cases) != len(gold) or {case["id"] for case in cases} != set(gold):
        raise ValueError("Expected one label per conversation")
    return {
        mode: [_predict_case(case, mode, responses, legacy_stop,
                             previous_hybrid=previous_hybrid, phase11=phase11, phase12=phase12,
                             phase13=phase13) for case in cases]
        for mode in ("baseline", "live", "hybrid")
    }
