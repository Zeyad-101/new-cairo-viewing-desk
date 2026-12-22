import os
from secrets import compare_digest

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from desk.store import Event, EventConflict, accept, ready

app = FastAPI()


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
