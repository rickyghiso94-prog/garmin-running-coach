"""Stima del profilo cardiaco dalle corse: FC massima osservata, stima della FC di soglia (LTHR), zone di Friel.

Sono STIME dai dati di allenamento, non un test di laboratorio:
- la FC massima osservata è un limite inferiore della FC massima vera
  (coincide solo se c'è stato uno sforzo massimale);
- la migliore media di 20' approssima la LTHR solo se quella corsa conteneva
  uno sforzo massimale di 20-30' (gara o test).
"""

from __future__ import annotations

import numpy as np

from running_coach.analytics.streams import RunStream, rolling_mean_time

MAX_HR_WINDOW_S = 30.0  # media mobile di 30": elimina i picchi spuri della fascia
LTHR_WINDOW_S = 20 * 60.0
MIN_HR_COVERAGE = 0.9  # almeno il 90% dei campioni della finestra con FC valida
# Per la soglia contano solo i tratti a ritmo costante: in una seduta a ripetute la media di 20' mescola
# sforzi e recuperi e sottostima la LTHR. Stesso criterio del decoupling (CV della velocità ≤ 12%).
MAX_SPEED_CV = 0.12
PLAUSIBLE_HR = (80.0, 230.0)

# Zone di Joe Friel per la corsa, in % della LTHR: soglia minima di Z1…Z5 (formato Garmin).
# Z1 < 85% (sotto il 65% non si conta come allenamento), Z2 85-89%, Z3 90-94%, Z4 95-99%, Z5 ≥ 100%.
FRIEL_FLOORS_PCT = (0.65, 0.85, 0.90, 0.95, 1.00)

HARD_TE_LABELS = {"TEMPO", "LACTATE_THRESHOLD", "THRESHOLD", "VO2MAX", "ANAEROBIC_CAPACITY"}
HARD_AEROBIC_TE = 4.0
HARD_RPE = 8.0


def _windowed_hr(st: RunStream, window_s: float) -> np.ndarray:
    """Media mobile della FC sulle sole finestre complete e con copertura sufficiente; NaN altrove."""
    hr = np.asarray(st.heart_rate, dtype=float)
    hr = np.where((hr >= PLAUSIBLE_HR[0]) & (hr <= PLAUSIBLE_HR[1]), hr, np.nan)
    mean = rolling_mean_time(st.t, hr, window_s)
    coverage = rolling_mean_time(st.t, (~np.isnan(hr)).astype(float), window_s)
    complete = (st.t - st.t[0]) >= window_s - 1
    return np.where(complete & (coverage >= MIN_HR_COVERAGE), mean, np.nan)


def sustained_max_hr(st: RunStream) -> float | None:
    """FC massima sostenuta per 30": robusta ai picchi isolati."""
    if len(st.t) < 2:
        return None
    w = _windowed_hr(st, MAX_HR_WINDOW_S)
    return None if np.all(np.isnan(w)) else float(np.nanmax(w))


def best_window_hr(st: RunStream, window_s: float = LTHR_WINDOW_S, max_speed_cv: float = MAX_SPEED_CV) -> float | None:
    """Migliore FC media su una finestra (20' di default) percorsa a ritmo costante."""
    if len(st.t) < 2 or st.t[-1] - st.t[0] < window_s - 1:
        return None
    w = _windowed_hr(st, window_s)
    speed = np.asarray(st.speed, dtype=float)
    m = rolling_mean_time(st.t, speed, window_s)
    m2 = rolling_mean_time(st.t, speed**2, window_s)
    with np.errstate(invalid="ignore", divide="ignore"):
        cv = np.sqrt(np.maximum(m2 - m**2, 0.0)) / m
    w = np.where(cv <= max_speed_cv, w, np.nan)
    return None if np.all(np.isnan(w)) else float(np.nanmax(w))


def is_hard_effort(te_label: str | None, aerobic_te: float | None, rpe: float | None) -> bool:
    """Seduta abbastanza intensa perché la sua migliore media di 20' dica qualcosa sulla soglia."""
    return (
        (te_label in HARD_TE_LABELS)
        or (aerobic_te is not None and aerobic_te >= HARD_AEROBIC_TE)
        or (rpe is not None and rpe >= HARD_RPE)
    )


def friel_floors(lthr: float) -> list[int]:
    """Soglie minime Z1…Z5 in bpm secondo Friel (corsa)."""
    return [round(lthr * p) for p in FRIEL_FLOORS_PCT]


def floors_pct_of(floors: list[int], lthr: float) -> list[float]:
    """Esprime delle soglie in % della LTHR (per confrontare le zone Garmin con quelle di Friel)."""
    return [round(f / lthr * 100, 1) for f in floors]
