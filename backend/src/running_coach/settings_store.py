"""Impostazioni dell'atleta salvate nel database (tabella `setting`)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from running_coach.db.models import Setting

DEFAULTS: dict[str, Any] = {
    "goal_race": {"name": "Maratona di Milano", "date": "2027-04-04", "distance_km": 42.195, "target_time_s": 12600},
    "custom_hr_zones": None,  # soglie Z1…Z5 scelte dall'atleta; se None si usano quelle di Garmin
    "demo": False,
}


def get(session: Session, key: str) -> Any:
    row = session.get(Setting, key)
    return row.value if row is not None else DEFAULTS.get(key)


def put(session: Session, key: str, value: Any) -> None:
    row = session.get(Setting, key)
    if row is None:
        session.add(Setting(key=key, value=value, updated_at=datetime.now()))
    else:
        row.value, row.updated_at = value, datetime.now()
