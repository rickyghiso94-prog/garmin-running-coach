"""Calcolo dei valori derivati di un'attività a partire dalla serie al secondo."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from running_coach.analytics.aerobic import aerobic_decoupling, efficiency_factor
from running_coach.analytics.streams import RunStream
from running_coach.analytics.zones import time_in_hr_zones

# Aumentare quando cambia una formula: i derivati con versione inferiore vanno ricalcolati.
ALGO_VERSION = 1


def derive_activity(stream: RunStream, zone_floors: list[int] | None) -> dict[str, Any]:
    dec = aerobic_decoupling(stream)
    ef = efficiency_factor(stream)
    return {
        "algo_version": ALGO_VERSION,
        "computed_at": datetime.now(),
        "decoupling_pct": dec.value,
        "decoupling_reliability": dec.reliability.value,
        "efficiency_factor": ef.value,
        "ef_reliability": ef.reliability.value,
        "hr_zone_seconds": time_in_hr_zones(stream.t, stream.heart_rate, zone_floors) if zone_floors else None,
        "notes": {"decoupling": dec.notes, "efficiency_factor": ef.notes},
    }
