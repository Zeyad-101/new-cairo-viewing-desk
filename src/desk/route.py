"""Deterministic next actions for confirmed buyer facts."""

from desk.match import PROFILE_CHECKS, assess

FIELDS = ("district", "bedrooms", "price_max", "down_max", "installment_max",
          "cadence", "handover_by", "wants_visit")


def decide(profile: dict, units: list[dict]) -> dict:
    result = {"action": "review", "missing_field": None, "matches": [], "assessments": {}}
    if profile.get("stopped"):
        return result | {"action": "stopped"}
    if profile.get("review"):
        return result

    for field, check in PROFILE_CHECKS.items():
        value = profile.get(field)
        if value is not None and not check(value):
            return result
    if profile.get("district") not in (None, "fifth_settlement"):
        return result
    intent = profile.get("wants_visit")
    if intent is not None and type(intent) is not bool:
        return result

    for field in FIELDS:
        if profile.get(field) is None:
            question = "installment_max" if field == "cadence" else field
            return result | {"action": "ask", "missing_field": question}

    for unit in units:
        key = unit.get("unit_id")
        if not isinstance(key, str) or key in result["assessments"]:
            return result
        result["assessments"][key] = assess(profile, unit)
    if any(item["status"] == "review" for item in result["assessments"].values()):
        return result
    result["matches"] = [key for key, item in result["assessments"].items()
                         if item["status"] == "fit"]
    if not result["matches"]:
        return result | {"action": "no_match"}
    return result | {"action": "ready" if intent else "nurture"}
