"""Apply one validated turn inside the worker's transaction."""

import psycopg
from psycopg.types.json import Jsonb

from desk.dialogue import Reply, apply_reply

from desk.fields import Fact, _DIGITS, _MONEY, normalize_money, validate_facts
from desk.route import FIELDS


RECOVERABLE = "Hybrid evidence requires clarification"


def _clarifies_amount(first: str | None, updates: dict) -> bool:
    """A bare first message is resolved by assigning it one unambiguous role."""
    if not first:
        return False
    raw = first.strip().translate(_DIGITS).casefold()
    if not _MONEY.fullmatch(raw):
        return False
    try:
        amount = normalize_money(raw)
    except ValueError:
        return False
    return sum(updates.get(k) == amount for k in ("price_max", "down_max", "installment_max")) == 1


def merge_partial(profile: dict, text: str, facts: list[Fact],
                  incomplete: bool, *, first: str | None = None,
                  clarified: str | None = None) -> tuple[dict, list[Fact]]:
    """Keep independent changes. Release only a resolved hold."""
    from desk.partial import validate_partial

    if profile.get("stopped") or profile.get("manual_hold"):
        return profile, []
    candidates, rejected = validate_partial(text, facts)
    changes = {}
    blocked = set()
    for fact in candidates:
        previous = profile.get(fact.field)
        if fact.field in changes or (
            previous is not None and previous != fact.value and not fact.explicit_correction
        ):
            blocked.add(fact.field)
        changes[fact.field] = fact
    pair = {"installment_max", "cadence"}
    if blocked & pair or (changes.keys() & pair and not pair <= changes.keys()):
        blocked.update(pair)
    accepted = [fact for key, fact in changes.items() if key not in blocked]
    updates = {fact.field: fact.value for fact in accepted}
    review = bool(incomplete or rejected or blocked or not accepted)
    if clarified and clarified not in updates:
        review = True
    if (profile.get("review") and not updates.keys() >= set(FIELDS)
            and not _clarifies_amount(first, updates)):
        review = True
    return profile | updates | {"review": review}, accepted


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
                hybrid: bool = False, incomplete: bool = False, reply: Reply | None = None,
                clarified: str | None = None) -> dict:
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
        if latest >= sequence:
            return profile
        if hybrid and reply:
            valid_origin = sequence == 1 and status == "pending" if reply.opening else status == "ask"
            if not valid_origin:
                return profile | {"review": True, "manual_hold": True}
            profile, facts = apply_reply(profile, text, reply)
        elif hybrid:
            first = None
            if profile["review"]:
                previous = conn.execute(
                    """SELECT state, extractor_mode, failure_reason, text FROM events
                       WHERE conversation_id = %s AND sequence < %s
                       ORDER BY sequence DESC LIMIT 1""", (cid, sequence)
                ).fetchone()
                if not previous or previous[:3] != ("review", "hybrid", RECOVERABLE):
                    return profile | {"manual_hold": True}
                if sequence == 2:
                    first = previous[3]
            profile, facts = merge_partial(profile, text, facts, incomplete, first=first,
                                           clarified=clarified)
        else:
            profile = apply_turn(profile, text, facts)
            if profile["review"]:
                return profile
        for fact in facts:
            conn.execute(
                """INSERT INTO facts (event_id, field, value, evidence, revision)
                   VALUES (%s, %s, %s, %s, %s)""",
                (event_id, fact.field, Jsonb(fact.value), fact.quote, sequence),
            )
        return profile
