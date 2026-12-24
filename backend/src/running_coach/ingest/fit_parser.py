"""Lettura dei file FIT delle corse con il FIT SDK ufficiale di Garmin.

Unità (FIT SDK con scala e offset applicati):
- distanza m, velocità m/s, altitudine m, FC bpm, potenza W
- cadenza: "cycles" (passi per gamba al minuto) + fractional_cadence → si moltiplica ×2 per i passi/min
- oscillazione verticale mm, lunghezza del passo mm, tempo di contatto (stance_time) ms, rapporto verticale %
"""

from __future__ import annotations

import io
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import numpy as np
from garmin_fit_sdk import Decoder, Stream

from running_coach.analytics.streams import RunStream

# Campo FIT → nome in RunStream.extra
EXTRA_RECORD_FIELDS = {
    "power": "power_w",
    "vertical_oscillation": "vertical_oscillation_mm",
    "stance_time": "gct_ms",
    "step_length": "step_length_mm",
    "vertical_ratio": "vertical_ratio_pct",
    "stance_time_balance": "gct_balance_pct",
    "temperature": "temperature_c",
}


@dataclass
class ParsedFit:
    stream: RunStream | None
    laps: list[dict[str, Any]] = field(default_factory=list)
    session: dict[str, Any] = field(default_factory=dict)
    start_time: datetime | None = None
    decode_errors: int = 0


def extract_fit_bytes(blob: bytes) -> bytes:
    """Il download di Garmin è uno ZIP con un FIT dentro. Se è già un FIT lo restituisce così com'è."""
    if blob[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            name = next((n for n in z.namelist() if n.lower().endswith(".fit")), None)
            if name is None:
                raise ValueError("lo ZIP non contiene file FIT")
            return z.read(name)
    return blob


def decode(fit_bytes: bytes) -> tuple[dict[str, list[dict[str, Any]]], int]:
    messages, errors = Decoder(Stream.from_byte_array(bytearray(fit_bytes))).read()
    return messages, len(errors)


def _num(value: Any) -> float:
    return float(value) if isinstance(value, (int, float)) else float("nan")


def stream_from_records(records: list[dict[str, Any]]) -> tuple[RunStream | None, datetime | None]:
    """Converte i record FIT in RunStream. Scarta i record senza timestamp o con timestamp non crescente."""
    rows = []
    last_ts = None
    for r in records:
        ts = r.get("timestamp")
        if not isinstance(ts, datetime) or (last_ts is not None and ts <= last_ts):
            continue
        rows.append(r)
        last_ts = ts
    if len(rows) < 2:
        return None, None

    start = rows[0]["timestamp"]
    t = np.array([(r["timestamp"] - start).total_seconds() for r in rows])
    distance = np.array([_num(r.get("distance")) for r in rows])
    speed = np.array([_num(r.get("enhanced_speed", r.get("speed"))) for r in rows])
    hr = np.array([_num(r.get("heart_rate")) for r in rows])
    altitude = np.array([_num(r.get("enhanced_altitude", r.get("altitude"))) for r in rows])

    extra: dict[str, np.ndarray] = {}
    cadence = np.array([_num(r.get("cadence")) for r in rows])
    if not np.all(np.isnan(cadence)):
        fractional = np.nan_to_num(np.array([_num(r.get("fractional_cadence")) for r in rows]), nan=0.0)
        extra["cadence_spm"] = (cadence + fractional) * 2
    for fit_name, name in EXTRA_RECORD_FIELDS.items():
        values = np.array([_num(r.get(fit_name)) for r in rows])
        if not np.all(np.isnan(values)):
            extra[name] = values

    # Distanza mancante in qualche campione: si interpola dove possibile.
    if np.any(np.isnan(distance)) and not np.all(np.isnan(distance)):
        ok = ~np.isnan(distance)
        distance = np.interp(t, t[ok], distance[ok])
    if np.all(np.isnan(speed)) and not np.any(np.isnan(distance)):
        speed = np.gradient(distance, t)

    stream = RunStream(
        t=t,
        distance=distance,
        speed=speed,
        heart_rate=hr,
        altitude=None if np.all(np.isnan(altitude)) else altitude,
        extra=extra,
    )
    return stream, start


def laps_from_messages(laps: list[dict[str, Any]], start: datetime | None) -> list[dict[str, Any]]:
    out = []
    for i, lap in enumerate(laps):
        cad = lap.get("avg_running_cadence", lap.get("avg_cadence"))
        frac = lap.get("avg_fractional_cadence") or 0
        lap_start = lap.get("start_time")
        out.append(
            {
                "lap_index": i,
                "start_offset_s": (lap_start - start).total_seconds()
                if isinstance(lap_start, datetime) and start
                else None,
                "duration_s": lap.get("total_timer_time"),
                "distance_m": lap.get("total_distance"),
                "avg_speed_ms": lap.get("enhanced_avg_speed", lap.get("avg_speed")),
                "avg_hr": lap.get("avg_heart_rate"),
                "max_hr": lap.get("max_heart_rate"),
                "avg_power_w": lap.get("avg_power"),
                "avg_cadence_spm": (cad + frac) * 2 if isinstance(cad, (int, float)) else None,
                "intensity": str(lap["intensity"]) if lap.get("intensity") is not None else None,
                "workout_step_index": lap.get("wkt_step_index"),
            }
        )
    return out


SESSION_FIELDS = (
    "sport", "sub_sport", "total_timer_time", "total_distance", "avg_temperature", "max_temperature",
    "total_training_effect", "total_anaerobic_training_effect", "training_load_peak",
    "workout_rpe", "workout_feel", "avg_grade_adjusted_speed",
)


def parse_fit(blob: bytes) -> ParsedFit:
    fit_bytes = extract_fit_bytes(blob)
    messages, n_errors = decode(fit_bytes)
    stream, start = stream_from_records(messages.get("record_mesgs", []))
    sessions = messages.get("session_mesgs", [])
    session = {k: sessions[0].get(k) for k in SESSION_FIELDS if k in sessions[0]} if sessions else {}
    return ParsedFit(
        stream=stream,
        laps=laps_from_messages(messages.get("lap_mesgs", []), start),
        session={k: (str(v) if not isinstance(v, (int, float)) else v) for k, v in session.items()},
        start_time=start,
        decode_errors=n_errors,
    )
