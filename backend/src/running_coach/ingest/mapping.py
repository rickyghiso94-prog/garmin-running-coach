"""Mappatura dei JSON della Garmin Personal API sui campi del modello.

Unità verificate il 2026-12-23 confrontando JSON e FIT della stessa corsa
(vedi docs/research/personal-api-validation.md):
distanza m, durate s, velocità m/s, GCT ms, oscillazione verticale cm, lunghezza del passo cm,
rapporto verticale %, cadenza passi/min.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

RUNNING_KEYS = ("running", "track_running", "treadmill_running", "trail_running", "virtual_run", "indoor_running")


def sport_group(type_key: str) -> str:
    k = (type_key or "").lower()
    if k in RUNNING_KEYS or k.endswith("_running") or k == "running":
        return "running"
    if k.startswith("tennis") or k in ("padel", "squash", "badminton", "pickleball"):
        return "tennis"
    if k in ("strength_training", "hiit", "indoor_cardio", "fitness_equipment"):
        return "strength"
    return "other"


def _dt(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("T", " ").split(".")[0])
    except ValueError:
        return None


def _f(d: dict[str, Any], key: str) -> float | None:
    v = d.get(key)
    return float(v) if isinstance(v, (int, float)) else None


def activity_fields(summary: dict[str, Any]) -> dict[str, Any]:
    """Campi di `Activity` da un elemento di `search_activities`."""
    type_key = (summary.get("activityType") or {}).get("typeKey", "unknown")
    zones = [summary.get(f"hrTimeInZone_{i}") for i in range(1, 6)]
    return {
        "provider_activity_id": str(summary["activityId"]),
        "start_time_local": _dt(summary.get("startTimeLocal")),
        "start_time_utc": _dt(summary.get("startTimeGMT")),
        "sport": type_key,
        "sport_group": sport_group(type_key),
        "name": summary.get("activityName"),
        "duration_s": _f(summary, "duration"),
        "moving_duration_s": _f(summary, "movingDuration"),
        "elapsed_s": _f(summary, "elapsedDuration"),
        "distance_m": _f(summary, "distance"),
        "avg_speed_ms": _f(summary, "averageSpeed"),
        "avg_gap_speed_ms": _f(summary, "avgGradeAdjustedSpeed"),
        "avg_hr": _f(summary, "averageHR"),
        "max_hr": _f(summary, "maxHR"),
        "avg_power_w": _f(summary, "avgPower"),
        "norm_power_w": _f(summary, "normPower"),
        "avg_cadence_spm": _f(summary, "averageRunningCadenceInStepsPerMinute"),
        "avg_gct_ms": _f(summary, "avgGroundContactTime"),
        "avg_gct_balance_pct": _f(summary, "avgGroundContactBalance"),
        "avg_vertical_oscillation_cm": _f(summary, "avgVerticalOscillation"),
        "avg_vertical_ratio_pct": _f(summary, "avgVerticalRatio"),
        "avg_stride_cm": _f(summary, "avgStrideLength"),
        "elevation_gain_m": _f(summary, "elevationGain"),
        "elevation_loss_m": _f(summary, "elevationLoss"),
        "training_load": _f(summary, "activityTrainingLoad"),
        "aerobic_te": _f(summary, "aerobicTrainingEffect"),
        "anaerobic_te": _f(summary, "anaerobicTrainingEffect"),
        "te_label": summary.get("trainingEffectLabel"),
        "vo2max": _f(summary, "vO2MaxValue"),
        "hr_zone_seconds_provider": zones if any(isinstance(z, (int, float)) for z in zones) else None,
    }


def feedback_fields(detail: dict[str, Any]) -> dict[str, Any] | None:
    """RPE, feel e compliance dal dettaglio attività. None se non c'è nessun feedback."""
    s = detail.get("summaryDTO") or {}
    fields = {
        "rpe_raw": _f(s, "directWorkoutRpe"),
        "feel_raw": _f(s, "directWorkoutFeel"),
        "compliance_score": _f(s, "directWorkoutComplianceScore"),
    }
    return fields if any(v is not None for v in fields.values()) else None


def planned_workout_fields(workouts: Any) -> dict[str, Any] | None:
    """Primo workout associato all'attività (Garmin Coach o workout manuale)."""
    if not isinstance(workouts, list) or not workouts:
        return None
    w = workouts[0]
    return {
        "name": w.get("workoutName"),
        "sport": w.get("sport"),
        "phrase": w.get("workoutPhrase"),
        "steps": w.get("steps") or [],
    }


def running_zone_floors(hr_zones: Any) -> list[int] | None:
    """Soglie Z1…Z5 per la corsa (o quelle di default) dalla risposta `get_heart_rate_zones`."""
    if not isinstance(hr_zones, list):
        return None
    by_sport = {z.get("sport"): z for z in hr_zones if isinstance(z, dict)}
    z = by_sport.get("RUNNING") or by_sport.get("DEFAULT")
    if not z:
        return None
    floors = [z.get(f"zone{i}Floor") for i in range(1, 6)]
    return [int(f) for f in floors] if all(isinstance(f, (int, float)) for f in floors) else None
