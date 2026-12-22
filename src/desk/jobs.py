"""Scheduled delivery of unanswered qualification questions."""

from datetime import datetime

from desk.store import connect, emit_once


def remind(now: datetime | None = None) -> dict[str, int]:
    emitted = 0
    with connect() as conn:
        due = conn.execute(
            """SELECT id, revision = due_revision FROM conversations
               WHERE status = 'ask' AND stopped_at IS NULL
                 AND due_at <= COALESCE(%s, now())
               ORDER BY due_at, id FOR UPDATE SKIP LOCKED""",
            (now,),
        ).fetchall()
        for cid, current in due:
            # Read after locking so a just-committed reply is visible.
            question = conn.execute(
                """WITH latest AS (
                       SELECT * FROM events WHERE conversation_id = %s
                       ORDER BY sequence DESC LIMIT 1
                   )
                   SELECT e.event_id, e.language, m.body FROM latest e
                   JOIN messages m ON m.conversation_id = e.conversation_id
                     AND m.kind = 'ask' AND m.dedupe_key = 'ask/' || e.event_id
                   WHERE e.state = 'done' AND %s""",
                (cid, current),
            ).fetchone()
            if question:
                event_id, language, body = question
                prefix = "Reminder" if language == "en" else "تذكير"
                emitted += emit_once(conn, cid, f"reminder/{event_id}", "reminder",
                                     f"{prefix}: {body}")
            conn.execute("UPDATE conversations SET due_at = NULL, due_revision = NULL WHERE id = %s", (cid,))
    return {"emitted": emitted}
