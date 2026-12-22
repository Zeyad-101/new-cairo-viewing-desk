import os

import psycopg
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, field_validator


class Event(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: str
    conversation_id: str
    text: str

    @field_validator("*")
    @classmethod
    def validate_content(cls, value: str) -> str:
        if not value.strip() or "\x00" in value:
            raise ValueError("Expected nonblank content without NUL characters")
        return value


class EventConflict(Exception):
    pass


def connect() -> psycopg.Connection:
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise psycopg.OperationalError("DATABASE_URL is required")
    return psycopg.connect(url, connect_timeout=3)


def ready() -> bool:
    try:
        with connect() as conn:
            conn.execute("""
                SELECT c.id, c.revision, c.status, c.owner, c.due_at, c.stopped_at,
                       e.event_id, e.conversation_id, e.sequence, e.text, e.received_at,
                       e.state, e.lease_until, e.claim_token, e.language, e.extractor_mode,
                       e.failure_reason, e.receipt,
                       f.event_id, f.field, f.value, f.evidence, f.revision,
                       m.dedupe_key, m.conversation_id, m.kind, m.body, m.created_at
                FROM conversations c, events e, facts f, messages m LIMIT 0
            """)
    except psycopg.Error:
        return False
    return True


def _existing_receipt(conn: psycopg.Connection, event: Event) -> dict | None:
    row = conn.execute(
        "SELECT conversation_id, text, receipt FROM events WHERE event_id = %s",
        (event.event_id,),
    ).fetchone()
    if row is None:
        return None
    if row[:2] != (event.conversation_id, event.text):
        raise EventConflict
    return row[2]


def accept(event: Event) -> dict:
    cid = event.conversation_id
    with connect() as conn:
        conn.execute(
            "INSERT INTO conversations (id) VALUES (%s) ON CONFLICT DO NOTHING", (cid,)
        )
        conn.execute("SELECT id FROM conversations WHERE id = %s FOR UPDATE", (cid,))
        previous = _existing_receipt(conn, event)
        if previous is not None:
            return previous

        sequence = conn.execute(
            "SELECT COALESCE(MAX(sequence), 0) + 1 FROM events WHERE conversation_id = %s",
            (cid,),
        ).fetchone()[0]
        receipt = {"event_id": event.event_id, "conversation_id": cid, "sequence": sequence}
        inserted = conn.execute(
            """INSERT INTO events (event_id, conversation_id, sequence, text, receipt)
               VALUES (%s, %s, %s, %s, %s)
               ON CONFLICT (event_id) DO NOTHING RETURNING receipt""",
            (event.event_id, cid, sequence, event.text, Jsonb(receipt)),
        ).fetchone()
        if inserted is None:
            # Another conversation can claim this ID while we hold only our own lock.
            previous = _existing_receipt(conn, event)
            if previous is None:
                raise EventConflict
            return previous
        conn.execute("UPDATE conversations SET revision = revision + 1 WHERE id = %s", (cid,))
        return receipt
