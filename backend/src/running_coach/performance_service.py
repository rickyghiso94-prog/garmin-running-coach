"""Recupero, carico e performance: aggrega DB e analytics per le pagine e i briefing."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta
from statistics import median
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from running_coach import settings_store
from running_coach.analytics import load as load_mod
from running_coach.analytics import recovery
from running_coach.analytics.technique import PACE_BANDS, combine_band_runs, pace_band_dynamics
from running_coach.db.models import Activity, ActivityStream, DailyWellness, DerivedActivity
from running_coach.ingest.streams_store import load_stream
from running_coach.insights.labels import EASY_TE_LABELS


def _date(v: Any) -> date:
    return v if isinstance(v, date) and not isinstance(v, datetime) else v.date()


def loads_by_day(session: Session) -> dict[date, float]:
    rows = session.execute(select(Activity.start_time_local, Activity.training_load)).all()
    out: dict[date, float] = defaultdict(float)
    for start, load in rows:
        out[_date(start)] += load or 0.0
    return dict(out)


def load_series(session: Session, end: date) -> list[dict]:
    loads = loads_by_day(session)
    if not loads:
        return []
    return load_mod.fitness_fatigue(load_mod.daily_load_series(loads, min(loads), end))


def _wellness(session: Session) -> list[DailyWellness]:
    return list(session.scalars(select(DailyWellness).order_by(DailyWellness.day)))


def _maps(rows: list[DailyWellness], attr: str) -> dict[date, float]:
    return {r.day: v for r in rows if (v := getattr(r, attr)) is not None}


def readiness(session: Session, today: date) -> dict[str, Any]:
    rows = _wellness(session)
    day = max((r.day for r in rows if r.day <= today), default=today)
    hrv = recovery.hrv_assessment(_maps(rows, "hrv_night_ms"), day)
    rhr = recovery.rhr_assessment(_maps(rows, "resting_hr"), day)
    sleep = recovery.sleep_assessment(_maps(rows, "sleep_s"), _maps(rows, "sleep_need_s"), day)
    series = load_series(session, today)
    point = next((p for p in reversed(series) if p["day"] <= today), None)
    load_level, load_text = load_mod.load_status(point) if point else ("na", "Nessun carico registrato.")
    signals = {
        "hrv": hrv, "rhr": rhr, "sleep": sleep,
        "load": {"level": load_level, "text": load_text,
                 **({k: point[k] for k in ("atl", "ctl", "tsb", "acwr")} if point else {})},
    }
    color, summary = recovery.overall([s["level"] for s in signals.values()])
    row = next((r for r in rows if r.day == day), None)
    return {
        "day": day.isoformat(), "stale": day < today, "color": color, "summary": summary, "signals": signals,
        "garmin": {"hrv_status": row.hrv_status if row else None,
                   "body_battery_max": row.body_battery_max if row else None,
                   "sleep_score": row.sleep_score if row else None},
        "disclaimer": "Indicatori per orientare l'allenamento rispetto alla tua normalità, non diagnosi mediche.",
    }


def recovery_series(session: Session, today: date, days: int) -> list[dict[str, Any]]:
    rows = _wellness(session)
    hrv = _maps(rows, "hrv_night_ms")
    start = today - timedelta(days=days - 1)
    out = []
    for r in rows:
        if r.day < start or r.day > today:
            continue
        a = recovery.hrv_assessment(hrv, r.day)
        out.append({
            "day": r.day.isoformat(), "resting_hr": r.resting_hr, "hrv": r.hrv_night_ms, "hrv_avg7": a.get("avg7"),
            "hrv_low": a.get("low"), "hrv_high": a.get("high"), "hrv_status": r.hrv_status,
            "sleep_h": round(r.sleep_s / 3600, 2) if r.sleep_s else None,
            "sleep_need_h": round(r.sleep_need_s / 3600, 2) if r.sleep_need_s else None,
            "sleep_score": r.sleep_score, "body_battery_max": r.body_battery_max, "stress": r.stress_avg,
        })
    return out


def _week_start(d: date) -> date:
    return d - timedelta(days=d.weekday())


def _activities_since(session: Session, first: date) -> list[tuple[Activity, DerivedActivity | None]]:
    return [tuple(r) for r in session.execute(
        select(Activity, DerivedActivity)
        .outerjoin(DerivedActivity, DerivedActivity.activity_id == Activity.id)
        .where(Activity.start_time_local >= datetime.combine(first, datetime.min.time()))
        .order_by(Activity.start_time_local)
    ).all()]


def _bucket(label: str) -> dict[str, Any]:
    return {"week": label, "km": 0.0, "runs": 0, "time_s": 0.0, "load": 0.0, "other": 0,
            "z_low_s": 0.0, "z_mid_s": 0.0, "z_high_s": 0.0, "_ef": [], "_cad": [], "_gct": [], "_long": 0.0}


def window_stats(session: Session, start: date, end: date, label: str = "") -> dict[str, Any]:
    """Come una riga di weekly_stats, ma su una finestra qualsiasi [start, end] (estremi inclusi)."""
    b = _bucket(label or start.isoformat())
    for a, d in _activities_since(session, start):
        if _date(a.start_time_local) <= end:
            _add(b, a, d)
    return _finish(b)


def weekly_stats(session: Session, today: date, weeks: int) -> list[dict[str, Any]]:
    """Per settimana (da lunedì): volume, carico, distribuzione d'intensità, EF e dinamiche delle corse facili."""
    first = _week_start(today) - timedelta(weeks=weeks - 1)
    buckets = {first + timedelta(weeks=i): _bucket((first + timedelta(weeks=i)).isoformat()) for i in range(weeks)}
    for a, d in _activities_since(session, first):
        b = buckets.get(_week_start(_date(a.start_time_local)))
        if b is not None:
            _add(b, a, d)
    return [_finish(b) for b in buckets.values()]


