"""Impostazioni: zone di frequenza cardiaca."""

from __future__ import annotations

from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from running_coach import settings_store, zones_service
from running_coach.api.deps import get_session

router = APIRouter(prefix="/api/settings")
SessionDep = Annotated[Session, Depends(get_session)]


class ZonesIn(BaseModel):
    floors: list[int] | None  # None = torna alle zone di Garmin


def _zones_state(session: Session) -> dict[str, Any]:
    effective, source = zones_service.effective_floors(session)
    return {
        "garmin": zones_service.garmin_floors(session),
        "custom": settings_store.get(session, "custom_hr_zones"),
        "effective": effective,
        "source": source,
    }


@router.get("/hr-zones")
def get_hr_zones(session: SessionDep) -> dict[str, Any]:
    return {**_zones_state(session), "profile": zones_service.hr_profile(session, date.today())}


@router.put("/hr-zones")
def put_hr_zones(body: ZonesIn, session: SessionDep) -> dict[str, Any]:
    try:
        updated = zones_service.set_custom_zones(session, body.floors)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    session.commit()
    return {**_zones_state(session), "recomputed": updated}
