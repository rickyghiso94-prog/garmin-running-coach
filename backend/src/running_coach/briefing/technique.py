"""Dati per il briefing: dettaglio di ogni lap e confronto della tecnica a parità di passo con lo storico."""

from __future__ import annotations

from datetime import timedelta
from statistics import median
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from running_coach.analytics import technique as tech
from running_coach.analytics.segments import dynamics_at_speed, segment_stats
from running_coach.analytics.streams import RunStream
from running_coach.db.models import Activity, ActivityStream
from running_coach.ingest.streams_store import load_stream
from running_coach.insights.labels import INTENSITY_LABELS, pace

BASELINE_DAYS = 90
BASELINE_MAX_RUNS = 15
BASELINE_MIN_RUNS = 3
MIN_SECONDS_AT_PACE = 120  # una corsa entra nel confronto se ha almeno 2' a quel passo
FAST_LAP_FACTOR = 1.08  # lap più veloci dell'8% della media: "passo delle ripetute"
TECH_KEYS = ["cadence_spm", "step_cm", "gct_ms", "gct_balance_pct", "vo_cm", "vr_pct", "power_w"]


def _step_target(step: dict[str, Any] | None) -> str:
    if not step:
        return "—"
    kind = str(step.get("targetType") or "OPEN")
    lo, hi = step.get("targetValueLow"), step.get("targetValueHigh")
    if kind == "SPEED" and lo and hi:
        return f"{pace(min(lo, hi))}–{pace(max(lo, hi))}".replace("/km–", "–")
    if kind == "HEART_RATE" and lo and hi:
        return f"FC {round(min(lo, hi))}–{round(max(lo, hi))}"
    return "libero"


def lap_rows(a: Activity, st: RunStream | None) -> list[dict[str, Any]]:
    """Un record per lap: segmento e target del piano, metri, tempo, passo, GAP, FC e dinamiche."""
    steps = {s.get("stepIndex"): s for s in (a.planned_workout.steps if a.planned_workout else [])}
    rows = []
    for lap in a.laps:
        step = steps.get(lap.workout_step_index)
        intensity = (step or {}).get("intensity") or (lap.intensity or "").upper() or None
        stats: dict[str, Any] = {}
        if st is not None and lap.start_offset_s is not None and lap.duration_s:
            stats = segment_stats(st, lap.start_offset_s, lap.start_offset_s + lap.duration_s)
        rows.append({
            "n": lap.lap_index + 1,
            "segment": INTENSITY_LABELS.get(intensity or "", (intensity or "—").capitalize()),
            "target": _step_target(step),
            "distance_m": round(lap.distance_m) if lap.distance_m else None,
            "duration_s": lap.duration_s,
            "speed_ms": lap.avg_speed_ms,
            "avg_hr": round(lap.avg_hr) if lap.avg_hr else None,
            **stats,
        })
    return rows


def _reference_speeds(a: Activity, laps: list[dict[str, Any]]) -> list[tuple[str, float]]:
    refs: list[tuple[str, float]] = []
    if a.avg_speed_ms:
        refs.append(("passo medio della corsa", a.avg_speed_ms))
        fast = [r["speed_ms"] for r in laps if r.get("speed_ms") and r["speed_ms"] > a.avg_speed_ms * FAST_LAP_FACTOR
                and (r.get("duration_s") or 0) >= 60]
        if fast:
            refs.append(("passo dei tratti veloci", median(fast)))
    return refs


def technique_baseline(session: Session, a: Activity, st: RunStream | None,
                       laps: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Per ogni passo di riferimento: dinamiche di oggi contro la mediana delle corse precedenti allo stesso passo."""
    if st is None:
        return []
    since = a.start_time_local - timedelta(days=BASELINE_DAYS)
    previous = session.execute(
        select(ActivityStream.data)
        .join(Activity, Activity.id == ActivityStream.activity_id)
        .where(Activity.sport_group == "running", Activity.start_time_local < a.start_time_local,
               Activity.start_time_local >= since)
        .order_by(Activity.start_time_local.desc())
        .limit(BASELINE_MAX_RUNS)
    ).scalars().all()
    prev_streams = [load_stream(blob) for blob in previous]

    out = []
    for label, speed in _reference_speeds(a, laps):
        secs, today = dynamics_at_speed(st, speed)
        if secs < MIN_SECONDS_AT_PACE:
            continue
        history: dict[str, list[float]] = {k: [] for k in TECH_KEYS}
        runs = 0
        for ps in prev_streams:
            psecs, dyn = dynamics_at_speed(ps, speed)
            if psecs < MIN_SECONDS_AT_PACE:
                continue
            runs += 1
            for k in TECH_KEYS:
                if dyn.get(k) is not None:
                    history[k].append(dyn[k])
        baseline = {k: (round(median(v), 1) if len(v) >= BASELINE_MIN_RUNS else None) for k, v in history.items()}
        out.append({"label": label, "pace": pace(speed), "seconds_today": round(secs), "runs": runs,
                    "today": today, "baseline": baseline})
    return out


def run_technique(st: RunStream | None, baseline_rows: list[dict[str, Any]],
                  whole_run: dict[str, Any]) -> dict[str, Any] | None:
    """Lettura completa della tecnica della corsa: valori, fasce, confronto con lo storico, fatica."""
    if st is None:
        return None
    ref = baseline_rows[0] if baseline_rows else None
    today = ref["today"] if ref else whole_run
    if not any(today.get(k) is not None for k in TECH_KEYS):
        return None
    result = tech.analyze(today, ref["baseline"] if ref else None, tech.fatigue_drift(st))
    result["reference"] = {"pace": ref["pace"], "runs": ref["runs"]} if ref else None
    return result
