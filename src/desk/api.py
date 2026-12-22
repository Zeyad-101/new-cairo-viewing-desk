import os
from secrets import compare_digest
from typing import Annotated, Literal

from fastapi import Cookie, Depends, FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse
from itsdangerous import BadData, URLSafeTimedSerializer
from pydantic import BaseModel, ConfigDict, Field, field_validator

from desk.store import Event, EventConflict, accept, ready

app = FastAPI()

Identifier = Annotated[str, Field(min_length=1, max_length=200, pattern=r"^[^\s\x00]+$")]


class Session(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    role: Literal["consultant", "buyer"]
    subject: str = Field(min_length=1)
    csrf: str = Field(min_length=1)


def browser_session(desk_session: str = Cookie(default="")) -> Session:
    secret = os.getenv("SESSION_SECRET")
    if secret and desk_session:
        signer = URLSafeTimedSerializer(secret, salt="desk-browser")
        try:
            return Session.model_validate(signer.loads(desk_session, max_age=8 * 3600))
        except (BadData, ValueError):
            pass
    raise HTTPException(403, "Browser session required")


def verified_write(session: Session = Depends(browser_session),
                   x_csrf_token: str = Header(default="")) -> Session:
    if not compare_digest(session.csrf.encode(), x_csrf_token.encode()):
        raise HTTPException(403, "Invalid CSRF token")
    return session


class OfferRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    revision: int = Field(ge=0)
    unit_id: Identifier
    slot_ids: list[Identifier] = Field(min_length=1)

    @field_validator("slot_ids")
    @classmethod
    def unique_slots(cls, ids: list[str]) -> list[str]:
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate slot")
        return ids


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    event_id: Identifier
    offer_id: Identifier
    slot_id: Identifier


@app.post("/desk/{conversation_id}/offers", status_code=201)
def approve_offer(conversation_id: Identifier, body: OfferRequest,
                  session: Session = Depends(verified_write)):
    if session.role != "consultant":
        raise HTTPException(403, "Consultant session required")
    from desk.visits import SlotConflict, approve

    try:
        return approve(conversation_id, body.revision, body.unit_id, body.slot_ids, session.subject)
    except SlotConflict:
        raise HTTPException(409, "Refresh buyer details and availability") from None


@app.post("/sim/{conversation_id}/select", status_code=201)
def select_slot(conversation_id: Identifier, body: Selection,
                session: Session = Depends(verified_write)):
    if session.role != "buyer" or session.subject != conversation_id:
        raise HTTPException(403, "Buyer session does not own this conversation")
    from desk.visits import SlotConflict, reserve

    try:
        return reserve(body.event_id, conversation_id, body.offer_id, body.slot_id)
    except SlotConflict as exc:
        return JSONResponse(status_code=409, content={
            "detail": "Refresh the viewing offer", "remaining_slot_ids": exc.remaining_slot_ids,
        })


def require_internal(x_internal_token: str = Header(default="")) -> None:
    token = os.environ.get("INTERNAL_TOKEN")
    if not token or not compare_digest(x_internal_token.encode(), token.encode()):
        raise HTTPException(status_code=401, detail="Invalid internal credentials")


@app.post("/internal/events", status_code=202, dependencies=[Depends(require_internal)])
def intake(event: Event) -> dict:
    try:
        return accept(event)
    except EventConflict:
        raise HTTPException(status_code=409, detail="Event ID already used") from None


class DrainRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    limit: int = Field(ge=1, le=20)


@app.post("/internal/drain", dependencies=[Depends(require_internal)])
def process_events(request: DrainRequest) -> dict:
    from desk.worker import drain

    return drain(request.limit)


@app.get("/health")
def health() -> dict:
    if not ready():
        raise HTTPException(status_code=503, detail="Database unavailable or schema incomplete")
    return {"status": "ok"}
