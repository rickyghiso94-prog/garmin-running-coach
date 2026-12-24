"""Pendenza e velocità corretta per la pendenza (GAP, Grade Adjusted Pace).

Modello: costo energetico della corsa in funzione della pendenza, da Minetti et al. (2002),
J Appl Physiol 93:1039-1046:

    C(i) = 155.4·i⁵ − 30.4·i⁴ − 43.3·i³ + 46.3·i² + 19.5·i + 3.6   [J/kg/m]

con i = pendenza (frazione, 0.05 = 5%). In piano C(0) = 3.6.
La velocità equivalente in piano è v · C(i) / C(0).

Limiti noti (da tenere presenti nelle spiegazioni):
- il modello è valido tra −45% e +45%; fuori si limita la pendenza;
- in discesa ripida Minetti assegna un "vantaggio" che i runner reali non sfruttano del tutto,
  quindi la GAP in discesa tende a essere ottimistica;
- l'altitudine del GPS è rumorosa: la pendenza si calcola su una finestra di distanza, non punto per punto.
"""

from __future__ import annotations

import numpy as np

GRADE_LIMIT = 0.45
FLAT_COST = 3.6  # J/kg/m


def minetti_cost(grade: np.ndarray | float) -> np.ndarray | float:
    """Costo energetico (J/kg/m) per una pendenza data, limitata a ±45%."""
    i = np.clip(grade, -GRADE_LIMIT, GRADE_LIMIT)
    return 155.4 * i**5 - 30.4 * i**4 - 43.3 * i**3 + 46.3 * i**2 + 19.5 * i + 3.6


def grade_from_altitude(distance: np.ndarray, altitude: np.ndarray, window_m: float = 30.0) -> np.ndarray:
    """Pendenza per campione, calcolata su una finestra di distanza centrata (default 30 m).

    Restituisce 0 dove la distanza non avanza (soste, tapis roulant senza altitudine) o i dati mancano.
    """
    n = len(distance)
    grade = np.zeros(n)
    if n < 2 or altitude is None:
        return grade
    d = np.asarray(distance, dtype=float)
    a = np.asarray(altitude, dtype=float)
    ok = ~np.isnan(d) & ~np.isnan(a)
    if ok.sum() < 2:
        return grade
    d_ok, a_ok = d[ok], a[ok]
    # Per l'interpolazione la distanza deve essere crescente: si tengono i punti in cui avanza.
    keep = np.concatenate(([True], np.diff(d_ok) > 0))
    d_ok, a_ok = d_ok[keep], a_ok[keep]
    if len(d_ok) < 2 or d_ok[-1] - d_ok[0] < window_m:
        return grade
    half = window_m / 2.0
    lo = np.clip(d - half, d_ok[0], d_ok[-1])
    hi = np.clip(d + half, d_ok[0], d_ok[-1])
    span = hi - lo
    rise = np.interp(hi, d_ok, a_ok) - np.interp(lo, d_ok, a_ok)
    np.divide(rise, span, out=grade, where=(span > 1.0) & ~np.isnan(d))
    return np.clip(grade, -GRADE_LIMIT, GRADE_LIMIT)


def grade_adjusted_speed(speed: np.ndarray, grade: np.ndarray) -> np.ndarray:
    """Velocità equivalente in piano (m/s)."""
    return np.asarray(speed, dtype=float) * minetti_cost(grade) / FLAT_COST
