"""Generatore di corse SINTETICHE per i test e per le demo.

Le corse generate hanno proprietà note in anticipo (velocità, deriva cardiaca, pendenze), così i test
possono confrontare i calcoli con risultati ricavati a mano. Ogni dato prodotto qui è finto e va etichettato
come tale ovunque venga mostrato.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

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


def encode_run_fit(
    stream: RunStream,
    start: datetime | None = None,
    lap_every_s: int = 1000,
    laps: list[tuple[int, int, str, int | None]] | None = None,
    realistic: bool = False,
) -> bytes:
    """Scrive una corsa sintetica in un file FIT vero (FIT SDK ufficiale).

    `laps`: lista di (indice inizio, indice fine incluso, intensità FIT, indice step del workout).
    Senza `laps` si crea un lap ogni `lap_every_s` campioni. Con `realistic` cadenza, potenza e dinamiche
    variano con la velocità; altrimenti sono costanti (utile nei test).
    """
    from garmin_fit_sdk import Encoder, Profile

    mn = Profile["mesg_num"]
    start = start or datetime(2026, 1, 10, 7, 0, 0, tzinfo=UTC)
    enc = Encoder()
    enc.write_mesg({"mesg_num": mn["FILE_ID"], "type": "activity", "manufacturer": "development",
                    "product": 0, "serial_number": 1, "time_created": start})
    n = len(stream.t)
    if laps is None:
        laps = [(s, min(s + lap_every_s, n) - 1, "active", None) for s in range(0, n, lap_every_s)]
    for i in range(n):
        v = float(stream.speed[i])
        rec = {
            "mesg_num": mn["RECORD"],
            "timestamp": start + timedelta(seconds=float(stream.t[i])),
            "distance": float(stream.distance[i]),
            "enhanced_speed": v,
            "heart_rate": int(round(float(stream.heart_rate[i]))),
            "cadence": int(78 + 2.2 * v) if realistic else 85,
            "fractional_cadence": 0.5,
            "power": int(75 * v + 15) if realistic else 250,
            "vertical_oscillation": (92 - 2.5 * v) if realistic else 85.0,
            "stance_time": (300 - 22 * v) if realistic else 240.0,
            "step_length": (v * 60 / (2 * (78 + 2.2 * v + 0.5)) * 1000) if realistic else 1050.0,
        }
        if stream.altitude is not None:
            rec["enhanced_altitude"] = float(stream.altitude[i])
        enc.write_mesg(rec)
    for k, (s, e, intensity, step) in enumerate(laps):
        lap = {
            "mesg_num": mn["LAP"],
            "message_index": k,
            "timestamp": start + timedelta(seconds=float(stream.t[e])),
            "start_time": start + timedelta(seconds=float(stream.t[s])),
            "total_timer_time": float(stream.t[e] - stream.t[s] + 1),
            "total_elapsed_time": float(stream.t[e] - stream.t[s] + 1),
            "total_distance": float(stream.distance[e] - stream.distance[s]),
            "enhanced_avg_speed": float(np.mean(stream.speed[s:e + 1])),
            "avg_heart_rate": int(round(float(np.mean(stream.heart_rate[s:e + 1])))),
            "max_heart_rate": int(round(float(np.max(stream.heart_rate[s:e + 1])))),
            "intensity": intensity,
        }
        if step is not None:
            lap["wkt_step_index"] = step
        enc.write_mesg(lap)
    end = start + timedelta(seconds=float(stream.t[-1]))
    enc.write_mesg({"mesg_num": mn["SESSION"], "timestamp": end, "start_time": start, "sport": "running",
                    "sub_sport": "generic", "total_timer_time": float(stream.t[-1] + 1),
                    "total_elapsed_time": float(stream.t[-1] + 1), "total_distance": float(stream.distance[-1]),
                    "total_training_effect": 3.0, "num_laps": len(laps), "first_lap_index": 0})
    enc.write_mesg({"mesg_num": mn["ACTIVITY"], "timestamp": end, "num_sessions": 1,
                    "type": "manual", "event": "activity", "event_type": "stop",
                    "total_timer_time": float(stream.t[-1] + 1)})
    return enc.close()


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
