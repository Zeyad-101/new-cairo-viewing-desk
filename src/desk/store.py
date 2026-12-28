import os
import re
import unicodedata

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
                SELECT c.id, c.revision, c.status, c.owner, c.due_at, c.due_revision, c.stopped_at,
                       e.event_id, e.conversation_id, e.sequence, e.text, e.received_at,
                       e.state, e.lease_until, e.claim_token, e.language, e.extractor_mode,
                       e.failure_reason, e.receipt,
                       f.event_id, f.field, f.value, f.evidence, f.revision,
                       m.dedupe_key, m.conversation_id, m.kind, m.body, m.created_at,
                       m.question_field, m.clarification
                FROM conversations c, events e, facts f, messages m LIMIT 0
            """)
            conn.execute("""
                SELECT a.agent, a.reason, a.revision, s.unit_id, s.starts_at, s.address,
                       s.visit_type, o.conversation_id, o.revision, o.agent, o.unit_id,
                       os.offer_id, os.slot_id, b.id, b.event_id, b.conversation_id,
                       b.offer_id, b.slot_id, b.created_at
                FROM audit a, slots s, offers o, offer_slots os, bookings b LIMIT 0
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


_STOP = re.compile(
    r"(?:no thanks (?:and )?)?(?:i want you to )?(?:(?:please|من فضلك|لو سمحت|رجاء) )?"
    r"(?:stop(?: please)?$"
    r"|stop (?:contacting|messaging|texting|calling)(?: me|(?: please)?$)"
    r"|stop (?:sending (?:me )?)?(?:all )?(?:messages|texts)"
    r"|(?:i want to )?(?:unsubscribe(?: me)?|opt out)|remove me from your list"
    r"|(?:do not|don't|dont) (?:contact|message|text|call) me|no more (?:messages|texts)"
    r"|(?:ا?وقف|اوقفوا|وقفوا) (?:الرسائل|الرسايل|التواصل)"
    r"|لا (?:تتواصل معي|تراسلني|ترسل لي رسائل)"
    r"|(?:ما ?|م)(?:تبعتليش|تكلمنيش|تتصلش بيا)"
    r"|مش عايز[ةه]? (?:رسائل|رسايل))\b"
)


_CONTACT_STOP = re.compile(
    r"(?:actually )?(?:يا جماع[ةه] )?(?:(?:please|من فضلكم?|لو سمحت(?:وا|م)?|بعد اذنك(?:وا|م)?|يا ?ريت) )?"
    r"(?:(?:delete|remove|erase) my (?:phone )?number"
    r"|stop (?:all )?calls|stop (?:calling|texting|messaging) and (?:calling|texting|messaging) me"
    r"|stop sending (?:me )?(?:any |more )?offers(?: please)?$"
    r"|(?:do not|don't|dont) (?:contact|message|text|call) us(?: again)?(?: please)?$"
    r"|(?:شيلوا|امسحوا|احذفوا) (?:الرقم ده|النمرة دي) من عندكم"
    r"|(?:take (?:me|(?:my|this) (?:phone )?number) off|remove me from) (?:your|the) (?:(?:contact|mailing|calling) )?list"
    r"|(?:(?:امسحوه|شيلوه|احذفوه) من عندكم و)?(?:ما ?|م)تتصلوش تاني"
    r"|no more (?:sales |marketing )?(?:calls|messages|texts)"
    r"|(?:امسح|شيل|احذف)(?:وا)? (?:رقمي|نمرتي)"
    r"|شيل(?:و)?ني من (?:القايم[ةه]|القائم[ةه])"
    r"|(?:الغوا|الغي|تلغوا) اشتراكي"
    r"|مش عايز[ةه]? ا[يى] (?:رسائل|رسايل)(?: تاني)?(?: لو سمحت(?:وا|م)?)?$"
    r"|(?:ما ?|م)تبعتوش (?:حاجة تاني|(?:اي )?(?:رسايل|رسائل)|تاني$)"
    r"|محدش (?:يتواصل معايا|يكلمني)(?: تاني|$)"
    r"|ممنوع تتواصلوا معايا|(?:اشتريت خلاص )?بلاش تبعتولي تاني"
    r"|(?:ما ?|م)(?:تبعتوليش(?: (?:اي )?(?:رسائل|رسايل))?|تتواصلوش معايا)(?: تاني)?$"
    r"|(?:بلاش|وقف(?:وا)?) (?:(?:اي|كل) )?(?:ال)?(?:تواصل|اتصالات|مكالمات|رسائل|رسايل))\b"
)

