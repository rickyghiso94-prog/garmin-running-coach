"""Login, logout e stato dell'autenticazione. Attivo solo con RUNNING_COACH_REQUIRE_LOGIN=1."""

from __future__ import annotations

import os
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from running_coach import auth, config
from running_coach.api.deps import get_session

router = APIRouter(prefix="/api/auth")
SessionDep = Annotated[Session, Depends(get_session)]


class LoginIn(BaseModel):
    password: str = Field(min_length=1, max_length=256)


def _secure_cookie() -> bool:
    return os.environ.get("RUNNING_COACH_INSECURE_COOKIE", "") != "1"


def is_authenticated(request: Request, secret: str | None) -> bool:
    return auth.check_token(secret, request.cookies.get(auth.COOKIE))


@router.get("/state")
def state(request: Request, session: SessionDep) -> dict[str, Any]:
    required = config.require_login()
    rec = auth.record(session) if required else None
    return {"required": required,
            "authenticated": (not required) or is_authenticated(request, rec["secret"] if rec else None),
            "configured": (rec is not None) if required else True}


@router.post("/login")
def login(body: LoginIn, response: Response, session: SessionDep) -> dict[str, Any]:
    if not config.require_login():
        return {"ok": True}
    wait = auth.limiter.locked_for()
    if wait:
        raise HTTPException(429, f"Troppi tentativi: riprova tra {wait // 60 + 1} minuti.")
    rec = auth.record(session)
    if rec is None:
        raise HTTPException(503, "Password non ancora impostata sul server (comando: running_coach auth set-password).")
    if not auth.verify_password(rec, body.password):
        auth.limiter.fail()
        raise HTTPException(401, "Password errata.")
    auth.limiter.success()
    response.set_cookie(auth.COOKIE, auth.make_token(rec["secret"]), max_age=auth.SESSION_S, httponly=True,
                        secure=_secure_cookie(), samesite="strict", path="/")
    return {"ok": True}


@router.post("/logout")
def logout(response: Response) -> dict[str, Any]:
    response.delete_cookie(auth.COOKIE, path="/")
    return {"ok": True}
