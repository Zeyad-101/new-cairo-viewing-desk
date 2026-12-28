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
                  clarified: str | None = None, enhanced: bool = False,
                  holds: tuple[str, ...] = (), model_led: bool = False, assessed: bool = False,
                  phase13: bool = False, ai_first: bool = False,
                  clarify: bool = False, reasoning: bool = False,
                  saved: list[Fact] | None = None, semantic=False, links=(),
                  selective=False, stateful=False, evidence=(), fieldwise=False) -> tuple[dict, list[Fact]]:
    """Keep independent changes. Release only a resolved hold."""
    from desk.partial import validate_partial

    if profile.get("stopped") or profile.get("manual_hold"):
        return profile, []
    from desk.qualification import covered, pending_issue, resolved

    issue = pending_issue(text) if enhanced and incomplete and not ai_first else None
    if fieldwise:
        from desk.fieldwise import assess
        from desk.selective import verify

        candidates, rejected = verify(text, facts)
        if model_led or profile.get("review") or rejected or incomplete:
            candidates, rejected = assess(text, facts, model_complete=model_led and not incomplete)
    elif selective:
        from desk.selective import verify

        candidates, rejected = verify(text, facts)
    elif semantic:
        from desk.semantic_ground import verify

        candidates, rejected = verify(text, facts)
    elif reasoning:
        from desk.reason_ground import verify

        candidates, rejected = verify(text, facts)
    elif ai_first:
        from desk.risk import verify

        candidates, rejected = verify(text, facts)
    elif issue and issue[2] == facts:
        candidates, rejected = facts, True
    elif enhanced and facts and not incomplete and covered(text) == facts:
        candidates, rejected = facts, False
    elif model_led and facts:
        from desk.grounding import ground

        candidates, rejected = ground(text, facts, assessed=assessed)
    else:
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
    # A frequency alongside verified requirements is enough to ask for a
    # complete schedule. Never save it on its own or replace an existing pair.
    if (issue and issue[0] == "cadence" and issue[2] == accepted and accepted
            and not any(profile.get(key) is not None for key in pair)
            and all((profile | updates).get(key) is not None for key in FIELDS[:4])):
        review = False
    if clarified and clarified not in updates:
        review = True
    if profile.get("review"):
        if stateful:
            from desk.ledger import resolve
            from desk.semantic_ground import _composed

            # A valid substring alone cannot discharge an earlier hold.
            # Require every clause of an independent update to be understood.
            if not fieldwise and accepted and not _composed(text, accepted):
                return profile | {"review": True, "manual_hold": True}, []
            review = review or not evidence or not resolve(profile, evidence, accepted, fieldwise=fieldwise)
            return profile | updates | {"review": bool(review)}, accepted
        if ai_first:
            # An unrelated restatement cannot withdraw a prior objection.
            # Require one identifiable issue and a direct answer to it.
            single = len(holds) == 1
            if clarify and single:
                from desk.clarification import detect
                from desk.recovery import satisfies

                # A held turn never licenses a bare contextual answer. Only
                # independently verified facts can settle its original issue.
                held = detect(holds[0], held=True)
                if not held and reasoning:
                    from desk.reasoning import held_issue

                    held = held_issue(holds[0], saved or [])
                if not held and semantic and links:
                    from desk.semantic import linked_issue

                    held = linked_issue(holds[0], saved or [], links)
                if (held and satisfies(held, accepted)
                        and all((profile | updates).get(f.field) == f.value for f in held.peers)):
                    return profile | updates | {"review": review}, accepted
                # The entire disputed turn must be understood. A correction
                # must name the one conflicting field and confirm its new value.
                prior = covered(holds[0])
                disputes = [f for f in prior if profile.get(f.field) not in (None, f.value)]
                if len(disputes) == 1:
                    from desk.risk import verify

                    change = changes.get(disputes[0].field)
                    if (change and change.explicit_correction and change.value == disputes[0].value
                            and verify(holds[0], prior) == (prior, False)
                            and all((profile | updates).get(f.field) == f.value for f in prior)):
                        return profile | updates | {"review": review}, accepted
            answered = single and (pending_issue(holds[0]) and resolved(holds[0], profile, accepted)
                                   or _clarifies_amount(first, updates))
            if not answered:
                review = True
        complete = updates.keys() >= set(FIELDS)
        if enhanced and complete:
            for held in holds:
                conflicts = {f.field for f in covered(held)
                             if profile.get(f.field) is not None and profile[f.field] != f.value}
                if not phase13:
                    from desk.grounding import disputed_fields

                    conflicts.update(disputed_fields(held, profile))
                if conflicts - {f.field for f in accepted if f.explicit_correction}:
                    review = True
                if pending_issue(held) and not resolved(held, profile, accepted):
                    review = True
                if (_MONEY.fullmatch(held.strip().translate(_DIGITS).casefold())
                        and not _clarifies_amount(held, updates)):
                    review = True
        elif not complete and not _clarifies_amount(first, updates):
            if not (enhanced and len(holds) == 1 and resolved(holds[0], profile, accepted)):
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


