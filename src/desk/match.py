"""Compare a confirmed buyer profile with a synthetic unit in whole EGP."""

import json
from datetime import date
from pathlib import Path


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _amount(value):
    return type(value) is int and value >= 0


def _positive(value):
    return _amount(value) and value > 0


def _local_date(value):
    if not isinstance(value, str):
        return False
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def load_units(path: Path) -> dict[str, dict]:
    """Index inventory by ID without dropping duplicate records."""
    records = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(records, list):
        raise ValueError("Expected a list of units")
    units = {}
    for record in records:
        unit_id = record.get("unit_id") if isinstance(record, dict) else None
        if not _text(unit_id) or unit_id in units:
            raise ValueError(f"Invalid or duplicate unit ID {unit_id!r}")
        units[unit_id] = record
    return units


def _payment(price: int, down: int, periods: int) -> int:
    if not _amount(price) or not _amount(down) or not _positive(periods) or down > price:
        raise ValueError("Invalid payment terms")
    payment, remainder = divmod(price - down, periods)
    if remainder:
        raise ValueError("Unequal whole-pound payments")
    return payment


def margin(price: int, down: int, periods: int, cap: int) -> int:
    """Return signed headroom per payment, rejecting any need for rounding."""
    if not _amount(cap):
        raise ValueError("Invalid installment limit")
    return cap - _payment(price, down, periods)


_COMMON = {
    "district": _text,
    "bedrooms": _positive,
    "cadence": lambda value: value in ("monthly", "quarterly"),
}
PROFILE_CHECKS = {
    **_COMMON,
    "price_max": _amount,
    "down_max": _amount,
    "installment_max": _amount,
    "handover_by": _local_date,
}
_UNIT = {
    **_COMMON,
    "unit_id": _text,
    "available": lambda value: type(value) is bool,
    "price": _amount,
    "down": _amount,
    "periods": _positive,
    "handover": _local_date,
    "fees": lambda value: _amount(value) and value == 0,
    "balloon": lambda value: _amount(value) and value == 0,
    "schedule": lambda value: value == "equal",
}


def assess(profile: dict, unit: dict) -> dict:
    """Keep known mismatches visible even when other fields need review."""
    issues = [key for key, check in PROFILE_CHECKS.items() if not check(profile.get(key))]
    issues.extend(key for key, check in _UNIT.items() if not check(unit.get(key)))
    # Unknown inventory terms could change the payable balance.
    unknown = unit.keys() - _UNIT.keys()
    issues.extend(sorted(unknown))

    mismatches = []
    if unit.get("available") is False:
        mismatches.append("unavailable")
    for key in _COMMON:
        if key not in issues and unit[key] != profile[key]:
            mismatches.append(key)
    for key, limit in (("price", "price_max"), ("down", "down_max"), ("handover", "handover_by")):
        if key not in issues and limit not in issues and unit[key] > profile[limit]:
            mismatches.append(key)

    payment = None
    if not {"price", "down", "periods"}.intersection(issues):
        try:
            payment = _payment(unit["price"], unit["down"], unit["periods"])
        except ValueError:
            issues.append("payment_terms")

    headroom = None
    unsupported = {"installment_max", "cadence", "fees", "balloon", "schedule"}.intersection(issues)
    if payment is not None and not unknown and not unsupported and "cadence" not in mismatches:
        headroom = profile["installment_max"] - payment
        if headroom < 0:
            mismatches.append("installment")

    status = "review" if issues else "no_match" if mismatches else "fit"
    return {
        "status": status,
        "reasons": list(dict.fromkeys(issues + mismatches)),
        "margin_egp": None if issues else headroom,
    }
