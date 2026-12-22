from pathlib import Path

import pytest

from desk.history import record_turn
from desk.fields import Fact
from desk.match import load_units
from desk.route import decide


def payment(amount, correction=False):
    return [
        Fact(field="installment_max", value=amount, quote=f"{amount // 1000}k",
             explicit_correction=correction),
        Fact(field="cadence", value="quarterly", quote="quarterly"),
    ]


def send(client, event, key, text):
    payload = event | {"event_id": key, "text": text}
    assert client.post("/internal/events", json=payload).status_code == 202


@pytest.mark.parametrize("explicit", [True, False])
def test_change_is_auditable(client, db, event, explicit):
    send(client, event, "a", "280k quarterly")
    first = record_turn(db, "a", payment(280000))
    assert first["installment_max"] == 280000
    assert first["wants_visit"] is None
    send(client, event, "b", ("actually " if explicit else "") + "250k quarterly")
    updated = record_turn(db, "b", payment(250000, explicit))
    assert updated["installment_max"] == (250000 if explicit else 280000)
    assert updated["review"] is not explicit
    rows = db.execute("SELECT evidence, revision FROM facts WHERE field='installment_max' ORDER BY revision").fetchall()
    assert rows == ([("280k", 1), ("250k", 2)] if explicit else [("280k", 1)])


def test_forged_evidence_and_late_worker(client, db, event):
    send(client, event, "a", "280k quarterly")
    assert record_turn(db, "a", payment(250000))["review"]
    send(client, event, "stop", "stop contacting me")
    assert record_turn(db, "a", payment(280000))["stopped"]
    assert db.execute("SELECT count(*) FROM facts").fetchone()[0] == 0


def test_correction_cannot_inherit_a_frequency(client, db, event):
    send(client, event, "a", "280k quarterly")
    record_turn(db, "a", payment(280000))
    send(client, event, "b", "actually 250k")
    result = record_turn(db, "b", payment(250000, True)[:1])
    assert result["review"]
    assert result["installment_max"] == 280000


def test_arabic_inquiry_then_english_correction(client, db, event):
    units = list(load_units(Path(__file__).parents[1] / "data/units.json").values())
    send(client, event, "a", event["text"])
    facts = [
        Fact(field=field, value=value, quote=quote)
        for field, value, quote in [
            ("district", "fifth_settlement", "التجمع"),
            ("bedrooms", 2, "غرفتين"),
            ("price_max", 10_000_000, "١٠ مليون"),
            ("down_max", 1_000_000, "مليون مقدم"),
            ("handover_by", "2028-12-31", "قبل ٢٠٢٩"),
            ("wants_visit", True, "ينفع أعاين السبت"),
            ("visit_preference", "saturday", "السبت"),
        ]
    ]
    initial = record_turn(db, "a", facts)
    assert initial["visit_preference"] == "saturday"
    assert decide(initial, units)["missing_field"] == "installment_max"

    send(client, event, "b", "٢٨٠ ألف كل ٣ شهور بالكتير.")
    confirmed = record_turn(db, "b", [
        Fact(field="installment_max", value=280000, quote="٢٨٠ ألف"),
        Fact(field="cadence", value="quarterly", quote="كل ٣ شهور"),
    ])
    assert decide(confirmed, units)["matches"] == ["A"]

    send(client, event, "c", "actually 250k quarterly")
    corrected = record_turn(db, "c", payment(250000, True))
    assert decide(corrected, units)["action"] == "no_match"
    assert record_turn(db, "a", facts) == corrected
    assert record_turn(db, "c", payment(250000, True)) == corrected
    assert db.execute("SELECT count(*) FROM facts").fetchone()[0] == 11