def saved_facts(conn, cid, sequence):
    return [Fact(field=k, value=v, quote=q) for k, v, q in conn.execute(
        """SELECT f.field, f.value, f.evidence FROM facts f
           JOIN events e ON f.event_id = e.event_id
           WHERE e.conversation_id = %s AND e.sequence = %s ORDER BY f.field""", (cid, sequence)
    )]


def _evidence(conn, cid, sequence):
    """Rebuild open reviews plus the delivered question preceding an interruption."""
    turns = conn.execute(
        """SELECT e.sequence, e.text, e.state, e.failure_reason, e.extractor_mode,
                  EXISTS (SELECT 1 FROM messages m WHERE m.conversation_id = e.conversation_id
                    AND m.dedupe_key = 'clarify/' || e.event_id AND m.kind = 'ask' AND m.clarification)
           FROM events e WHERE e.conversation_id = %s AND e.sequence < %s
           ORDER BY e.sequence DESC""", (cid, sequence)
    )
    pending = {}
    for number, text, state, reason, mode, prompted in turns:
        if state != "review":
            if prompted and state == "done" and mode == "hybrid":
                pending[number] = (text, [])
            break
        if mode != "hybrid" or reason != RECOVERABLE:
            return ()
        pending[number] = (text, [])
    if not pending:
        return ()
    for number, field, value, quote in conn.execute(
        """SELECT e.sequence, f.field, f.value, f.evidence FROM events e
           JOIN facts f ON f.event_id = e.event_id
           WHERE e.conversation_id = %s AND e.sequence BETWEEN %s AND %s
           ORDER BY e.sequence, f.field""", (cid, min(pending), sequence - 1)
    ):
        pending[number][1].append(Fact(field=field, value=value, quote=quote))
    return tuple(reversed(pending.values()))


def record_turn(conn: psycopg.Connection, event_id: str, facts: list[Fact], *,
                hybrid: bool = False, incomplete: bool = False, reply: Reply | None = None,
                clarified: str | None = None, model_led: bool = False, assessed: bool = False,
                ai_first: bool = False, clarify: bool = False, step=None, reasoning=False,
                semantic=False, links=(), selective=False, stateful=False, fieldwise=False) -> dict:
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
        prior_fact = None
        if hybrid and step:
            from desk.recovery import apply_step

            previous = None
            if not step.asking:
                previous = conn.execute(
                    """SELECT e.event_id, e.text FROM events e JOIN messages m
                       ON m.conversation_id = e.conversation_id AND m.kind = 'ask'
                       AND m.dedupe_key = 'clarify/' || e.event_id AND m.clarification
                       WHERE e.conversation_id = %s AND e.sequence = %s
                         AND e.state = 'done' AND e.extractor_mode = 'hybrid'""",
                    (cid, sequence - 1),
                ).fetchone()
                if not previous or status != "ask":
                    return profile | {"review": True, "manual_hold": True}
            if profile["review"]:
                return profile | {"manual_hold": True}
            saved = saved_facts(conn, cid, sequence - 1) if reasoning and previous else []
            profile, facts = apply_step(profile, text, facts, incomplete, step,
                                        previous[1] if previous else "", reasoning=reasoning, saved=saved,
                                        semantic=semantic, selective=selective, stateful=stateful,
                                        fieldwise=fieldwise)
            if previous and (step.local or reasoning) and step.issue.field in {"cadence", "installment_max"}:
                # A complementary reply supplies only one half. Keep the other
                # quote attached to the turn that actually supplied it.
                prior_fact = next((f for f in facts if f.field == step.issue.field
                                   and f.quote == step.issue.fragment and f.quote not in text), None)
        elif hybrid and reply:
            valid_origin = sequence == 1 and status == "pending" if reply.opening else status == "ask"
            if not valid_origin:
                return profile | {"review": True, "manual_hold": True}
            profile, facts = apply_reply(profile, text, reply)
        elif hybrid:
            first = None
            holds = ()
            saved = []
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
                holds = tuple(row[0] for row in conn.execute(
                    """SELECT text FROM events WHERE conversation_id = %s
                       AND sequence < %s AND state = 'review' ORDER BY sequence""", (cid, sequence)
                ))
                if reasoning and len(holds) == 1:
                    saved = saved_facts(conn, cid, sequence - 1)
            evidence = _evidence(conn, cid, sequence) if stateful and profile["review"] else ()
            profile, facts = merge_partial(profile, text, facts, incomplete, first=first,
                                           stateful=stateful, evidence=evidence, fieldwise=fieldwise,
                                           clarified=clarified, enhanced=True, holds=holds,
                                           model_led=model_led, assessed=assessed, ai_first=ai_first,
                                           clarify=clarify, reasoning=reasoning, saved=saved,
                                           semantic=semantic, links=links, selective=selective)
        else:
            profile = apply_turn(profile, text, facts)
            if profile["review"]:
                return profile
        for fact in facts:
            source = previous[0] if fact == prior_fact else event_id
            conn.execute(
                """INSERT INTO facts (event_id, field, value, evidence, revision)
                   VALUES (%s, %s, %s, %s, %s)""",
                (source, fact.field, Jsonb(fact.value), fact.quote, sequence),
            )
        return profile
