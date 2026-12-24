"""Endpoint delle attività: elenco e dettaglio della corsa."""

from __future__ import annotations

import math
from datetime import date, timedelta
from importlib import resources
from typing import Annotated, Any

import numpy as np
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from running_coach import settings_store, zones_service
from running_coach.analytics.aerobic import aerobic_decoupling
from running_coach.analytics.compliance import LapActual, compare_workout, missing_steps
from running_coach.analytics.gap import grade_adjusted_speed, grade_from_altitude
from running_coach.analytics.splits import km_splits
from running_coach.api.deps import get_session
from running_coach.briefing.run import build_run_briefing, training_context
from running_coach.briefing.technique import lap_rows, run_technique, technique_baseline
from running_coach.db.models import Activity, DerivedActivity, SyncState
from running_coach.ingest.streams_store import load_stream
from running_coach.insights.labels import EASY_TE_LABELS, SPORT_LABELS, feel_label, pace, rpe_from_raw, te_label
from running_coach.insights.run import RunContext, comparison_rows, run_insights

router = APIRouter(prefix="/api")
SessionDep = Annotated[Session, Depends(get_session)]

MAX_POINTS = 1200
EF_HISTORY_DAYS = 90
EF_HISTORY_RUNS = 10


def _clean(values: np.ndarray, digits: int = 2) -> list[float | None]:
    return [None if (v is None or math.isnan(v)) else round(float(v), digits) for v in values]


def _sport(a: Activity) -> str:
    return SPORT_LABELS.get(a.sport, a.sport.replace("_", " ").capitalize())


def _list_item(a: Activity) -> dict[str, Any]:
    d = a.derived
    return {
        "id": a.id,
        "date": a.start_time_local.isoformat(),
        "sport": _sport(a),
        "sport_group": a.sport_group,
        "name": a.name,
        "distance_km": round(a.distance_m / 1000, 2) if a.distance_m else None,
        "duration_s": a.duration_s,
        "pace": pace(a.avg_speed_ms) if a.sport_group == "running" else None,
        "avg_hr": round(a.avg_hr) if a.avg_hr else None,
        "training_load": round(a.training_load) if a.training_load else None,
        "te_label": te_label(a.te_label),
        "workout": a.planned_workout.name if a.planned_workout else None,
        "compliance": a.feedback.compliance_score if a.feedback else None,
        "decoupling_pct": d.decoupling_pct if d else None,
        "zone_seconds": d.hr_zone_seconds if d else None,
        "elevation_gain_m": a.elevation_gain_m,
    }


@router.get("/status")
def status(session: SessionDep) -> dict[str, Any]:
    state = session.get(SyncState, "activities")
    return {
        "demo": bool(settings_store.get(session, "demo")),
        "goal_race": settings_store.get(session, "goal_race"),
        "activities": session.scalar(select(func.count()).select_from(Activity)),
        "last_sync": state.last_success_at.isoformat() if state and state.last_success_at else None,
        "last_error": state.last_error if state else None,
    }


@router.get("/coach/instructions")
def coach_instructions() -> dict[str, str]:
    """Istruzioni da incollare nel Claude Project personale."""
    text = resources.files("running_coach.briefing").joinpath("claude_project.md").read_text(encoding="utf-8")
    return {"markdown": text}


@router.get("/activities")
def list_activities(
    session: SessionDep, group: str | None = None, limit: int = 50, offset: int = 0
) -> dict[str, Any]:
    q = select(Activity)
    count_q = select(func.count()).select_from(Activity)
    if group:
        q, count_q = q.where(Activity.sport_group == group), count_q.where(Activity.sport_group == group)
    rows = session.scalars(q.order_by(Activity.start_time_local.desc()).limit(min(limit, 200)).offset(offset)).all()
    return {"total": session.scalar(count_q), "items": [_list_item(a) for a in rows]}


