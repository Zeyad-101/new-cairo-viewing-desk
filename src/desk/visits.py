"""Agent-approved viewing offers and transactional buyer selections."""

from pathlib import Path

from desk.match import load_units
from desk.route import decide
from desk.store import connect, emit_once


_INVENTORY = Path(__file__).resolve().parents[2] / "data" / "units.json"


class SlotConflict(Exception):
    def __init__(self, remaining_slot_ids: list[str] | None = None):
        super().__init__("Viewing unavailable")
        self.remaining_slot_ids = remaining_slot_ids or []


def _lock_conversation(conn, cid):
    row = conn.execute(
        "SELECT status, revision, stopped_at FROM conversations WHERE id = %s FOR UPDATE",
        (cid,),
    ).fetchone()
    if row is None:
        raise SlotConflict
    return row


def _check_eligible(conn, cid, unit_id):
    blocked = conn.execute(
        """SELECT 1 FROM events WHERE conversation_id = %s AND state IN ('queued', 'processing')
           UNION ALL SELECT 1 FROM bookings WHERE conversation_id = %s""",
        (cid, cid),
    ).fetchone()
    if blocked:
        raise SlotConflict
    profile = dict(conn.execute(
        """SELECT f.field, f.value FROM events e JOIN facts f USING (event_id)
           WHERE e.conversation_id = %s ORDER BY e.sequence""", (cid,)
    ))
    units = load_units(_INVENTORY)
    decision = decide(profile, list(units.values()))
    if decision["action"] != "ready" or unit_id not in decision["matches"]:
        raise SlotConflict


def _available(conn, unit_id, slot_ids):
    # Lock in consistent order, then take a fresh snapshot after any competing booking.
    conn.execute(
        """SELECT id FROM slots WHERE unit_id = %s AND id = ANY(%s)
           ORDER BY id FOR UPDATE""", (unit_id, slot_ids)
    )
    return dict(conn.execute(
        """SELECT s.id, s.visit_type || ' at ' || s.address || ', ' ||
                  to_char(s.starts_at AT TIME ZONE 'Africa/Cairo', 'YYYY-MM-DD HH24:MI') || ' Cairo'
           FROM slots s WHERE s.unit_id = %s AND s.id = ANY(%s)
             AND s.starts_at > clock_timestamp()
             AND NOT EXISTS (SELECT 1 FROM bookings WHERE slot_id = s.id)
           ORDER BY s.starts_at""", (unit_id, slot_ids)
    ))


def approve(conversation_id: str, revision: int, unit_id: str, slot_ids: list[str], agent: str) -> dict:
    cid = conversation_id
    with connect() as conn:
        if _lock_conversation(conn, cid) != ("ready", revision, None):
            raise SlotConflict
        _check_eligible(conn, cid, unit_id)
        options = _available(conn, unit_id, slot_ids)
        if not options or len(options) != len(slot_ids):
            raise SlotConflict
        offer_id = conn.execute(
            """INSERT INTO offers (conversation_id, revision, agent, unit_id)
               VALUES (%s, %s, %s, %s) RETURNING id""",
            (cid, revision + 1, agent, unit_id),
        ).fetchone()[0]
        conn.execute(
            "INSERT INTO offer_slots (offer_id, slot_id) SELECT %s, unnest(%s::text[])",
            (offer_id, slot_ids),
        )
        conn.execute(
            """UPDATE conversations SET status = 'offered', revision = revision + 1,
                   owner = %s, due_at = NULL WHERE id = %s""", (agent, cid)
        )
        body = f"{agent} offers these times for unit {unit_id}:\n" + "\n".join(options.values())
        if not emit_once(conn, cid, f"offer/{offer_id}", "offer", body):
            raise SlotConflict
        return {"offer_id": offer_id}


def reserve(event_id: str, conversation_id: str, offer_id: str, slot_id: str) -> dict:
    cid = conversation_id
    with connect() as conn:
        status, revision, stopped = _lock_conversation(conn, cid)
        # Read after taking the lock so identical concurrent retries see the commit.
        prior = conn.execute(
            "SELECT id, conversation_id, offer_id, slot_id FROM bookings WHERE event_id = %s",
            (event_id,),
        ).fetchone()
        if prior:
            if prior[1:] != (cid, offer_id, slot_id):
                raise SlotConflict
            return {"booking_id": prior[0]}
        if stopped is not None or status != "offered":
            raise SlotConflict
        offer = conn.execute(
            """SELECT unit_id, agent FROM offers
               WHERE id = %s AND conversation_id = %s AND revision = %s""",
            (offer_id, cid, revision),
        ).fetchone()
        if not offer:
            raise SlotConflict
        unit_id, agent = offer
        _check_eligible(conn, cid, unit_id)
        approved = [sid for sid, in conn.execute(
            "SELECT slot_id FROM offer_slots WHERE offer_id = %s", (offer_id,)
        )]
        options = _available(conn, unit_id, approved)
        if slot_id not in options:
            raise SlotConflict(list(options))
        booking = conn.execute(
            """INSERT INTO bookings (event_id, conversation_id, offer_id, slot_id)
               VALUES (%s, %s, %s, %s) ON CONFLICT DO NOTHING RETURNING id""",
            (event_id, cid, offer_id, slot_id),
        ).fetchone()
        if not booking:
            raise SlotConflict(list(_available(conn, unit_id, approved)))
        booking_id = booking[0]
        conn.execute(
            """UPDATE conversations SET status = 'booked', revision = revision + 1,
                   due_at = NULL WHERE id = %s""", (cid,)
        )
        body = f"Confirmed with {agent} for unit {unit_id}: {options[slot_id]}"
        if not emit_once(conn, cid, f"confirmation/{booking_id}", "confirmation", body):
            raise SlotConflict
        return {"booking_id": booking_id}
