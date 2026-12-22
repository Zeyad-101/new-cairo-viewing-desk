"""Apply one validated turn inside the worker's transaction."""

import psycopg
from psycopg.types.json import Jsonb

from desk.fields import Fact, validate_facts
from desk.route import FIELDS


def record_turn(conn: psycopg.Connection, event_id: str, facts: list[Fact]) -> dict:
    """Return the confirmed profile. The caller owns lease checks and event completion."""
    with conn.transaction():
        row = conn.execute(
            """SELECT e.conversation_id, e.sequence, e.text, c.stopped_at, c.status
               FROM events e JOIN conversations c ON c.id = e.conversation_id
               WHERE e.event_id = %s FOR UPDATE OF c""", (event_id,)
        ).fetchone()
        if row is None:
            raise ValueError("Unknown event")
        cid, sequence, text, stopped_at, status = row
        profile = dict.fromkeys((*FIELDS, "visit_preference"))
        profile.update(stopped=stopped_at is not None, review=status == "review")
        if profile["stopped"]:
            return profile

        history = conn.execute(
            """SELECT f.field, f.value, e.sequence FROM events e
               JOIN facts f ON e.event_id = f.event_id
               WHERE e.conversation_id = %s ORDER BY e.sequence""", (cid,)
        )
        latest = 0
        for field, value, latest in history:
            profile[field] = value
        if latest >= sequence or profile["review"]:
            return profile

        try:
            accepted = validate_facts(text, facts)
        except ValueError:
            return profile | {"review": True}

        seen = set()
        for fact in accepted:
            previous = profile[fact.field]
            if fact.field in seen or (
                previous is not None and previous != fact.value and not fact.explicit_correction
            ):
                return profile | {"review": True}
            seen.add(fact.field)

        # Never pair a changed amount with a frequency from a different turn.
        pair = {"installment_max", "cadence"}
        if len(seen & pair) == 1:
            other = (pair - seen).pop()
            if profile[other] is not None:
                return profile | {"review": True}

        for fact in accepted:
            conn.execute(
                """INSERT INTO facts (event_id, field, value, evidence, revision)
                   VALUES (%s, %s, %s, %s, %s)""",
                (event_id, fact.field, Jsonb(fact.value), fact.quote, sequence),
            )
            profile[fact.field] = fact.value
        return profile