def _ef_history(session: Session, a: Activity) -> list[float]:
    """EF delle corse simili precedenti: stesso sport, stessa famiglia di intensità (facile o no), ultimi 90 giorni."""
    rows = session.execute(
        select(Activity.te_label, DerivedActivity.efficiency_factor)
        .join(DerivedActivity, DerivedActivity.activity_id == Activity.id)
        .where(
            Activity.sport == a.sport,
            Activity.start_time_local < a.start_time_local,
            Activity.start_time_local >= a.start_time_local - timedelta(days=EF_HISTORY_DAYS),
            DerivedActivity.ef_reliability.in_(["alta", "media"]),
        )
        .order_by(Activity.start_time_local.desc())
    ).all()
    easy = a.te_label in EASY_TE_LABELS
    similar = [ef for label, ef in rows if (label in EASY_TE_LABELS) == easy and ef is not None]
    return similar[:EF_HISTORY_RUNS]


def _stream_payload(a: Activity) -> tuple[dict[str, Any] | None, Any]:
    if a.stream is None:
        return None, None
    st = load_stream(a.stream.data)
    step = max(1, math.ceil(len(st.t) / MAX_POINTS))
    sl = slice(None, None, step)
    gap = st.speed
    if st.altitude is not None:
        gap = grade_adjusted_speed(st.speed, grade_from_altitude(st.distance, st.altitude))
    payload: dict[str, Any] = {
        "t_min": _clean(st.t[sl] / 60, 2),
        "distance_km": _clean(st.distance[sl] / 1000, 3),
        "speed_ms": _clean(st.speed[sl], 3),
        "gap_speed_ms": _clean(gap[sl], 3),
        "heart_rate": _clean(st.heart_rate[sl], 0),
        "altitude_m": _clean(st.altitude[sl], 1) if st.altitude is not None else None,
    }
    for key, digits in (("power_w", 0), ("cadence_spm", 0), ("gct_ms", 0), ("vertical_oscillation_mm", 1),
                        ("vertical_ratio_pct", 2), ("step_length_mm", 0)):
        if key in st.extra:
            payload[key] = _clean(st.extra[key][sl], digits)
    return payload, st


def _get(session: Session, activity_id: int) -> Activity:
    a = session.get(Activity, activity_id)
    if a is None:
        raise HTTPException(404, "Attività non trovata")
    return a


