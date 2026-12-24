"""Statistiche di un tratto della corsa (lap, km o fascia di passo) dalla serie al secondo, dinamiche incluse."""

from __future__ import annotations

import math

import numpy as np

from running_coach.analytics.gap import grade_adjusted_speed, grade_from_altitude
from running_coach.analytics.streams import RunStream, moving_mask, sample_durations, weighted_mean

# Nome nella serie → (chiave in uscita, fattore di conversione, decimali)
DYNAMICS = {
    "cadence_spm": ("cadence_spm", 1.0, 0),
    "step_length_mm": ("step_cm", 0.1, 0),
    "gct_ms": ("gct_ms", 1.0, 0),
    "gct_balance_pct": ("gct_balance_pct", 1.0, 1),
    "vertical_oscillation_mm": ("vo_cm", 0.1, 1),
    "vertical_ratio_pct": ("vr_pct", 1.0, 1),
    "power_w": ("power_w", 1.0, 0),
}


def _r(v: float, digits: int) -> float | None:
    if v is None or math.isnan(v):
        return None
    return round(v, digits) if digits else round(v)


def gap_speed(st: RunStream) -> np.ndarray:
    if st.altitude is None or np.all(np.isnan(st.altitude)):
        return st.speed
    return grade_adjusted_speed(st.speed, grade_from_altitude(st.distance, st.altitude))


def dynamics(st: RunStream, mask: np.ndarray, weights: np.ndarray | None = None) -> dict[str, float | None]:
    """Medie pesate sul tempo delle dinamiche di corsa nei campioni selezionati (solo in movimento)."""
    w = sample_durations(st.t) if weights is None else weights
    m = mask & moving_mask(st.speed)
    out: dict[str, float | None] = {}
    for src, (key, factor, digits) in DYNAMICS.items():
        arr = st.extra.get(src)
        out[key] = None if arr is None or not np.any(m) else _r(weighted_mean(arr[m], w[m]) * factor, digits)
    return out


def segment_stats(st: RunStream, start_s: float, end_s: float) -> dict[str, float | None]:
    """Tratto [start_s, end_s) in secondi dall'inizio: distanza, velocità, GAP, FC media e max, dinamiche."""
    w = sample_durations(st.t)
    mask = (st.t >= st.t[0] + start_s) & (st.t < st.t[0] + end_s)
    if not np.any(mask):
        return {}
    gap = gap_speed(st)
    hr = st.heart_rate[mask]
    return {
        "gap_speed_ms": _r(weighted_mean(gap[mask], w[mask]), 3),
        "max_hr": None if np.all(np.isnan(hr)) else round(float(np.nanmax(hr))),
        **dynamics(st, mask, w),
    }


def dynamics_at_speed(st: RunStream, speed_ms: float, tolerance: float = 0.04) -> tuple[float, dict]:
    """Dinamiche dei soli campioni a velocità entro ±tolerance da speed_ms. Restituisce (secondi, dinamiche)."""
    w = sample_durations(st.t)
    sp = np.nan_to_num(st.speed, nan=0.0)
    mask = np.abs(sp - speed_ms) <= speed_ms * tolerance
    return float(w[mask].sum()), dynamics(st, mask, w)
