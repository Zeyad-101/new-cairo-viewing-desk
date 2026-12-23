"""Apply one validated turn inside the worker's transaction."""

import psycopg
from psycopg.types.json import Jsonb

from desk.fields import Fact, validate_facts
from desk.route import FIELDS


def apply_turn(profile: dict, text: str, facts: list[Fact], *, hybrid: bool = False) -> dict:
    """Merge one turn atomically, keeping prior evidence on conflict."""
    if profile.get("stopped") or profile.get("review"):
        return profile
    try:
        accepted = validate_facts(text, facts, hybrid=hybrid)
    except ValueError:
        return profile | {"review": True}

    updates = {}
    for fact in accepted:
        previous = profile.get(fact.field)
        if fact.field in updates or (
            previous is not None and previous != fact.value and not fact.explicit_correction
        ):
            return profile | {"review": True}
        updates[fact.field] = fact.value

    # Never pair a changed amount with a frequency from a different turn.
    pair = {"installment_max", "cadence"}
    if len(updates.keys() & pair) == 1:
        other = (pair - updates.keys()).pop()
        if profile.get(other) is not None:
            return profile | {"review": True}
    return profile | updates


def record_turn(conn: psycopg.Connection, event_id: str, facts: list[Fact], *,
                hybrid: bool = False) -> dict:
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

        profile = apply_turn(profile, text, facts, hybrid=hybrid)
        if profile["review"]:
            return profile
        for fact in facts:
            conn.execute(
                """INSERT INTO facts (event_id, field, value, evidence, revision)
                   VALUES (%s, %s, %s, %s, %s)""",
                (event_id, fact.field, Jsonb(fact.value), fact.quote, sequence),
            )
        return profile