def _build_detail(session: Session, a: Activity) -> tuple[dict[str, Any], Any]:
    """Dettaglio dell'attività senza la serie (che restituisce a parte, insieme al flusso decodificato)."""
    stream_payload, st = _stream_payload(a)
    laps = [
        LapActual(lap.workout_step_index, lap.duration_s, lap.distance_m, lap.avg_speed_ms, lap.avg_hr)
        for lap in a.laps
    ]
    steps = a.planned_workout.steps if a.planned_workout else []
    comparisons = compare_workout(steps, laps) if steps else []
    d = a.derived
    dec = aerobic_decoupling(st) if st is not None else None
    fb = a.feedback

    ctx = RunContext(
        te_label=a.te_label,
        aerobic_te=a.aerobic_te,
        rpe_raw=fb.rpe_raw if fb else None,
        decoupling_pct=d.decoupling_pct if d else None,
        decoupling_reliability=d.decoupling_reliability if d else None,
        decoupling_notes=(d.notes or {}).get("decoupling", []) if d else [],
        analysed_minutes=dec.details.get("analysed_minutes") if dec and dec.value is not None else None,
        efficiency_factor=d.efficiency_factor if d else None,
        ef_reliability=d.ef_reliability if d else None,
        zone_seconds=d.hr_zone_seconds if d else None,
        comparisons=comparisons,
        ef_history=_ef_history(session, a) if d else [],
    )
    detail = {
        **_list_item(a),
        "summary": {
            "moving_duration_s": a.moving_duration_s,
            "gap_pace": pace(a.avg_gap_speed_ms),
            "max_hr": a.max_hr,
            "avg_power_w": a.avg_power_w,
            "norm_power_w": a.norm_power_w,
            "avg_cadence_spm": a.avg_cadence_spm,
            "avg_gct_ms": a.avg_gct_ms,
            "avg_gct_balance_pct": a.avg_gct_balance_pct,
            "avg_vertical_oscillation_cm": a.avg_vertical_oscillation_cm,
            "avg_vertical_ratio_pct": a.avg_vertical_ratio_pct,
            "avg_stride_cm": a.avg_stride_cm,
            "elevation_gain_m": a.elevation_gain_m,
            "aerobic_te": a.aerobic_te,
            "anaerobic_te": a.anaerobic_te,
            "vo2max": a.vo2max,
        },
        "feedback": {
            "rpe": rpe_from_raw(fb.rpe_raw) if fb else None,
            "feel": feel_label(fb.feel_raw) if fb else None,
            "compliance": fb.compliance_score if fb else None,
        },
        "derived": {
            "decoupling_pct": d.decoupling_pct if d else None,
            "decoupling_reliability": d.decoupling_reliability if d else None,
            "efficiency_factor": d.efficiency_factor if d else None,
            "ef_reliability": d.ef_reliability if d else None,
            "notes": d.notes if d else None,
            "algo_version": d.algo_version if d else None,
        },
        "zones": {"floors": zones_service.effective_floors(session)[0], "seconds": d.hr_zone_seconds if d else None},
        "planned": {
            "name": a.planned_workout.name,
            "phrase": a.planned_workout.phrase,
            "rows": comparison_rows(comparisons),
            "missing_steps": missing_steps(steps, laps),
        } if a.planned_workout else None,
        "laps": [
            {
                "n": lap.lap_index + 1,
                "duration_s": lap.duration_s,
                "distance_m": lap.distance_m,
                "pace": pace(lap.avg_speed_ms),
                "avg_hr": round(lap.avg_hr) if lap.avg_hr else None,
                "avg_power_w": lap.avg_power_w,
                "avg_cadence_spm": round(lap.avg_cadence_spm) if lap.avg_cadence_spm else None,
            }
            for lap in a.laps
        ],
        "insights": [i.as_dict() for i in run_insights(ctx)],
    }
    return detail, (stream_payload, st)


@router.get("/activities/{activity_id}")
def activity_detail(activity_id: int, session: SessionDep) -> dict[str, Any]:
    detail, (stream_payload, _st) = _build_detail(session, _get(session, activity_id))
    return {**detail, "stream": stream_payload}


@router.get("/activities/{activity_id}/briefing")
def activity_briefing(activity_id: int, session: SessionDep) -> dict[str, Any]:
    a = _get(session, activity_id)
    if a.sport_group != "running":
        raise HTTPException(400, "Il briefing è disponibile solo per le corse")
    detail, (_payload, st) = _build_detail(session, a)
    laps = lap_rows(a, st)
    baseline = technique_baseline(session, a, st, laps)
    text = build_run_briefing(
        detail,
        km_splits(st) if st is not None else [],
        training_context(session, a),
        settings_store.get(session, "goal_race"),
        date.today(),
        laps=laps,
        technique=baseline,
        reading=run_technique(st, baseline, whole_run_dynamics(a)),
    )
    return {"markdown": text, "demo": bool(settings_store.get(session, "demo"))}


def whole_run_dynamics(a: Activity) -> dict[str, Any]:
    return {"cadence_spm": a.avg_cadence_spm, "step_cm": a.avg_stride_cm, "gct_ms": a.avg_gct_ms,
            "gct_balance_pct": a.avg_gct_balance_pct, "vo_cm": a.avg_vertical_oscillation_cm,
            "vr_pct": a.avg_vertical_ratio_pct, "power_w": a.avg_power_w}


@router.get("/activities/{activity_id}/technique")
def activity_technique(activity_id: int, session: SessionDep) -> dict[str, Any]:
    """Lettura della tecnica: a parte dal dettaglio perché confronta con le corse precedenti (più lenta)."""
    a = _get(session, activity_id)
    if a.sport_group != "running":
        raise HTTPException(400, "La lettura della tecnica è disponibile solo per le corse")
    _payload, st = _stream_payload(a)
    laps = lap_rows(a, st)
    return {"technique": run_technique(st, technique_baseline(session, a, st, laps), whole_run_dynamics(a))}
