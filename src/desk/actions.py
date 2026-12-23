"""Consultant actions serialized with intake, qualification and booking."""

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, Field

from desk.sessions import Identifier, Session, verified_write
from desk.fields import Fact, validate_facts
from desk.match import load_units
from desk.route import decide
from desk.store import connect
from desk.worker import ask_once

router = APIRouter(prefix="/desk/{conversation_id}")


class Action(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    revision: int = Field(ge=0)
    reason: str = Field(max_length=500, pattern=r"^[^\x00]*[^\s\x00][^\x00]*$")


class Resolution(Action):
    event_id: Identifier
    facts: list[Fact] = Field(min_length=1, max_length=9)


def _lock(conn, cid, revision, session):
    if session.role != "consultant":
        raise HTTPException(403, "Consultant session required")
    row = conn.execute(
        """SELECT status, owner FROM conversations
           WHERE id = %s AND revision = %s AND stopped_at IS NULL FOR UPDATE""",
        (cid, revision),
    ).fetchone()
    if not row or row[0] == "stopped":
        raise HTTPException(409, "Refresh the conversation")
    return row


def _save(conn, cid, body, agent, status, owner):
    revision = conn.execute(
        """UPDATE conversations SET owner = %s, status = %s, revision = revision + 1
           WHERE id = %s RETURNING revision""", (owner, status, cid)
    ).fetchone()[0]
    conn.execute(
        """INSERT INTO audit (conversation_id, agent, reason, revision)
           VALUES (%s, %s, %s, %s)""", (cid, agent, body.reason.strip(), revision)
    )
    return {"revision": revision, "status": status, "owner": owner}


@router.post("/assign")
def assign(conversation_id: Identifier, body: Action, session: Session = Depends(verified_write)):
    with connect() as conn:
        status, _ = _lock(conn, conversation_id, body.revision, session)
        # The buyer's selection must still match the exact approved revision.
        if status == "offered":
            raise HTTPException(409, "An approved offer is open")
        return _save(conn, conversation_id, body, session.subject, status, session.subject)


@router.post("/resolve")
def resolve(conversation_id: Identifier, body: Resolution, session: Session = Depends(verified_write)):
    cid = conversation_id
    with connect() as conn:
        status, owner = _lock(conn, cid, body.revision, session)
        pending = conn.execute(
            """SELECT event_id, sequence, text, state, extractor_mode FROM events
               WHERE conversation_id = %s AND state IN ('review', 'queued', 'processing')
               ORDER BY sequence""", (cid,)
        ).fetchall()
        if (status != "review" or not pending or pending[0][0] != body.event_id
                or any(row[3] != "review" for row in pending)):
            raise HTTPException(409, "Refresh and resolve the oldest review first")
        event_id, sequence, text, _, mode = pending[0]
        existing = {}
        if mode == "hybrid":
            from desk.partial import validate_partial

            existing = {key: Fact(field=key, value=value, quote=quote)
                        for key, value, quote in conn.execute(
                            "SELECT field, value, evidence FROM facts WHERE event_id=%s",
                            (event_id,),
                        )}
            additions = []
            for fact in body.facts:
                if fact.field not in existing:
                    additions.append(fact)
                elif fact != existing[fact.field]:
                    raise HTTPException(409, "Cannot replace verified evidence")
            from desk.qualification import covered

            submitted = [*existing.values(), *additions]
            facts, incomplete = validate_partial(text, submitted)
            if incomplete:
                # A compound turn may contain exact quotes outside the older
                # validator's grammar. Require every field, value and full quote.
                parsed = covered(text)
                if parsed and set(parsed) == set(submitted):
                    facts, incomplete = parsed, False
            if incomplete or len({f.field for f in body.facts}) != len(body.facts):
                raise HTTPException(422, "Provide the missing evidence for this message")
        else:
            try:
                facts = validate_facts(text, body.facts, require_coverage=True)
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from None

        # A consultant may confirm a changed limit without an explicit correction
        # marker. Keep the original quote and never combine unrelated schedules.
        fields = {fact.field for fact in facts}
        if len(fields & {"installment_max", "cadence"}) == 1:
            raise HTTPException(422, "Include the installment amount and frequency together")
        for fact in facts:
            if fact.field in existing:
                continue
            written = conn.execute(
                """INSERT INTO facts (event_id, field, value, evidence, revision)
                   VALUES (%s, %s, %s, %s, %s) ON CONFLICT DO NOTHING""",
                (event_id, fact.field, Jsonb(fact.value), fact.quote, sequence),
            )
            if not written.rowcount:
                raise HTTPException(409, "Evidence already recorded")
        profile = dict(conn.execute(
            """SELECT field, value FROM events JOIN facts USING (event_id)
               WHERE conversation_id = %s ORDER BY sequence""", (cid,)
        ))
        units = load_units(Path(__file__).resolve().parents[2] / "data" / "units.json")
        route = decide(profile, list(units.values()))
        status = route["action"]
        if status == "review":
            raise HTTPException(409, "Check the buyer constraints and inventory terms")
        conn.execute("UPDATE events SET state = 'done' WHERE event_id = %s", (event_id,))
        if len(pending) > 1:
            status = "review"
        elif status == "ask":
            if not ask_once(conn, cid, event_id, text, route["missing_field"]):
                raise HTTPException(409, "Refresh this inquiry")
            # _save advances the locked revision once in this transaction.
            conn.execute("""UPDATE conversations SET due_at=now()+interval '24 hours',
                            due_revision=revision+1 WHERE id=%s""", (cid,))
        return _save(conn, cid, body, session.subject, status, owner)