def _add(b: dict[str, Any], a: Activity, d: DerivedActivity | None) -> None:
    b["time_s"] += a.duration_s or 0
    b["load"] += a.training_load or 0
    if a.sport_group != "running":
        b["other"] += 1
        return
    b["runs"] += 1
    km = (a.distance_m or 0) / 1000
    b["km"] += km
    b["_long"] = max(b["_long"], km)
    z = (d.hr_zone_seconds if d else None) or {}
    b["z_low_s"] += z.get("Z0", 0) + z.get("Z1", 0) + z.get("Z2", 0)
    b["z_mid_s"] += z.get("Z3", 0)
    b["z_high_s"] += z.get("Z4", 0) + z.get("Z5", 0)
    if a.te_label in EASY_TE_LABELS:
        if d and d.efficiency_factor and d.ef_reliability in ("alta", "media"):
            b["_ef"].append(d.efficiency_factor)
        if a.avg_cadence_spm:
            b["_cad"].append(a.avg_cadence_spm)
        if a.avg_gct_ms:
            b["_gct"].append(a.avg_gct_ms)


def _finish(b: dict[str, Any]) -> dict[str, Any]:
    zt = b["z_low_s"] + b["z_mid_s"] + b["z_high_s"]
    return {
        **{k: v for k, v in b.items() if not k.startswith("_")},
        "km": round(b["km"], 1), "load": round(b["load"]), "longest_km": round(b["_long"], 1),
        "z_low_pct": round(b["z_low_s"] / zt * 100) if zt else None,
        "z_mid_pct": round(b["z_mid_s"] / zt * 100) if zt else None,
        "z_high_pct": round(b["z_high_s"] / zt * 100) if zt else None,
        "ef_easy": round(median(b["_ef"]), 3) if b["_ef"] else None,
        "cadence_easy": round(median(b["_cad"])) if b["_cad"] else None,
        "gct_easy": round(median(b["_gct"])) if b["_gct"] else None,
    }


