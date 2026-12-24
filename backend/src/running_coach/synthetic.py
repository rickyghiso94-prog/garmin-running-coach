"""Generatore di corse SINTETICHE per i test e per le demo.

Le corse generate hanno proprietà note in anticipo (velocità, deriva cardiaca, pendenze), così i test
possono confrontare i calcoli con risultati ricavati a mano. Ogni dato prodotto qui è finto e va etichettato
come tale ovunque venga mostrato.
"""

from __future__ import annotations

import numpy as np

from running_coach.analytics.streams import RunStream


def steady_run(
    duration_s: int = 3600,
    speed_ms: float = 3.0,
    hr_start: float = 140.0,
    hr_end: float = 140.0,
    hr_ramp_start_s: float = 0.0,
    altitude: np.ndarray | None = None,
    noise: float = 0.0,
    seed: int = 1,
) -> RunStream:
    """Corsa a velocità costante con un campione al secondo.

    La FC resta a `hr_start` fino a `hr_ramp_start_s`, poi sale linearmente fino a `hr_end` alla fine.
    `noise` aggiunge rumore gaussiano (deviazione standard in m/s alla velocità e ×10 in bpm alla FC).
    """
    rng = np.random.default_rng(seed)
    t = np.arange(duration_s, dtype=float)
    speed = np.full(duration_s, speed_ms)
    ramp = np.clip((t - hr_ramp_start_s) / max(duration_s - 1 - hr_ramp_start_s, 1), 0, 1)
    hr = hr_start + (hr_end - hr_start) * ramp
    if noise:
        speed = speed + rng.normal(0, noise, duration_s)
        hr = hr + rng.normal(0, noise * 10, duration_s)
    distance = np.concatenate(([0.0], np.cumsum(speed[:-1])))
    return RunStream(t=t, distance=distance, speed=speed, heart_rate=hr, altitude=altitude)


def interval_run(reps: int = 6, work_s: int = 180, rest_s: int = 120, warmup_s: int = 900) -> RunStream:
    """Ripetute: riscaldamento lento, poi blocchi veloci e recuperi. Serve a verificare l'esclusione dal decoupling."""
    segments = [(warmup_s, 2.8, 135.0)]
    for _ in range(reps):
        segments += [(work_s, 4.4, 170.0), (rest_s, 2.2, 145.0)]
    segments.append((900, 2.8, 140.0))
    speed = np.concatenate([np.full(d, v) for d, v, _ in segments])
    hr = np.concatenate([np.full(d, h) for d, _, h in segments])
    t = np.arange(len(speed), dtype=float)
    distance = np.concatenate(([0.0], np.cumsum(speed[:-1])))
    return RunStream(t=t, distance=distance, speed=speed, heart_rate=hr)
