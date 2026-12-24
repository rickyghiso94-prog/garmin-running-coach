"""Endpoint della fase 3: Race Predictor, diario soggettivo e Training Override."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from running_coach import performance_service as ps
from running_coach import race_service, settings_store, zones_service
from running_coach.analytics import override as ov
from running_coach.api.deps import get_session
from running_coach.briefing.override import build_override_briefing
from running_coach.db.models import Activity, DiaryEntry, OverrideDecision

router = APIRouter(prefix="/api")
SessionDep = Annotated[Session, Depends(get_session)]

DIARY_FIELDS = ("energy", "soreness", "pain_level", "pain_area", "illness", "motivation", "sleep_quality", "notes")


class DiaryIn(BaseModel):
    energy: int | None = Field(None, ge=1, le=5)
    soreness: int | None = Field(None, ge=0, le=10)
    pain_level: int | None = Field(None, ge=0, le=10)
    pain_area: str | None = Field(None, max_length=80)
    illness: bool | None = None
    motivation: int | None = Field(None, ge=1, le=5)
    sleep_quality: int | None = Field(None, ge=1, le=5)
    notes: str | None = Field(None, max_length=2000)


class PlannedIn(BaseModel):
    type: Literal["facile", "recupero", "lungo", "medio", "soglia", "ripetute", "gara", "riposo"]
    duration_min: int | None = Field(None, ge=5, le=400)
    reps: int | None = Field(None, ge=1, le=50)
    rep_desc: str | None = Field(None, max_length=60)
    rec_desc: str | None = Field(None, max_length=60)
    description: str | None = Field(None, max_length=300)


class GarminIn(BaseModel):
    readiness: int | None = Field(None, ge=0, le=100)
    advice: Literal["ok", "moderate", "recover"] | None = None


class OverrideIn(BaseModel):
    day: date | None = None
    planned: PlannedIn
    garmin: GarminIn | None = None


class OverrideSave(OverrideIn):
    choice: Literal["planned", "alternative", "rest"] | None = None


class OverridePatch(BaseModel):
    choice: Literal["planned", "alternative", "rest"] | None = None
    outcome_notes: str | None = Field(None, max_length=2000)


def _diary_dict(e: DiaryEntry | None) -> dict[str, Any] | None:
    if e is None:
        return None
    return {"day": e.day.isoformat(), **{k: getattr(e, k) for k in DIARY_FIELDS}}


# ---------- Race Predictor ----------
@router.get("/race-predictor")
def race_predictor(session: SessionDep) -> dict[str, Any]:
    return race_service.prediction(session, date.today())


# ---------- Diario ----------
@router.get("/diary")
def diary(session: SessionDep, days: Annotated[int, Query(ge=1, le=400)] = 30) -> dict[str, Any]:
    start = date.today() - timedelta(days=days - 1)
    rows = session.scalars(select(DiaryEntry).where(DiaryEntry.day >= start).order_by(DiaryEntry.day.desc()))
    return {"items": [_diary_dict(r) for r in rows]}


@router.put("/diary/{day}")
def put_diary(day: date, body: DiaryIn, session: SessionDep) -> dict[str, Any]:
    if day > date.today():
        raise HTTPException(422, "Il diario non accetta giorni futuri")
    e = session.get(DiaryEntry, day) or DiaryEntry(day=day)
    for k in DIARY_FIELDS:
        setattr(e, k, getattr(body, k))
    e.updated_at = datetime.now()
    session.add(e)
    session.commit()
    return _diary_dict(e)  # type: ignore[return-value]


# ---------- Training Override ----------
def _evaluate(session: Session, body: OverrideIn) -> tuple[date, dict[str, Any], dict[str, Any]]:
    day = body.day or date.today()
    r = ps.readiness(session, day)
    signals = {k: s["level"] for k, s in r["signals"].items()}
    diary_entry = _diary_dict(session.get(DiaryEntry, day))
    floors, _ = zones_service.effective_floors(session)
    ev = ov.evaluate(body.planned.model_dump(), signals, diary_entry,
                     body.garmin.model_dump() if body.garmin else None, floors)
    context = {"readiness": r, "diary": diary_entry, "floors": floors}
    return day, ev, context


@router.post("/override/evaluate")
def override_evaluate(body: OverrideIn, session: SessionDep) -> dict[str, Any]:
    day, ev, ctx = _evaluate(session, body)
    md = build_override_briefing(day, body.planned.model_dump(), body.garmin.model_dump() if body.garmin else None,
                                 ev, ctx, settings_store.get(session, "goal_race"))
    return {"day": day.isoformat(), "evaluation": ev, "readiness": ctx["readiness"], "diary": ctx["diary"],
            "briefing": md, "demo": bool(settings_store.get(session, "demo"))}


def _decision_dict(session: Session, d: OverrideDecision) -> dict[str, Any]:
    start = datetime.combine(d.day, datetime.min.time())
    runs = session.scalars(select(Activity).where(Activity.start_time_local >= start,
                                                  Activity.start_time_local < start + timedelta(days=1),
                                                  Activity.sport_group == "running"))
    return {
        "id": d.id, "day": d.day.isoformat(), "planned": d.planned, "garmin": d.garmin,
        "decision": d.evaluation.get("decision"), "label": d.evaluation.get("label"),
        "reasons": d.evaluation.get("reasons"), "alternative_note": d.evaluation.get("alternative_note"),
        "choice": d.choice, "outcome_notes": d.outcome_notes,
        "runs": [{"id": a.id, "km": round((a.distance_m or 0) / 1000, 2), "duration_s": a.duration_s,
                  "training_load": a.training_load} for a in runs],
    }


@router.post("/override")
def override_save(body: OverrideSave, session: SessionDep) -> dict[str, Any]:
    day, ev, _ctx = _evaluate(session, body)
    d = OverrideDecision(day=day, planned=body.planned.model_dump(),
                         garmin=body.garmin.model_dump() if body.garmin else None,
                         evaluation=ev, choice=body.choice, created_at=datetime.now())
    session.add(d)
    session.commit()
    return _decision_dict(session, d)


@router.get("/override")
def override_list(session: SessionDep, days: Annotated[int, Query(ge=1, le=400)] = 60) -> dict[str, Any]:
    start = date.today() - timedelta(days=days - 1)
    rows = session.scalars(select(OverrideDecision).where(OverrideDecision.day >= start)
                           .order_by(OverrideDecision.day.desc(), OverrideDecision.id.desc()))
    return {"items": [_decision_dict(session, d) for d in rows]}


@router.patch("/override/{decision_id}")
def override_patch(decision_id: int, body: OverridePatch, session: SessionDep) -> dict[str, Any]:
    d = session.get(OverrideDecision, decision_id)
    if d is None:
        raise HTTPException(404, "Decisione non trovata")
    for k in body.model_fields_set:
        setattr(d, k, getattr(body, k))
    session.commit()
    return _decision_dict(session, d)
