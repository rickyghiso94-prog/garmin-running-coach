"""Serializzazione compatta delle serie al secondo (npz compresso) per la tabella activity_stream."""

from __future__ import annotations

import io

import numpy as np

from running_coach.analytics.streams import RunStream

FORMAT_VERSION = 1


def dump_stream(stream: RunStream) -> bytes:
    arrays = {"t": stream.t, "distance": stream.distance, "speed": stream.speed, "heart_rate": stream.heart_rate}
    if stream.altitude is not None:
        arrays["altitude"] = stream.altitude
    for k, v in stream.extra.items():
        arrays[f"x_{k}"] = v
    buf = io.BytesIO()
    # float32 basta per i valori; il tempo resta float64 per non perdere precisione sulle corse lunghe.
    typed = {k: np.asarray(v, dtype=np.float64 if k == "t" else np.float32) for k, v in arrays.items()}
    np.savez_compressed(buf, **typed)
    return buf.getvalue()


def load_stream(data: bytes) -> RunStream:
    with np.load(io.BytesIO(data)) as z:
        arrays = {k: z[k].astype(np.float64) for k in z.files}
    return RunStream(
        t=arrays.pop("t"),
        distance=arrays.pop("distance"),
        speed=arrays.pop("speed"),
        heart_rate=arrays.pop("heart_rate"),
        altitude=arrays.pop("altitude", None),
        extra={k.removeprefix("x_"): v for k, v in arrays.items()},
    )
