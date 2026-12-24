"""Tempo trascorso nelle zone di frequenza cardiaca."""

from __future__ import annotations

import numpy as np

from running_coach.analytics.streams import sample_durations


def time_in_hr_zones(t: np.ndarray, heart_rate: np.ndarray, zone_floors: list[int]) -> dict[str, float]:
    """Secondi trascorsi in ogni zona.

    `zone_floors` sono le soglie minime di Z1…Z5 in bpm, crescenti (come le restituisce Garmin).
    Sotto la soglia di Z1 si conta in "Z0"; i campioni senza FC in "n/d".
    """
    if sorted(zone_floors) != list(zone_floors) or len(zone_floors) != 5:
        raise ValueError("servono 5 soglie crescenti (Z1…Z5)")
    dt = sample_durations(t)
    hr = np.asarray(heart_rate, dtype=float)
    result = {f"Z{i}": 0.0 for i in range(6)}
    result["n/d"] = float(dt[np.isnan(hr)].sum())
    valid = ~np.isnan(hr)
    zone_index = np.searchsorted(np.asarray(zone_floors), hr[valid], side="right")  # 0 = sotto Z1
    for z, d in zip(zone_index, dt[valid], strict=True):
        result[f"Z{z}"] += float(d)
    return result
