"""Confronto tra workout pianificato (step con target) e lap eseguiti.

Formati verificati sui dati reali il 2026-12-24:
- targetType SPEED: targetValueLow/High in m/s · HEART_RATE: bpm · OPEN o None: nessun target
- durationType TIME: s · DISTANCE: m · REPEAT_UNTIL_STEPS_CMPLT: marcatore di ripetizione (non si esegue)
- ogni lap porta `workout_step_index` = stepIndex dello step eseguito (le ripetute producono più lap per step)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

# Margine attorno al range target entro cui si considera comunque "in target".
TOLERANCE = 0.02

REPEAT = "REPEAT_UNTIL_STEPS_CMPLT"


@dataclass(frozen=True)
class LapActual:
    step_index: int | None
    duration_s: float | None
    distance_m: float | None
    avg_speed_ms: float | None
    avg_hr: float | None


@dataclass(frozen=True)
class StepComparison:
    step_index: int
    intensity: str | None
    target_type: str  # SPEED, HEART_RATE, OPEN
    target_low: float | None
    target_high: float | None
    planned_duration_type: str | None
    planned_duration_value: float | None
    lap_number: int  # 1 = prima esecuzione dello step, 2 = seconda (ripetute)…
    actual_speed_ms: float | None
    actual_hr: float | None
    actual_duration_s: float | None
    actual_distance_m: float | None
    status: str  # in_target, faster, slower, hr_above, hr_below, no_target, no_data
    deviation_pct: float | None  # distanza dal bordo del range, in % (positivo = sopra)
    duration_completion: float | None  # eseguito / pianificato


def _num(v: Any) -> float | None:
    return float(v) if isinstance(v, (int, float)) else None


def _status(target_type: str, low: float, high: float, actual: float | None) -> tuple[str, float | None]:
    if actual is None:
        return "no_data", None
    lo, hi = min(low, high), max(low, high)
    if lo * (1 - TOLERANCE) <= actual <= hi * (1 + TOLERANCE):
        return "in_target", 0.0
    above = actual > hi
    dev = (actual - hi) / hi * 100 if above else (actual - lo) / lo * 100
    if target_type == "SPEED":
        return ("faster" if above else "slower"), round(dev, 1)
    return ("hr_above" if above else "hr_below"), round(dev, 1)


def compare_workout(steps: list[dict[str, Any]], laps: list[LapActual]) -> list[StepComparison]:
    """Una riga per ogni lap abbinato a uno step (le ripetute producono più righe per lo stesso step)."""
    by_index = {s.get("stepIndex"): s for s in steps if s.get("durationType") != REPEAT}
    seen: dict[int, int] = {}
    rows: list[StepComparison] = []
    for lap in laps:
        step = by_index.get(lap.step_index)
        if step is None:
            continue
        idx = int(step["stepIndex"])
        seen[idx] = seen.get(idx, 0) + 1
        target_type = str(step.get("targetType") or "OPEN")
        low, high = _num(step.get("targetValueLow")), _num(step.get("targetValueHigh"))
        if target_type in ("SPEED", "HEART_RATE") and low and high:
            actual = lap.avg_speed_ms if target_type == "SPEED" else lap.avg_hr
            status, dev = _status(target_type, low, high, actual)
        else:
            target_type, status, dev = "OPEN", "no_target", None
        dtype = step.get("durationType")
        dval = _num(step.get("durationValue"))
        ref = lap.duration_s if dtype == "TIME" else lap.distance_m if dtype == "DISTANCE" else None
        completion = round(ref / dval, 2) if ref and dval else None
        rows.append(
            StepComparison(
                step_index=idx,
                intensity=step.get("intensity"),
                target_type=target_type,
                target_low=low if target_type != "OPEN" else None,
                target_high=high if target_type != "OPEN" else None,
                planned_duration_type=dtype,
                planned_duration_value=dval,
                lap_number=seen[idx],
                actual_speed_ms=lap.avg_speed_ms,
                actual_hr=lap.avg_hr,
                actual_duration_s=lap.duration_s,
                actual_distance_m=lap.distance_m,
                status=status,
                deviation_pct=dev,
                duration_completion=completion,
            )
        )
    return rows


def missing_steps(steps: list[dict[str, Any]], laps: list[LapActual]) -> list[int]:
    """Step pianificati (non di ripetizione) senza nessun lap eseguito."""
    done = {lap.step_index for lap in laps}
    return [int(s["stepIndex"]) for s in steps if s.get("durationType") != REPEAT and s.get("stepIndex") not in done]
