"""Exercise the live worker with provider proposals at the inventory boundary."""

import pytest

from desk.store import Event, accept
from desk.worker import drain


@pytest.mark.parametrize("price,down,installment,mutation", [
    (9_800_000, 980_000, 275_625, None),
    (9_799_999, 980_000, 275_625, "price_max"),
    (9_800_000, 979_999, 275_625, "down_max"),
    (9_800_000, 980_000, 275_624, "installment_max"),
    (9_800_000, 980_000, 275_625, "swap"),
    (9_800_000, 980_000, 275_625, "cadence"),
])
def test_model_cannot_make_an_unaffordable_listing_fit(db, monkeypatch, price, down, installment, mutation):
    # Only A fits a two-bedroom request at this deadline and quarterly limit.
    text = (
        f"طلب شراء شقة في التجمع الخامس على أوضتين، عندي {price} سقف السعر، "
        f"شايل {down} للمقدم، القسط اللي يناسبني {installment} كل ثلاثة شهور، "
        "أستلم لحد آخر ٢٠٢٨، ياريت تحددولي ميعاد أعاين فيه؟"
    )
    evidence = {
        "district": ("fifth_settlement", "التجمع الخامس"), "bedrooms": (2, "أوضتين"),
        "price_max": (price, str(price)), "down_max": (down, str(down)),
        "installment_max": (installment, str(installment)), "cadence": ("quarterly", "كل ثلاثة شهور"),
        "handover_by": ("2028-12-31", "آخر ٢٠٢٨"), "wants_visit": (True, "ميعاد أعاين"),
    }
    if mutation == "swap":
        evidence["down_max"], evidence["installment_max"] = evidence["installment_max"], evidence["down_max"]
    elif mutation == "cadence":
        evidence["cadence"] = ("monthly", "كل ثلاثة شهور")
    elif mutation:
        amount, quote = evidence[mutation]
        evidence[mutation] = (amount + 1, quote)
    facts = [{"field": key, "value": value, "quote": quote, "explicit_correction": False}
             for key, (value, quote) in evidence.items()]
    monkeypatch.setenv("EXTRACT_MODE", "hybrid")
    monkeypatch.setenv("HYBRID_POLICY", "fieldwise")
    monkeypatch.setattr("desk.extract._live", lambda *_: {"facts": facts, "unresolved": False})
    accept(Event(event_id="request", conversation_id="buyer", text=text))
    drain(1)
    status, = db.execute("SELECT status FROM conversations").fetchone()
    if mutation is None:
        assert status == "ready"
    else:
        assert status != "ready"
    for field, value in db.execute("SELECT field, value FROM facts"):
        if field in {"price_max", "down_max", "installment_max", "cadence"}:
            assert value == {"price_max": price, "down_max": down, "installment_max": installment,
                             "cadence": "quarterly"}[field]