# Mask quoted examples before splitting, including punctuation inside the quotes.
_QUOTED = re.compile(r'''"[^"]*"|“[^”]*”|«[^»]*»|‘[^’]*’|(?<!\w)'[^']*'(?!\w)''')


def is_stop_request(text: str, *, legacy: bool = False) -> bool:
    """Only use legacy mode to reproduce pre-correction benchmark results."""
    # Match commands at clause boundaries so "don't stop contacting me" stays active.
    if not legacy:
        text = _QUOTED.sub("…", text)
    normalized = unicodedata.normalize("NFKC", text).casefold().replace("’", "'")
    normalized = re.sub(r"[ـً-ْ]", "", normalized)
    normalized = re.sub("[أإآ]", "ا", normalized)
    clauses = re.split(r"[,،.!?؟;؛\n]+", normalized)
    commands = (" ".join(clause.split()) for clause in clauses)
    for command in commands:
        if _STOP.match(command):
            return True
        if not legacy:
            for part in re.split(r"\s+(?:but|and)\s+", command):
                if _STOP.match(part.removeprefix("actually ")) or _CONTACT_STOP.match(part):
                    return True
            if _CONTACT_STOP.match(command):
                return True
    return False


def emit_once(
    conn: psycopg.Connection, conversation_id: str, dedupe_key: str, kind: str, body: str,
    *, question_field: str | None = None, clarification: bool = False,
) -> bool:
    """Serialize delivery with intake, leaving commit or rollback to the caller."""
    result = conn.execute(
        """WITH active AS (
               SELECT id FROM conversations WHERE id = %s AND stopped_at IS NULL FOR UPDATE
           )
           INSERT INTO messages (dedupe_key, conversation_id, kind, body, question_field, clarification)
           SELECT %s, id, %s, %s, %s, %s FROM active
           ON CONFLICT (dedupe_key) DO NOTHING""",
        (conversation_id, dedupe_key, kind, body, question_field, clarification),
    )
    return result.rowcount == 1


def accept(event: Event) -> dict:
    cid = event.conversation_id
    with connect() as conn:
        conn.execute(
            "INSERT INTO conversations (id) VALUES (%s) ON CONFLICT DO NOTHING", (cid,)
        )
        stopped_at, status = conn.execute(
            "SELECT stopped_at, status FROM conversations WHERE id = %s FOR UPDATE", (cid,)
        ).fetchone()
        previous = _existing_receipt(conn, event)
        if previous is not None:
            return previous

        sequence = conn.execute(
            "SELECT COALESCE(MAX(sequence), 0) + 1 FROM events WHERE conversation_id = %s",
            (cid,),
        ).fetchone()[0]
        receipt = {"event_id": event.event_id, "conversation_id": cid, "sequence": sequence}
        stopped = stopped_at is not None or is_stop_request(event.text)
        state = "stopped" if stopped else "queued"
        # Changes to an existing reservation need an agent, not another qualification.
        reason = None
        if status == "booked" and not stopped:
            state = "review"
            reason = "Follow-up after a confirmed viewing"
        inserted = conn.execute(
            """INSERT INTO events (event_id, conversation_id, sequence, text, receipt, state, failure_reason)
               VALUES (%s, %s, %s, %s, %s, %s, %s)
               ON CONFLICT (event_id) DO NOTHING RETURNING receipt""",
            (event.event_id, cid, sequence, event.text, Jsonb(receipt), state, reason),
        ).fetchone()
        if inserted is None:
            # Another conversation can claim this ID while we hold only our own lock.
            previous = _existing_receipt(conn, event)
            if previous is None:
                raise EventConflict
            return previous
        if stopped and stopped_at is None:
            conn.execute(
                """UPDATE conversations SET status = 'stopped', stopped_at = now(),
                       due_at = NULL, revision = revision + 1 WHERE id = %s""",
                (cid,),
            )
            conn.execute(
                """UPDATE events SET state = 'stopped', lease_until = NULL, claim_token = NULL
                   WHERE conversation_id = %s AND (state IN ('queued', 'processing')
                       OR claim_token IS NOT NULL OR lease_until IS NOT NULL)""",
                (cid,),
            )
        else:
            conn.execute("UPDATE conversations SET revision = revision + 1 WHERE id = %s", (cid,))
        return receipt
