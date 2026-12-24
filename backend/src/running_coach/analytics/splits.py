"""Parziali per chilometro di una corsa."""

from __future__ import annotations

import math

import numpy as np

from running_coach.analytics.segments import dynamics
from running_coach.analytics.streams import RunStream, sample_durations, weighted_mean

MIN_LAST_SPLIT_M = 200.0  # l'ultimo parziale incompleto si riporta solo se è almeno di 200 m


def km_splits(st: RunStream) -> list[dict]:
    """Un parziale per ogni km: durata, FC media, dislivello netto (se c'è l'altitudine)."""
    if len(st.t) < 2:
        return []
    dist = np.maximum.accumulate(np.nan_to_num(st.distance, nan=0.0))
    total = float(dist[-1])
    if total < MIN_LAST_SPLIT_M:
        return []
    bounds = [float(b) for b in range(0, int(total) + 1, 1000)]
    if total - bounds[-1] >= MIN_LAST_SPLIT_M:
        bounds.append(total)
    times = np.interp(bounds, dist, st.t)
    has_alt = st.altitude is not None and not np.all(np.isnan(st.altitude))
    alts = np.interp(bounds, dist, st.altitude) if has_alt else None
    w = sample_durations(st.t)
    out = []
    for i in range(len(bounds) - 1):
        mask = (dist >= bounds[i]) & (dist < bounds[i + 1])
        hr = weighted_mean(st.heart_rate[mask], w[mask]) if np.any(mask) else float("nan")
        length = bounds[i + 1] - bounds[i]
        out.append({
            "km": i + 1,
            "distance_m": round(length),
            "duration_s": round(float(times[i + 1] - times[i])),
            "pace_s_per_km": round(float(times[i + 1] - times[i]) / length * 1000) if length > 0 else None,
            "avg_hr": None if math.isnan(hr) else round(hr),
            "elev_delta_m": (None if alts is None or np.isnan(alts[i:i + 2]).any()
                             else round(float(alts[i + 1] - alts[i]))),
            **dynamics(st, mask, w),
        })
    return out
