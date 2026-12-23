from desk.store import Event, accept
from desk.visits import approve, reserve


def _open_desk(client, monkeypatch):
    monkeypatch.setenv("SESSION_SECRET", "test-only")
    client.get("/")
    return client.post("/start", data={"role": "consultant", "token": client.cookies["entry_csrf"]})


def test_booking_followup_needs_review_without_requalification(client, ready, slot_ids, monkeypatch):
    offer = approve("one", ready("one"), "A", slot_ids[:1], "Dina")
    reserve("pick", "one", offer["offer_id"], slot_ids[0])
    accept(Event(event_id="change", conversation_id="one", text="Can I change the time?"))

    inbox = _open_desk(client, monkeypatch)
    assert 'data-status="review"' in inbox.text
    assert "Review follow-up" in inbox.text
    assert "Queued" not in inbox.text
    page = client.get("/desk/one")
    assert "Review follow-up" in page.text
    assert page.context["item"]["status"] == "booked"
    assert page.context["item"]["booking"]["slot_id"] == slot_ids[0]
    assert "Recheck eligibility" not in page.text


def test_stopped_inquiry_is_not_queued(client, monkeypatch):
    accept(Event(event_id="stop", conversation_id="one", text="STOP"))
    inbox = _open_desk(client, monkeypatch)
    assert "Contact stopped" in inbox.text
    assert "Queued" not in inbox.text


def test_inbox_prioritizes_overdue_then_time_since_latest_turn(db):
    for cid, minutes in [("recent", 4), ("older", 33), ("due", 2)]:
        accept(Event(event_id=cid, conversation_id=cid, text=cid))
        db.execute(
            "UPDATE events SET received_at = now() - %s * interval '1 minute' WHERE event_id = %s",
            (minutes, cid),
        )
    db.execute("UPDATE conversations SET due_at = now() - interval '1 minute' WHERE id = 'due'")
    accept(Event(event_id="reply", conversation_id="older", text="new reply"))

    from desk.queries import inbox

    rows = inbox()
    assert [(r["id"], r["overdue"]) for r in rows] == [
        ("due", True), ("recent", False), ("older", False)
    ]
    assert rows[1]["age"] == "4m"
    assert rows[2]["last_text"] == "new reply"


def test_detail_links_evidence_to_ordered_events_and_explains_payment(ready):
    revision = ready("buyer")
    accept(Event(event_id="other", conversation_id="other", text="private"))

    from desk.queries import detail

    assert detail("missing") is None
    row = detail("buyer")
    assert row["revision"] == revision
    assert row["mode"] == "replay"
    assert row["pending"] is False
    assert [e["sequence"] for e in row["events"]] == [1, 2]
    assert row["facts"]["installment_max"] == {
        "event_id": row["events"][1]["event_id"], "value": 280000, "evidence": "٢٨٠ ألف"
    }
    units = {unit["unit_id"]: unit for unit in row["units"]}
    assert units["A"]["payment"] == 275625
    assert units["A"]["status"] == "fit"
    assert units["B"]["payment"] == 315000
    assert units["B"]["margin_egp"] == -35000
    assert units["B"]["reasons"] == ["installment"]
    assert detail("other")["pending"] is True


def test_detail_preserves_payment_when_corrected_price_cap_rules_unit_out(ready, db):
    ready("buyer")
    db.execute(
        """INSERT INTO facts (event_id, field, value, evidence, revision)
           SELECT event_id, 'price_max', '9000000', '9 million', sequence
           FROM events WHERE conversation_id = 'buyer' AND sequence = 2"""
    )
    from desk.queries import detail

    row = detail("buyer")
    assert row["facts"]["price_max"]["evidence"] == "9 million"
    unit = next(unit for unit in row["units"] if unit["unit_id"] == "A")
    assert "price" in unit["reasons"]
    assert unit["payment"] == 275625


def test_detail_filters_taken_slots_and_invalidated_offers(ready, slot_ids):
    first, second = slot_ids[:2]
    offer = approve("one", ready("one"), "A", [first, second], "Omar")
    other = approve("two", ready("two"), "A", [first], "Mona")
    reserve("pick", "two", other["offer_id"], first)

    from desk.queries import detail

    row = detail("one")
    assert row["offer_id"] == offer["offer_id"]
    assert first not in {s["id"] for s in row["slots"]}
    assert [s["id"] for s in row["offered_slots"]] == [second]
    assert "14:00 Cairo" in row["offered_slots"][0]["label"]
    assert row["booking"] is None
    booked = detail("two")
    assert booked["booking"]["slot_id"] == first
    assert [m["kind"] for m in booked["transcript"]] == ["buyer", "buyer", "offer", "confirmation"]
    assert all("Cairo" in m["at"] for m in booked["transcript"])
    accept(Event(event_id="change", conversation_id="one", text="Can I change the time?"))
    assert detail("one")["offer_id"] is None
    assert detail("one")["offered_slots"] == []
