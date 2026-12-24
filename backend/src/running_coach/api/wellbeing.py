"""Endpoint di recupero, performance e dashboard."""

from __future__ import annotations

from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from running_coach import performance_service as ps
from running_coach.api.deps import get_session

router = APIRouter(prefix="/api")
SessionDep = Annotated[Session, Depends(get_session)]


@router.get("/recovery")
def recovery(session: SessionDep, days: Annotated[int, Query(ge=7, le=400)] = 90) -> dict[str, Any]:
    today = date.today()
    return {"readiness": ps.readiness(session, today), "series": ps.recovery_series(session, today, days)}


@router.get("/performance")
def performance(session: SessionDep, days: Annotated[int, Query(ge=28, le=400)] = 180) -> dict[str, Any]:
    return ps.performance(session, date.today(), days)
