"""Race Predictor: raccoglie dal DB gli input dei tre metodi e calcola stima attuale e andamento."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from running_coach import settings_store
from running_coach.analytics import race_predictor as rp
from running_coach.db.models import Activity, ActivityStream, DailyWellness
from running_coach.ingest.streams_store import load_stream

WINDOW_DAYS = rp.TANDA_WEEKS * 7
TREND_WEEKS = 12
INDOOR = {"treadmill_running", "indoor_running"}  # distanza stimata dall'orologio: esclusa dalle prestazioni


def _runs(session: Session, start: date, end: date) -> list[Activity]:
    return list(session.scalars(
        select(Activity).where(
            Activity.sport_group == "running",
            Activity.start_time_local >= datetime.combine(start, datetime.min.time()),
            Activity.start_time_local < datetime.combine(end + timedelta(days=1), datetime.min.time()),
        ).order_by(Activity.start_time_local)
    ))


def _efforts_by_activity(session: Session, runs: list[Activity]) -> dict[int, dict[float, float]]:
    ids = [a.id for a in runs if a.sport not in INDOOR and (a.distance_m or 0) >= rp.EFFORT_DISTANCES_M[0]]
    out: dict[int, dict[float, float]] = {}
    if not ids:
        return out
    for row in session.scalars(select(ActivityStream).where(ActivityStream.activity_id.in_(ids))):
        st = load_stream(row.data)
        out[row.activity_id] = rp.best_efforts(st.t, st.distance)
    return out


def _vo2max_at(session: Session, day: date) -> float | None:
    v = session.scalar(select(DailyWellness.vo2max).where(DailyWellness.day <= day, DailyWellness.vo2max.is_not(None))
                       .order_by(DailyWellness.day.desc()).limit(1))
    if v:
        return v
    end = datetime.combine(day, datetime.max.time())
    return session.scalar(select(Activity.vo2max).where(Activity.vo2max.is_not(None), Activity.start_time_local <= end)
                          .order_by(Activity.start_time_local.desc()).limit(1))


def _window(runs: list[Activity], efforts: dict[int, dict[float, float]], end: date, first_day: date | None):
    start = end - timedelta(days=WINDOW_DAYS - 1)
    sel = [a for a in runs if start <= a.start_time_local.date() <= end]
    dist = sum(a.distance_m or 0 for a in sel)
    dur = sum(a.duration_s or 0 for a in sel)
    best: dict[float, float] = {}
    for a in sel:
        for d, t in efforts.get(a.id, {}).items():
            best[d] = min(best.get(d, t), t)
    weeks = WINDOW_DAYS / 7
    if first_day:
        weeks = min(weeks, max(0.0, (end - first_day).days + 1) / 7)
    longest = max((a.distance_m or 0 for a in sel if a.start_time_local.date() > end - timedelta(days=42)), default=0)
    return {
        "efforts": sorted(best.items()),
        "weekly_km": dist / 1000 / (WINDOW_DAYS / 7) if sel else None,
        "mean_pace": dur / (dist / 1000) if dist > 0 else None,
        "weeks_of_data": weeks,
        "longest_6w_km": longest / 1000,
    }


def prediction(session: Session, today: date) -> dict[str, Any]:
    goal = settings_store.get(session, "goal_race")
    target = goal["target_time_s"] if goal and abs(goal.get("distance_km", 0) - 42.195) < 0.1 else None
    first = session.scalar(select(Activity.start_time_local).where(Activity.sport_group == "running")
                           .order_by(Activity.start_time_local).limit(1))
    first_day = first.date() if first else None
    trend_start = today - timedelta(weeks=TREND_WEEKS - 1) - timedelta(days=WINDOW_DAYS)
    runs = _runs(session, trend_start, today)
    efforts = _efforts_by_activity(session, runs)

    def at(end: date) -> tuple[dict, dict]:
        w = _window(runs, efforts, end, first_day)
        return rp.predict(w["efforts"], _vo2max_at(session, end), w["weekly_km"], w["mean_pace"],
                          w["weeks_of_data"], target), w

    current, w = at(today)
    trend = []
    for k in range(TREND_WEEKS - 1, -1, -1):
        end = today - timedelta(weeks=k)
        p, _ = at(end)
        trend.append({"day": end.isoformat(), "central_s": p["central_s"],
                      **{m["id"]: m["time_s"] for m in p["methods"]}})

    warnings = []
    if w["longest_6w_km"] < 28:
        warnings.append(f"Il lungo più lungo delle ultime 6 settimane è di {round(w['longest_6w_km'])} km: la "
                        "resistenza specifica per la maratona non è ancora testata, le stime indicano il potenziale.")
    if w["weekly_km"] is not None and w["weekly_km"] < 50:
        warnings.append(f"Volume medio di {round(w['weekly_km'])} km a settimana: sotto i 50 km la seconda metà "
                        "della maratona tende a rallentare più di quanto dicano VDOT e VO2 max.")
    if not any(d >= 10000 for d, _ in w["efforts"]):
        warnings.append("Nessuno sforzo da almeno 10 km nelle ultime 8 settimane: la stima da prestazioni è debole.")

    return {
        **current, "goal": goal, "trend": trend, "warnings": warnings,
        "inputs": {"weekly_km": round(w["weekly_km"], 1) if w["weekly_km"] else None,
                   "mean_pace_s_km": round(w["mean_pace"]) if w["mean_pace"] else None,
                   "longest_6w_km": round(w["longest_6w_km"], 1),
                   "efforts": [{"distance_m": d, "time_s": round(t)} for d, t in w["efforts"]]},
        "disclaimer": "Stime statistiche, non una previsione garantita: caldo, percorso, alimentazione e gestione "
                      "della gara contano quanto la forma.",
    }
