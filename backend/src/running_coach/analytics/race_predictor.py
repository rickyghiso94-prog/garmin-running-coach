"""Stima del tempo in maratona con tre metodi indipendenti. Funzioni pure, senza I/O.

1. **Migliori prestazioni recenti → VDOT (Daniels & Gilbert).** Dalle migliori prestazioni su 5, 10, 15 km e mezza
   dentro le corse si ricava il VDOT; dal VDOT il tempo equivalente in maratona. Se negli allenamenti non ci sono
   sforzi massimali la stima è prudente (sottostima la forma).
2. **VO2 max di Garmin trattato come VDOT.** Di solito ottimistico in maratona: non tiene conto del volume.
3. **Tanda (2011)**, specifico per la maratona amatoriale: usa i km medi settimanali e il passo medio di allenamento
   delle ultime 8 settimane. Passo maratona (s/km) = 17,1 + 140·e^(−0,0053·K) + 0,55·P.

Nessuno dei tre è una previsione garantita: l'app mostra l'intervallo e l'accordo tra i metodi.
"""

from __future__ import annotations

import math
from statistics import median

import numpy as np

MARATHON_M = 42195.0
EFFORT_DISTANCES_M = (5000.0, 10000.0, 15000.0, 21097.5)
TANDA_WEEKS = 8
ALGO_VERSION = 1


# ---------- Daniels & Gilbert ----------
def _vo2_cost(v_m_min: float) -> float:
    return -4.60 + 0.182258 * v_m_min + 0.000104 * v_m_min**2


def _pct_max(t_min: float) -> float:
    return 0.8 + 0.1894393 * math.exp(-0.012778 * t_min) + 0.2989558 * math.exp(-0.1932605 * t_min)


def vdot_from_performance(distance_m: float, time_s: float) -> float:
    t_min = time_s / 60
    return _vo2_cost(distance_m / t_min) / _pct_max(t_min)


def time_from_vdot(vdot: float, distance_m: float) -> float:
    """Tempo (s) sulla distanza che corrisponde al VDOT: bisezione, il VDOT cala al crescere del tempo."""
    lo, hi = 60.0, 12 * 3600.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if vdot_from_performance(distance_m, mid) > vdot:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


# ---------- Migliori prestazioni dentro una corsa ----------
def best_effort_s(t: np.ndarray, distance: np.ndarray, target_m: float) -> float | None:
    """Tempo minimo per coprire `target_m` metri consecutivi (con interpolazione lineare sulla distanza)."""
    if len(t) < 2 or not np.isfinite(distance[-1]) or distance[-1] - distance[0] < target_m:
        return None
    d = np.maximum.accumulate(np.nan_to_num(distance, nan=0.0))
    ends = d + target_m
    j = np.searchsorted(d, ends, side="left")
    ok = j < len(d)
    if not ok.any():
        return None
    i_idx = np.nonzero(ok)[0]
    j_idx = j[ok]
    d0, d1 = d[j_idx - 1], d[j_idx]
    t0, t1 = t[j_idx - 1], t[j_idx]
    frac = np.where(d1 > d0, (ends[i_idx] - d0) / np.where(d1 > d0, d1 - d0, 1), 1.0)
    t_end = t0 + frac * (t1 - t0)
    durations = t_end - t[i_idx]
    durations = durations[durations > 0]
    return float(durations.min()) if len(durations) else None


def best_efforts(t: np.ndarray, distance: np.ndarray) -> dict[float, float]:
    out = {}
    for target in EFFORT_DISTANCES_M:
        v = best_effort_s(t, distance, target)
        if v is not None:
            out[target] = v
    return out


# ---------- Tanda ----------
def tanda_marathon_s(weekly_km: float, mean_pace_s_km: float) -> float:
    pace = 17.1 + 140.0 * math.exp(-0.0053 * weekly_km) + 0.55 * mean_pace_s_km
    return pace * MARATHON_M / 1000


# ---------- Sintesi ----------
def predict(
    efforts: list[tuple[float, float]],
    vo2max: float | None,
    weekly_km: float | None,
    mean_pace_s_km: float | None,
    weeks_of_data: float,
    target_s: float | None,
) -> dict:
    """`efforts`: (distanza m, tempo s) delle migliori prestazioni nelle ultime 8 settimane."""
    methods: list[dict] = []

    if efforts:
        best = max(efforts, key=lambda e: vdot_from_performance(*e))
        vd = vdot_from_performance(*best)
        methods.append({
            "id": "efforts", "name": "Migliori prestazioni recenti (VDOT)",
            "time_s": round(time_from_vdot(vd, MARATHON_M)),
            "detail": {"vdot": round(vd, 1), "distance_m": best[0], "time_s": round(best[1])},
            "note": "Prudente se negli allenamenti non hai corso a tutta: stima la forma dal tuo sforzo migliore.",
        })
    if vo2max:
        methods.append({
            "id": "vo2max", "name": "VO2 max Garmin", "time_s": round(time_from_vdot(vo2max, MARATHON_M)),
            "detail": {"vo2max": vo2max},
            "note": "Di solito ottimistica in maratona: non considera volume e resistenza specifica.",
        })
    if weekly_km and mean_pace_s_km and weeks_of_data >= TANDA_WEEKS * 0.75:
        methods.append({
            "id": "tanda", "name": "Volume e passo di allenamento (Tanda)",
            "time_s": round(tanda_marathon_s(weekly_km, mean_pace_s_km)),
            "detail": {"weekly_km": round(weekly_km, 1), "mean_pace_s_km": round(mean_pace_s_km)},
            "note": "Specifica per la maratona amatoriale: sale se aumentano i km e si abbassa il passo medio.",
        })

    if not methods:
        return {"methods": [], "range_s": None, "central_s": None, "agreement": None, "vs_target": None,
                "algo_version": ALGO_VERSION}
    times = [m["time_s"] for m in methods]
    central = median(times)
    spread = (max(times) - min(times)) / central
    agreement = "buono" if spread <= 0.04 else "discreto" if spread <= 0.08 else "basso"
    vs_target = None
    if target_s:
        delta = central - target_s
        if min(times) > target_s:
            verdict = "sopra"  # più lento dell'obiettivo con tutti i metodi
        elif max(times) < target_s:
            verdict = "sotto"
        else:
            verdict = "in_range"
        vs_target = {"delta_s": round(delta), "verdict": verdict}
    return {"methods": methods, "range_s": [min(times), max(times)], "central_s": round(central),
            "agreement": agreement, "vs_target": vs_target, "algo_version": ALGO_VERSION}
