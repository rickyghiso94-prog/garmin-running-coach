"""Indicatori aerobici di una corsa: decoupling (Pa:HR) ed Efficiency Factor.

Decoupling aerobico (Friel): si divide la parte continua della corsa in due metà di pari tempo e si
confronta il rapporto velocità/FC. Se la FC sale a parità di velocità (deriva cardiaca), il rapporto cala.

    EF_metà = velocità media (GAP) / FC media
    decoupling % = (EF_prima − EF_seconda) / EF_prima × 100

Riferimento pratico: sotto il 5% su una corsa lunga e costante indica una buona resistenza aerobica.
L'interpretazione sta in `insights/`; qui si calcola soltanto.

Condizioni di validità (altrimenti il risultato è "non valutabile"):
- esclusi i primi `warmup_s` secondi (default 10 minuti) e le soste;
- dopo il riscaldamento servono almeno `min_duration_s` di corsa (default 40 minuti);
- la corsa deve essere costante: il coefficiente di variazione della velocità (media su 60 s) non oltre il 12%,
  altrimenti sono ripetute o fartlek e il decoupling non ha senso;
- la FC deve essere presente in almeno il 90% del tempo.
"""

from __future__ import annotations

import numpy as np

from running_coach.analytics.gap import grade_adjusted_speed, grade_from_altitude
from running_coach.analytics.result import MetricResult, Reliability
from running_coach.analytics.streams import (
    RunStream,
    moving_mask,
    rolling_mean_time,
    sample_durations,
    weighted_mean,
)

MAX_STEADY_CV = 0.12
MIN_HR_COVERAGE = 0.90


def _gap_speed(stream: RunStream) -> tuple[np.ndarray, bool]:
    """Velocità corretta per la pendenza, se c'è l'altitudine. Il booleano dice se è stata applicata."""
    if stream.altitude is None or np.all(np.isnan(stream.altitude)):
        return np.asarray(stream.speed, dtype=float), False
    grade = grade_from_altitude(stream.distance, stream.altitude)
    return grade_adjusted_speed(stream.speed, grade), True


def aerobic_decoupling(
    stream: RunStream, warmup_s: float = 600.0, min_duration_s: float = 2400.0
) -> MetricResult:
    dt = sample_durations(stream.t)
    speed, gap_applied = _gap_speed(stream)
    hr = np.asarray(stream.heart_rate, dtype=float)

    use = moving_mask(stream.speed) & (stream.t >= stream.t[0] + warmup_s)
    duration = float(dt[use].sum())
    if duration < min_duration_s:
        return MetricResult.not_assessable(
            f"Dopo il riscaldamento restano {duration / 60:.0f} min di corsa: ne servono almeno "
            f"{min_duration_s / 60:.0f}."
        )

    hr_coverage = float(dt[use & ~np.isnan(hr)].sum()) / duration
    if hr_coverage < MIN_HR_COVERAGE:
        return MetricResult.not_assessable(f"Frequenza cardiaca presente solo nel {hr_coverage:.0%} del tempo.")

    smooth = rolling_mean_time(stream.t, np.where(use, speed, np.nan), 60.0)
    s_use = smooth[use & ~np.isnan(smooth)]
    cv = float(np.std(s_use) / np.mean(s_use)) if len(s_use) else float("inf")
    if cv > MAX_STEADY_CV:
        return MetricResult.not_assessable(
            f"Corsa non costante (variazione della velocità {cv:.0%}): il decoupling vale solo per corse continue."
        )

    # Divisione in due metà di pari tempo di corsa.
    cum = np.cumsum(np.where(use, dt, 0.0))
    first = use & (cum <= duration / 2)
    second = use & (cum > duration / 2)

    v1, h1 = weighted_mean(speed[first], dt[first]), weighted_mean(hr[first], dt[first])
    v2, h2 = weighted_mean(speed[second], dt[second]), weighted_mean(hr[second], dt[second])
    ef1, ef2 = v1 / h1, v2 / h2
    decoupling = (ef1 - ef2) / ef1 * 100.0

    notes = []
    reliability = Reliability.HIGH
    if not gap_applied:
        notes.append("Altitudine assente: usata la velocità reale, non corretta per la pendenza.")
        reliability = Reliability.MEDIUM
    if cv > 0.08:
        notes.append(f"Velocità abbastanza variabile ({cv:.0%}): il valore è indicativo.")
        reliability = Reliability.MEDIUM
    return MetricResult(
        value=round(decoupling, 2),
        reliability=reliability,
        notes=notes,
        details={
            "first_half_speed_ms": v1,
            "second_half_speed_ms": v2,
            "first_half_hr": h1,
            "second_half_hr": h2,
            "analysed_minutes": duration / 60,
            "speed_cv": cv,
        },
    )


def efficiency_factor(stream: RunStream) -> MetricResult:
    """Efficiency Factor = velocità GAP media (m/min) / FC media, sulle parti in movimento.

    Ha senso confrontarlo tra corse simili (per esempio le corse facili) per vedere il trend:
    se sale, corri più veloce a parità di battiti.
    """
    dt = sample_durations(stream.t)
    speed, gap_applied = _gap_speed(stream)
    hr = np.asarray(stream.heart_rate, dtype=float)
    use = moving_mask(stream.speed) & ~np.isnan(hr)
    if dt[use].sum() < 600:
        return MetricResult.not_assessable("Meno di 10 minuti di corsa con frequenza cardiaca.")
    v = weighted_mean(speed[use], dt[use]) * 60.0
    h = weighted_mean(hr[use], dt[use])
    notes = [] if gap_applied else ["Altitudine assente: velocità non corretta per la pendenza."]
    return MetricResult(
        value=round(v / h, 3),
        reliability=Reliability.HIGH if gap_applied else Reliability.MEDIUM,
        notes=notes,
        details={"speed_m_per_min": v, "avg_hr": h},
    )
