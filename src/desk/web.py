"""Local demo sessions and server-rendered inquiry screens."""
import json
import os
from pathlib import Path
from secrets import compare_digest, token_urlsafe
from uuid import uuid4

import httpx
from fastapi import APIRouter, Cookie, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from itsdangerous import URLSafeTimedSerializer
from pydantic import BaseModel, ConfigDict

from desk.sessions import Identifier, Session, browser_session, verified_write
from desk.queries import detail, inbox
from desk.store import Event, EventConflict, accept
from desk.worker import drain

ROOT = Path(__file__).resolve().parents[2]
router = APIRouter()
templates = Jinja2Templates(directory=ROOT / "templates")
replays = json.loads((ROOT / "data/replays.json").read_text(encoding="utf8"))
actions = {
    "follow_up": "Review follow-up",
    "ask": "Awaiting reply", "ready": "Offer viewing", "booked": "Viewing booked",
    "offered": "Offer sent", "review": "Check evidence", "stopped": "Contact stopped",
    "no_match": "No match", "nurture": "Follow up later", "pending": "Processing",
}
labels = dict(district="District", bedrooms="Bedrooms", price_max="Total budget",
              down_max="Down payment", installment_max="Installment", cadence="Frequency",
              handover_by="Handover by", wants_visit="Viewing requested", visit_preference="Preferred day")
templates.env.globals.update(actions=actions, labels=labels)


def render(request, name, **context):
    return templates.TemplateResponse(
        request=request, name=name + ".html",
        context={"mode": os.getenv("EXTRACT_MODE", "replay"), **context},
        headers={"Cache-Control": "no-store", "X-Frame-Options": "DENY"},
    )


def login(role, subject, target):
    session = Session(role=role, subject=subject, csrf=token_urlsafe(32))
    signed = URLSafeTimedSerializer(os.environ["SESSION_SECRET"], salt="desk-browser")
    response = RedirectResponse(target, status_code=303)
    response.set_cookie("desk_session", signed.dumps(session.model_dump()), httponly=True,
                        samesite="strict", path="/desk" if role == "consultant" else "/sim",
                        max_age=28800)
    return response


@router.get("/")
def entry(request: Request):
    token = token_urlsafe(32)
    response = render(request, "entry", token=token)
    response.set_cookie("entry_csrf", token, httponly=True, samesite="strict", max_age=1800)
    return response


@router.post("/start")
def start(role: str = Form(), token: str = Form(), entry_csrf: str = Cookie(default="")):
    if not entry_csrf or not compare_digest(token.encode(), entry_csrf.encode()):
        raise HTTPException(403, "Refresh the demo entry page")
    if role == "consultant":
        return login(role, "Dina", "/desk")
    if role == "buyer":
        cid = uuid4().hex[:12]
        return login(role, cid, f"/sim/{cid}")
    raise HTTPException(422, "Unknown demo role")


def consultant(session: Session = Depends(browser_session)):
    if session.role != "consultant":
        raise HTTPException(403, "Consultant session required")
    return session


@router.get("/desk")
def queue(request: Request, desk_session: str = Cookie(default="")):
    try:
        session = browser_session(desk_session)
    except HTTPException:
        return RedirectResponse("/", status_code=303)
    if session.role != "consultant":
        raise HTTPException(403, "Consultant session required")
    return render(request, "desk", rows=inbox(), session=session)


@router.post("/desk/new/start")
def new_inquiry(token: str = Form(), session: Session = Depends(consultant)):
    if not compare_digest(token.encode(), session.csrf.encode()):
        raise HTTPException(403, "Refresh the inbox")
    cid = uuid4().hex[:12]
    return login("buyer", cid, f"/sim/{cid}")


@router.get("/desk/{cid}")
def inquiry(request: Request, cid: Identifier, session: Session = Depends(consultant)):
    item = detail(cid)
    if not item:
        raise HTTPException(404, "Unknown inquiry")
    return render(request, "detail", item=item, session=session)


@router.post("/desk/{cid}/buyer")
def simulate(cid: Identifier, session: Session = Depends(consultant), token: str = Form()):
    if not compare_digest(token.encode(), session.csrf.encode()) or not detail(cid):
        raise HTTPException(403, "Unavailable buyer session")
    return login("buyer", cid, f"/sim/{cid}")


def buyer(cid: Identifier, session: Session = Depends(browser_session)):
    if session.role != "buyer" or session.subject != cid:
        raise HTTPException(403, "Buyer session does not own this conversation")
    return session


@router.get("/sim/{cid}")
def simulator(request: Request, cid: Identifier, session: Session = Depends(buyer)):
    item = detail(cid)
    turns = [e["text"] for e in item["events"]] if item else []
    suggestions = [r["turns"][-1] for r in replays if r["turns"][:-1] == turns]
    return render(request, "sim", item=item, cid=cid, session=session,
                  suggestions=suggestions if os.getenv("EXTRACT_MODE", "replay") == "replay" else [])


class Message(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event_id: Identifier
    text: str


def deliver(event: Event):
    """Only the workflow may acknowledge intake. Never fall back after a timeout."""
    url = os.getenv("INTAKE_WEBHOOK")
    token = os.getenv("WEBHOOK_TOKEN")
    if not url or not token:
        raise HTTPException(503, "Webhook not configured")
    try:
        response = httpx.post(url, json=event.model_dump(), timeout=18, trust_env=False,
                              headers={"X-Webhook-Token": token})
        if response.status_code in (409, 422):
            raise HTTPException(response.status_code, "Inquiry rejected")
        if response.status_code == 202:
            receipt = response.json()
            if (isinstance(receipt, dict) and receipt.get("event_id") == event.event_id
                    and receipt.get("conversation_id") == event.conversation_id
                    and type(receipt.get("sequence")) is int and receipt["sequence"] > 0):
                return {k: receipt[k] for k in ("event_id", "conversation_id", "sequence")}
    except (httpx.HTTPError, ValueError):
        pass
    raise HTTPException(503, "Intake unavailable. Retry the same message.")


@router.post("/sim/{cid}/messages", status_code=202)
def send(cid: Identifier, body: Message, session: Session = Depends(buyer),
         checked: Session = Depends(verified_write)):
    if not body.text.strip() or "\x00" in body.text:
        raise HTTPException(422, "Enter a message")
    try:
        return deliver(Event(conversation_id=cid, **body.model_dump()))
    except EventConflict:
        raise HTTPException(409, "Message already used") from None


@router.post("/desk/examples/load")
def load_examples(session: Session = Depends(verified_write)):
    if session.role != "consultant" or os.getenv("EXTRACT_MODE", "replay") != "replay":
        raise HTTPException(403, "Examples require a replay consultant session")
    for cid, index in [("NC-104", 1), ("NC-105", 2), ("NC-106", 5), ("NC-107", 6)]:
        for i, text in enumerate(replays[index]["turns"]):
            accept(Event(event_id=f"sample-{cid}-{i}", conversation_id=cid, text=text))
    drain(20)
    return {"loaded": True}
