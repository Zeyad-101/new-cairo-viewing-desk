"""Lease a single buyer turn, infer outside the transaction, then publish atomically."""

import logging
import os
import re
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID, uuid4

from desk.dialogue import Reply, clarification, interpret
from desk.fields import Fact
from desk.history import RECOVERABLE, record_turn, saved_facts
from desk.match import load_units
from desk.route import decide
from desk.store import connect, emit_once


_QUESTIONS = {
    "en": {
        "district": "Which district are you looking in?",
        "bedrooms": "How many bedrooms do you need?",
        "price_max": "What's your total budget in EGP?",
        "down_max": "What's your maximum down payment in EGP?",
        "installment_max": "How much can you pay in EGP per month or per quarter?",
        "handover_by": "When do you need handover by?",
        "wants_visit": "Would you like to visit the model apartment?",
    },
    "ar": {
        "district": "بتدور في أنهي منطقة؟",
        "bedrooms": "محتاج كام غرفة نوم؟",
        "price_max": "ميزانيتك الكلية كام بالجنيه؟",
        "down_max": "أقصى مقدم تقدر تدفعه كام بالجنيه؟",
        "installment_max": "أقصى قسط كام بالجنيه وشهري ولا كل ٣ شهور؟",
        "handover_by": "آخر موعد مناسب للاستلام إمتى؟",
        "wants_visit": "تحب تعاين الشقة النموذجية؟",
    },
    "mixed": {
        "district": "بتدور في أنهي district؟",
        "bedrooms": "محتاج كام bedroom؟",
        "price_max": "الـ budget الكلية كام بالجنيه؟",
        "down_max": "أقصى down payment كام بالجنيه؟",
        "installment_max": "أقصى قسط كام بالجنيه وmonthly ولا quarterly؟",
        "handover_by": "آخر موعد مناسب للـ handover إمتى؟",
        "wants_visit": "تحب تعاين الـ model apartment؟",
    },
}


def ask_once(conn, cid, event_id, text, missing_field, *, retry=False, language=None):
    language = language or _language(text)
    question = (clarification(missing_field, language) if retry
                else _QUESTIONS[language][missing_field])
    return emit_once(conn, cid, f"ask/{event_id}", "ask", question,
                     question_field=missing_field, clarification=retry)


def _language(text: str) -> str:
    if re.search(r"[ء-يٱ-ۓ]", text):
        return "mixed" if re.search("[a-zA-Z]", text) else "ar"
    return "en"


@dataclass(frozen=True)
class _Claim:
    cid: str
    event_id: str
    sequence: int
    text: str
    token: UUID
    history: list[dict]
    question: str | None
    retried: bool
    language: str | None
    targeted: bool = False
    saved: list[Fact] | None = None
    reviewing: bool = False


def _claim() -> _Claim | None:
    with connect() as conn:
        # Lock in intake order. A live lease blocks later turns even across drain calls.
        row = conn.execute("""
            SELECT c.id, e.event_id, e.sequence, e.text, c.status = 'review'
            FROM conversations c JOIN events e ON e.conversation_id = c.id
            WHERE c.stopped_at IS NULL AND (e.state = 'queued'
                OR (e.state = 'processing' AND e.lease_until <= now()))
              AND NOT EXISTS (
                SELECT 1 FROM events earlier WHERE earlier.conversation_id = c.id
                AND earlier.sequence < e.sequence AND earlier.state IN ('queued', 'processing')
              )
            ORDER BY e.received_at, e.event_id LIMIT 1
            FOR UPDATE OF c, e SKIP LOCKED
        """).fetchone()
        if row is None:
            return None
        cid, event_id, sequence, text, reviewing = row
        token = uuid4()
        conn.execute(
            """UPDATE events SET state = 'processing', claim_token = %s,
                   lease_until = clock_timestamp() + interval '60 seconds'
               WHERE event_id = %s""",
            (token, event_id),
        )
        history = conn.execute(
            """SELECT text FROM events WHERE conversation_id = %s AND sequence < %s
               ORDER BY sequence""",
            (cid, sequence),
        )
        # Never infer a prompt from the profile alone. A queued burst can
        # suppress the previous question before it reaches the buyer.
        prompt = conn.execute(
            """SELECT m.question_field, m.clarification, e.language, m.dedupe_key = 'clarify/' || e.event_id
               FROM events e JOIN conversations c ON e.conversation_id = c.id
               JOIN messages m ON m.conversation_id = c.id AND m.kind = 'ask'
                 AND m.dedupe_key IN ('ask/' || e.event_id, 'clarify/' || e.event_id)
               WHERE c.id = %s AND c.status = 'ask' AND e.sequence = %s
                 AND e.state = 'done' AND e.extractor_mode = 'hybrid'""",
            (cid, sequence - 1),
        ).fetchone()
        return _Claim(cid, event_id, sequence, text, token, [{"text": t} for t, in history],
                      *(prompt or (None, False, None, False)),
                      saved=saved_facts(conn, cid, sequence - 1) if prompt and prompt[3] else None,
                      reviewing=reviewing)


