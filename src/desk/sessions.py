"""Shared dependencies for local, role-specific browser sessions."""
import os
from secrets import compare_digest
from typing import Annotated, Literal

from fastapi import Cookie, Depends, Header, HTTPException
from itsdangerous import BadData, URLSafeTimedSerializer
from pydantic import BaseModel, ConfigDict, Field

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
