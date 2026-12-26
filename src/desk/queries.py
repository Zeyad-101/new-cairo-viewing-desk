"""Read-only views for the consultant desk and buyer simulator."""

from pathlib import Path
from zoneinfo import ZoneInfo

from psycopg.rows import dict_row

from desk.match import _payment, assess, load_units
from desk.store import connect


_CAIRO = ZoneInfo("Africa/Cairo")
_INVENTORY = Path(__file__).resolve().parents[2] / "data" / "units.json"
_SUMMARY = """
    SELECT c.id, c.status, c.owner, c.revision,
           coalesce(c.due_at <= now(), false) AS overdue,
           now() - e.received_at AS waiting, e.text AS last_text,
           e.language, e.extractor_mode AS mode, e.state AS event_state
    FROM conversations c
    JOIN LATERAL (
        SELECT received_at, text, language, extractor_mode, state FROM events
        WHERE conversation_id = c.id ORDER BY sequence DESC LIMIT 1
    ) e ON true
"""


def _summary(row):
    # A change request needs agent review while the reservation stays booked.
    follow_up = row["status"] == "booked" and row["event_state"] == "review"
    row["queue_status"] = "review" if follow_up else row["status"]
    row["action"] = "follow_up" if follow_up else row["status"]
    minutes = max(0, int(row.pop("waiting").total_seconds() // 60))
    if minutes >= 1440:
        row["age"] = f"{minutes // 1440}d"
    elif minutes >= 60:
        row["age"] = f"{minutes // 60}h"
    else:
        row["age"] = f"{minutes}m"
    return row


def inbox() -> list[dict]:
    with connect() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute(_SUMMARY + " ORDER BY overdue DESC, waiting DESC, c.id")
        return [_summary(row) for row in cur]


def _local_time(instant):
    return instant.astimezone(_CAIRO).strftime("%Y-%m-%d %H:%M Cairo")


def _transcript(events, messages):
    turns = [("buyer", e["text"], e["received_at"]) for e in events]
    turns.extend((m["kind"], m["body"], m["created_at"]) for m in messages)
    return [
        {"kind": kind, "body": body, "at": _local_time(at)}
        for kind, body, at in sorted(turns, key=lambda turn: turn[2])
    ]


def _units(facts):
    profile = {field: fact["value"] for field, fact in facts.items()}
    units = []
    for unit in load_units(_INVENTORY).values():
        result = assess(profile, unit)
        try:
            payment = _payment(unit["price"], unit["down"], unit["periods"])
        except (KeyError, ValueError):
            payment = None
        units.append(unit | result | {"payment": payment})
    return units


def _viewings(cur, row):
    offer = cur.execute(
        """SELECT id FROM offers WHERE conversation_id = %s AND revision = %s""",
        (row["id"], row["revision"]),
    ).fetchone()
    row["offer_id"] = offer["id"] if offer and row["status"] == "offered" else None
    row["slots"] = []
    row["offered_slots"] = []
    for slot in cur.execute(
        """SELECT s.id, s.unit_id, s.starts_at, os.offer_id IS NOT NULL AS offered
           FROM slots s
           LEFT JOIN offer_slots os ON os.slot_id = s.id AND os.offer_id = %s
           WHERE s.starts_at > now() AND NOT EXISTS
               (SELECT 1 FROM bookings WHERE slot_id = s.id)
           ORDER BY s.starts_at, s.unit_id""",
        (row["offer_id"],),
    ):
        slot["label"] = _local_time(slot.pop("starts_at"))
        if slot.pop("offered"):
            row["offered_slots"].append(slot)
        row["slots"].append(slot)
    booking = cur.execute(
        """SELECT b.*, s.unit_id, s.starts_at, s.address, s.visit_type
           FROM bookings b JOIN slots s ON s.id = b.slot_id WHERE b.conversation_id = %s""",
        (row["id"],),
    ).fetchone()
    if booking:
        booking["label"] = _local_time(booking["starts_at"])
    row["booking"] = booking


def detail(cid: str) -> dict | None:
    with connect() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        row = cur.execute(_SUMMARY + " WHERE c.id = %s", (cid,)).fetchone()
        if row is None:
            return None
        row["events"] = cur.execute(
            "SELECT * FROM events WHERE conversation_id = %s ORDER BY sequence", (cid,)
        ).fetchall()
        row["pending"] = any(e["state"] in ("queued", "processing") for e in row["events"])
        messages = cur.execute(
            "SELECT kind, body, created_at FROM messages WHERE conversation_id = %s ORDER BY created_at",
            (cid,),
        )
        row["transcript"] = _transcript(row["events"], messages)
        row["facts"] = {}
        for fact in cur.execute(
            """SELECT f.field, f.value, f.evidence, f.event_id, m.body AS question FROM facts f
               JOIN events e USING (event_id)
               LEFT JOIN events prev ON prev.conversation_id = e.conversation_id
                 AND prev.sequence = e.sequence - 1 AND prev.extractor_mode = 'hybrid'
               LEFT JOIN messages m ON m.conversation_id = e.conversation_id
                 AND e.extractor_mode = 'hybrid' AND m.kind = 'ask'
                 AND ((m.dedupe_key = 'ask/' || prev.event_id AND m.question_field = f.field)
                   OR (m.dedupe_key = 'clarify/' || prev.event_id AND
                      (m.question_field = f.field OR
                       (m.question_field = 'installment_max' AND f.field = 'cadence'))))
               WHERE e.conversation_id = %s ORDER BY e.sequence""",
            (cid,),
        ):
            if not fact["question"]:
                del fact["question"]
            row["facts"][fact.pop("field")] = fact
        row["audit"] = cur.execute(
            "SELECT * FROM audit WHERE conversation_id = %s ORDER BY id", (cid,)
        ).fetchall()
        _viewings(cur, row)
    row["units"] = _units(row["facts"])
    return _summary(row)