BAND_MIN_RELIABLE = 15  # minuti in una fascia nella settimana: sotto, il dato è a bassa affidabilità


def race_speed(session: Session) -> float | None:
    goal = settings_store.get(session, "goal_race") or {}
    km, sec = goal.get("distance_km"), goal.get("target_time_s")
    return km * 1000 / sec if km and sec else None


def band_dynamics_weekly(session: Session, today: date, weeks: int) -> dict[str, Any]:
    """Dinamiche (cadenza, contatto al suolo, rapporto verticale) per settimana e per fascia di ritmo.

    Fasce rispetto al passo gara obiettivo, su velocità corretta per la pendenza (GAP).
    """
    speed = race_speed(session)
    first = _week_start(today) - timedelta(weeks=weeks - 1)
    labels = [(first + timedelta(weeks=i)).isoformat() for i in range(weeks)]
    per: dict[str, dict[str, list[dict[str, Any]]]] = {k: defaultdict(list) for k, *_ in PACE_BANDS}
    if speed:
        rows = session.execute(
            select(Activity.start_time_local, ActivityStream.data)
            .join(ActivityStream, ActivityStream.activity_id == Activity.id)
            .where(Activity.sport_group == "running",
                   Activity.start_time_local >= datetime.combine(first, datetime.min.time()))
        ).all()
        for start, data in rows:
            week = _week_start(_date(start)).isoformat()
            for key, vals in pace_band_dynamics(load_stream(data), speed).items():
                per[key][week].append(vals)
    bands = []
    for key, label, *_ in PACE_BANDS:
        points = []
        for w in labels:
            c = combine_band_runs(per[key].get(w, []))
            if c:
                c["reliability"] = "bassa" if c["minutes"] < BAND_MIN_RELIABLE else "media"
            points.append({"week": w, **(c or {})})
        bands.append({"key": key, "label": label, "points": points,
                      "minutes": sum(p.get("minutes", 0) for p in points)})
    return {"race_pace_s_km": round(1000 / speed) if speed else None, "bands": bands}


def vo2max_series(session: Session) -> list[dict[str, Any]]:
    rows = session.execute(select(DailyWellness.day, DailyWellness.vo2max)
                           .where(DailyWellness.vo2max.is_not(None)).order_by(DailyWellness.day)).all()
    return [{"day": d.isoformat(), "vo2max": v} for d, v in rows]


def performance(session: Session, today: date, days: int = 180) -> dict[str, Any]:
    start = today - timedelta(days=days - 1)
    series = [dict(p, day=p["day"].isoformat()) for p in load_series(session, today) if p["day"] >= start]
    return {
        "load": series,
        "weeks": weekly_stats(session, today, weeks=max(1, days // 7)),
        "last7": window_stats(session, today - timedelta(days=6), today),
        "prev7": window_stats(session, today - timedelta(days=13), today - timedelta(days=7)),
        "dynamics_by_pace": band_dynamics_weekly(session, today, weeks=max(1, days // 7)),
        "vo2max": [v for v in vo2max_series(session) if v["day"] >= start.isoformat()],
        "history_days": (today - min(loads_by_day(session) or {today: 0})).days + 1,
        "notes": [
            "Carico = Training Load Garmin di tutte le attività. CTL 42 giorni (forma di fondo), "
            "ATL 7 giorni (fatica), "
            "TSB = forma (positiva = fresco, molto negativa = affaticato).",
            "EF e dinamiche settimanali: mediana delle corse facili, per confronti omogenei.",
            "Dinamiche per fascia di ritmo: media pesata sul tempo dei tratti di ogni fascia (passo corretto per "
            f"la pendenza, rispetto al passo gara). Sotto {BAND_MIN_RELIABLE} minuti nella settimana il dato è "
            "a bassa affidabilità.",
        ],
    }


def wellness_days(session: Session) -> int:
    return session.scalar(select(func.count()).select_from(DailyWellness)) or 0
