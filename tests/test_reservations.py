from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from desk import visits
from desk.store import Event, accept


@pytest.fixture
def offer(ready, slot_ids):
    return visits.approve("c1", ready("c1"), "A", slot_ids[:2], "Mona")["offer_id"]


def test_approval_is_revision_bound_and_emits_only_chosen_cairo_times(db, ready, slot_ids):
    revision = ready("c1")
    with pytest.raises(visits.SlotConflict):
        visits.approve("c1", revision - 1, "A", slot_ids, "Mona")
    offer = visits.approve("c1", revision, "A", slot_ids[:2], "Mona")["offer_id"]
    with pytest.raises(visits.SlotConflict):
        visits.approve("c1", revision, "A", slot_ids, "Mona")
    assert db.execute(
        """SELECT c.status, c.revision, o.revision, o.unit_id, o.agent
           FROM conversations c JOIN offers o ON o.conversation_id = c.id WHERE o.id = %s""",
        (offer,),
    ).fetchone() == ("offered", revision + 1, revision + 1, "A", "Mona")
    [(key, body)] = db.execute(
        "SELECT dedupe_key, body FROM messages WHERE kind = 'offer'"
    ).fetchall()
    assert key == f"offer/{offer}"
    for sid, local in db.execute(
        """SELECT id, to_char(starts_at AT TIME ZONE 'Africa/Cairo', 'YYYY-MM-DD HH24:MI')
           FROM slots WHERE unit_id = 'A'"""
    ):
        assert (local in body) == (sid in slot_ids[:2])


def test_approval_rechecks_facts_pending_messages_and_slot_set(db, ready, slot_ids):
    revision = ready("c1")
    foreign = db.execute("SELECT id FROM slots WHERE unit_id = 'B' LIMIT 1").fetchone()[0]
    for invalid in ([], [slot_ids[0]] * 2, [slot_ids[0], "missing"], [foreign]):
        with pytest.raises(visits.SlotConflict):
            visits.approve("c1", revision, "A", invalid, "Mona")
    with pytest.raises(visits.SlotConflict):
        visits.approve("c1", revision, "B", [foreign], "Mona")
    db.execute("UPDATE facts SET value = 'false' WHERE field = 'wants_visit'")
    with pytest.raises(visits.SlotConflict):
        visits.approve("c1", revision, "A", slot_ids, "Mona")
    db.execute("UPDATE facts SET value = 'true' WHERE field = 'wants_visit'")
    accept(Event(event_id="change", conversation_id="c1", text="New budget"))
    with pytest.raises(visits.SlotConflict):
        visits.approve("c1", revision + 1, "A", slot_ids, "Mona")
    assert not db.execute("SELECT 1 FROM offers").fetchall()


def test_expired_slot_cannot_be_approved_or_selected(db, ready, offer, slot_ids):
    sid = slot_ids[0]
    start = db.execute("SELECT starts_at FROM slots WHERE id = %s", (sid,)).fetchone()[0]
    try:
        db.execute("UPDATE slots SET starts_at = now() WHERE id = %s", (sid,))
        with pytest.raises(visits.SlotConflict):
            visits.approve("c2", ready("c2"), "A", [sid], "Omar")
        with pytest.raises(visits.SlotConflict) as conflict:
            visits.reserve("select", "c1", offer, sid)
        assert conflict.value.remaining_slot_ids == [slot_ids[1]]
    finally:
        db.execute("UPDATE slots SET starts_at = %s WHERE id = %s", (start, sid))


def test_identical_concurrent_selection_replays_even_after_stop(db, offer, slot_ids):
    args = ("select", "c1", offer, slot_ids[0])
    gate = Barrier(2)

    def select():
        gate.wait(timeout=10)
        return visits.reserve(*args)

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(select) for _ in range(2)]
        first, second = [future.result(timeout=15) for future in futures]
    assert first == second
    assert db.execute(
        """SELECT c.status, c.revision = o.revision + 1, c.due_at
           FROM conversations c JOIN offers o ON c.id = o.conversation_id"""
    ).fetchone() == ("booked", True, None)
    accept(Event(event_id="stop", conversation_id="c1", text="stop"))
    assert visits.reserve(*args) == first
    for changed in (("c1", offer, slot_ids[1]), ("c2", offer, slot_ids[0]),
                    ("c1", "different", slot_ids[0])):
        with pytest.raises(visits.SlotConflict):
            visits.reserve("select", *changed)
    [(key, body)] = db.execute(
        "SELECT dedupe_key, body FROM messages WHERE kind = 'confirmation'"
    ).fetchall()
    assert key == f"confirmation/{first['booking_id']}"
    address, visit, local = db.execute(
        """SELECT address, visit_type,
                  to_char(starts_at AT TIME ZONE 'Africa/Cairo', 'YYYY-MM-DD HH24:MI')
           FROM slots WHERE id = %s""", (slot_ids[0],)
    ).fetchone()
    assert all(value in body for value in ("Mona", address, visit, local, "Cairo"))


def test_selection_requires_current_owned_offer_and_eligible_unit(db, ready, offer, slot_ids):
    visits.approve("c2", ready("c2"), "A", slot_ids, "Omar")
    with pytest.raises(visits.SlotConflict):
        visits.reserve("select", "c2", offer, slot_ids[0])
    with pytest.raises(visits.SlotConflict):
        visits.reserve("select", "c1", offer, slot_ids[2])
    db.execute("UPDATE facts SET value = '0' WHERE field = 'price_max'")
    with pytest.raises(visits.SlotConflict):
        visits.reserve("select", "c1", offer, slot_ids[0])
    assert not db.execute("SELECT 1 FROM bookings").fetchall()


@pytest.mark.parametrize("text", ["stop", "New budget"])
def test_new_message_invalidates_offer_even_when_processing_finishes(db, offer, slot_ids, text):
    accept(Event(event_id="change", conversation_id="c1", text=text))
    with pytest.raises(visits.SlotConflict):
        visits.reserve("select", "c1", offer, slot_ids[0])
    db.execute("UPDATE events SET state = 'done' WHERE event_id = 'change'")
    with pytest.raises(visits.SlotConflict):
        visits.reserve("select", "c1", offer, slot_ids[0])
    assert not db.execute("SELECT 1 FROM messages WHERE kind = 'confirmation'").fetchall()


def test_confirmation_failure_rolls_back_reservation(db, offer, slot_ids, monkeypatch):
    def fail(*args):
        raise RuntimeError("delivery failed")

    with monkeypatch.context() as patch:
        patch.setattr(visits, "emit_once", fail)
        with pytest.raises(RuntimeError, match="delivery failed"):
            visits.reserve("select", "c1", offer, slot_ids[0])
    assert not db.execute("SELECT 1 FROM bookings").fetchall()
    assert db.execute("SELECT status FROM conversations").fetchone() == ("offered",)
    assert visits.reserve("select", "c1", offer, slot_ids[0])["booking_id"]


def test_taken_slot_refreshes_only_approved_alternatives(ready, offer, slot_ids):
    other = visits.approve("c2", ready("c2"), "A", slot_ids, "Omar")["offer_id"]
    visits.reserve("winner", "c2", other, slot_ids[0])
    with pytest.raises(visits.SlotConflict) as conflict:
        visits.reserve("retry", "c1", offer, slot_ids[0])
    assert conflict.value.remaining_slot_ids == [slot_ids[1]]
    with pytest.raises(visits.SlotConflict):
        visits.approve("c3", ready("c3"), "A", slot_ids, "Mona")
    assert visits.reserve("retry", "c1", offer, slot_ids[1])["booking_id"]