def _finish(claim: _Claim, facts: list[Fact], mode: str, failure: str | None,
            *, incomplete: bool = False, reply: Reply | None = None,
            model_led: bool = False, assessed: bool = False, ai_first: bool = False,
            clarify: bool = False, step=None, reasoning=False, semantic=False, links=(),
            selective=False, stateful=False, fieldwise=False) -> str | None:
    with connect() as conn:
        active = conn.execute(
            "SELECT id FROM conversations WHERE id = %s AND stopped_at IS NULL FOR UPDATE",
            (claim.cid,),
        ).fetchone()
        if not active:
            return None
        current = conn.execute(
            """SELECT NOT EXISTS (
                   SELECT 1 FROM events WHERE conversation_id = e.conversation_id
                     AND sequence > e.sequence
               )
               FROM events e WHERE event_id = %s AND conversation_id = %s AND sequence = %s
                 AND state = 'processing' AND claim_token = %s AND lease_until > clock_timestamp()
                 AND NOT EXISTS (
                   SELECT 1 FROM events WHERE conversation_id = e.conversation_id
                     AND sequence < e.sequence AND state IN ('queued', 'processing')
                 )
               FOR UPDATE OF e""",
            (claim.event_id, claim.cid, claim.sequence, claim.token),
        ).fetchone()
        if not current:
            return None

        language = _language(claim.text)
        if (reply or claim.targeted) and claim.language and re.fullmatch(
            r"[\d\s,.٬٫!-]+(?:[km]\.?)?", claim.text.strip(), re.I
        ):
            language = claim.language
        action = "review"
        if failure is None or mode == "hybrid":
            profile = record_turn(conn, claim.event_id, facts, hybrid=mode == "hybrid",
                                  incomplete=incomplete or failure is not None, reply=reply, model_led=model_led,
                                  assessed=assessed, ai_first=ai_first,
                                  clarify=clarify, step=step, reasoning=reasoning,
                                  semantic=semantic, links=links, selective=selective, stateful=stateful,
                                  fieldwise=fieldwise,
                                  clarified=claim.question if claim.retried else None)
            units = load_units(Path(__file__).resolve().parents[2] / "data" / "units.json")
            route = decide(profile, list(units.values()))
            action = route["action"]
            if step and step.asking and not profile["review"]:
                action = "ask"
            if step and step.asking and action == "ask":
                from desk.prompts import ask_issue

                if not current[0] or not ask_issue(conn, claim.cid, claim.event_id, step.issue, language):
                    action = "review"
                    profile["review"] = True
            if action == "review":
                failure = "Profile requires review" if profile["review"] else "Check inventory terms"
                if (mode == "hybrid" and profile["review"] and not profile.get("manual_hold")
                        and (not claim.targeted or (stateful and step and step.interrupted))
                        and not (reasoning and incomplete and not model_led)):
                    failure = RECOVERABLE
            elif mode == "hybrid":
                # A validated clarification supersedes the open evidence checks. Keep
                # the original reason and quotes for the consultant's audit trail.
                conn.execute(
                    """UPDATE events SET state = 'done'
                       WHERE conversation_id = %s AND sequence < %s AND state = 'review'
                         AND extractor_mode = 'hybrid' AND failure_reason = %s""",
                    (claim.cid, claim.sequence, RECOVERABLE),
                )

        asked = False
        if current[0] and action == "ask" and not (step and step.asking):
            asked = ask_once(conn, claim.cid, claim.event_id, claim.text, route["missing_field"],
                             retry=bool(reply and reply.retry), language=language)
        conn.execute(
            """UPDATE conversations SET status = %s,
                   due_at = CASE WHEN %s THEN now() + interval '24 hours' END,
                   due_revision = CASE WHEN %s THEN revision END WHERE id = %s""",
            (action, asked, asked, claim.cid),
        )
        conn.execute(
            """UPDATE events SET state = %s, language = %s, extractor_mode = %s,
                   failure_reason = %s, claim_token = NULL, lease_until = NULL WHERE event_id = %s""",
            ("review" if action == "review" else "done", language, mode, failure, claim.event_id),
        )
        return action


