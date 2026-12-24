"""Serie temporali di una corsa e utilità di base (pesi temporali, filtro delle soste).

Tutte le funzioni sono pure: ricevono array e restituiscono valori, senza I/O.
I campioni possono essere irregolari (registrazione "smart" di Garmin): ogni media è pesata sul tempo.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

# Sotto questa velocità il campione è considerato una sosta (circa 33 min/km).
MOVING_SPEED_MIN = 0.5  # m/s


@dataclass(frozen=True)
class RunStream:
    """Serie di una corsa. `t` è in secondi dall'inizio; gli altri array hanno la stessa lunghezza.

    I valori mancanti sono NaN (per esempio FC assente per qualche secondo).
    """

    t: np.ndarray  # s
    distance: np.ndarray  # m, cumulativa
    speed: np.ndarray  # m/s
    heart_rate: np.ndarray  # bpm
    altitude: np.ndarray | None = None  # m
    extra: dict[str, np.ndarray] = field(default_factory=dict)  # cadenza, potenza, dinamiche…

    def __post_init__(self) -> None:
        n = len(self.t)
        for name in ("distance", "speed", "heart_rate"):
            if len(getattr(self, name)) != n:
                raise ValueError(f"{name}: lunghezza {len(getattr(self, name))} diversa da t ({n})")
        if self.altitude is not None and len(self.altitude) != n:
            raise ValueError("altitude: lunghezza diversa da t")
        if n > 1 and np.any(np.diff(self.t) <= 0):
            raise ValueError("t deve essere strettamente crescente")


def sample_durations(t: np.ndarray) -> np.ndarray:
    """Durata rappresentata da ogni campione: distanza dal campione successivo.

    L'ultimo campione riceve la mediana degli intervalli. Gli intervalli oltre 30 s (pause dell'orologio)
    sono limitati alla mediana, così una pausa non pesa come corsa.
    """
    if len(t) == 0:
        return np.array([])
    if len(t) == 1:
        return np.array([1.0])
    dt = np.diff(t).astype(float)
    median = float(np.median(dt))
    dt = np.where(dt > 30.0, median, dt)
    return np.append(dt, median)


def weighted_mean(values: np.ndarray, weights: np.ndarray) -> float:
    """Media pesata che ignora i NaN. Restituisce NaN se non resta nulla."""
    mask = ~np.isnan(values) & (weights > 0)
    if not np.any(mask):
        return float("nan")
    return float(np.average(values[mask], weights=weights[mask]))


def moving_mask(speed: np.ndarray) -> np.ndarray:
    """True dove l'atleta si sta muovendo."""
    return np.nan_to_num(speed, nan=0.0) >= MOVING_SPEED_MIN


def rolling_mean_time(t: np.ndarray, values: np.ndarray, window_s: float) -> np.ndarray:
    """Media mobile all'indietro su una finestra di tempo (non di campioni). Ignora i NaN."""
    out = np.full(len(values), np.nan)
    v = np.nan_to_num(values, nan=0.0)
    valid = (~np.isnan(values)).astype(float)
    cs_v = np.concatenate(([0.0], np.cumsum(v)))
    cs_n = np.concatenate(([0.0], np.cumsum(valid)))
    start = np.searchsorted(t, t - window_s, side="left")
    idx = np.arange(len(values))
    counts = cs_n[idx + 1] - cs_n[start]
    sums = cs_v[idx + 1] - cs_v[start]
    np.divide(sums, counts, out=out, where=counts > 0)
    return out