def drain(limit: int, execution_id: str = "local") -> dict:
    from desk.extract import ReviewRequired, extract

    mode = os.getenv("EXTRACT_MODE", "replay")
    policy = os.getenv("HYBRID_POLICY")
    semantic = mode == "hybrid" and policy == "semantic"
    adaptive = mode == "hybrid" and policy == "adaptive"
    fieldwise = mode == "hybrid" and policy == "fieldwise"
    stateful = fieldwise or (mode == "hybrid" and policy == "stateful")
    selective = stateful or (mode == "hybrid" and policy == "selective")
    reasoning = semantic or adaptive or selective or (mode == "hybrid" and policy == "reasoning")
    clarify = reasoning or (mode == "hybrid" and policy == "clarify")
    ai_first = clarify or (mode == "hybrid" and policy == "ai_first")
    counts = {"processed": 0, "review": 0}
    for _ in range(limit):
        claim = _claim()
        if claim is None:
            break
        try:
            incomplete = False
            usage = {}
            reply = None
            step = None
            if mode == "hybrid":
                from desk.qualification import qualify

                if clarify:
                    from desk.recovery import plan

                    step = plan(claim.text, claim.history, claim.question, claim.retried, claim.targeted,
                                saved=claim.saved if reasoning else None, selective=selective,
                                stateful=stateful, reviewing=claim.reviewing, fieldwise=fieldwise)
                if not step and not claim.targeted and not (stateful and claim.reviewing):
                    reply = interpret(claim.text, claim.history, claim.question, claim.retried,
                                      clarify=clarify)
                if claim.targeted and not step:
                    facts, incomplete = [], True
                elif step and step.local is not None:
                    facts = step.local
                elif reply:
                    facts = reply.facts
                elif ai_first:
                    from desk.risk import propose

                    facts, incomplete = propose(claim.text, claim.history, usage,
                                                reasoning=reasoning, step=step,
                                                semantic=semantic, adaptive=adaptive, selective=selective,
                                                fieldwise=fieldwise,
                                                allow_question=not claim.retried and not step
                                                and not (stateful and claim.reviewing))
                    step = usage.get("step", step)
                else:
                    facts, incomplete = qualify(claim.text, claim.history, usage)
            else:
                facts = extract(claim.text, claim.history, mode)
        except ReviewRequired as exc:
            action = _finish(claim, [], mode, str(exc), ai_first=ai_first,
                             reasoning=reasoning, incomplete=True)
        else:
            action = _finish(claim, facts, mode, None, incomplete=incomplete, reply=reply,
                             clarify=clarify, step=step, reasoning=reasoning,
                             semantic=semantic or usage.get("fallback_used", False),
                             selective=selective, stateful=stateful, fieldwise=fieldwise,
                             links=usage.get("links", ()),
                             model_led=usage.get("provider_requested", False),
                             assessed=usage.get("assessed", False), ai_first=ai_first)
        if adaptive and action is not None and "primary_band" in usage:
            logging.getLogger("uvicorn.error").info(
                "primary_band=%s evidence_confidence=%.3f fallback=%s fallback_used=%s",
                usage["primary_band"], usage["primary_confidence"],
                usage.get("fallback", False), usage.get("fallback_used", False),
            )
        logging.getLogger("uvicorn.error").info(
            "execution_id=%r event_id=%r outcome=%s", execution_id, claim.event_id, action or "stale"
        )
        if action is not None:
            counts["processed"] += 1
            counts["review"] += int(action == "review")
    return counts
