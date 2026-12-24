"""Contratto dei fornitori di dati.

Il resto dell'app dipende solo da questa interfaccia, non da Garmin. Se Garmin cambia policy
(nel 2026 è successo tre volte) si sostituisce o si aggiunge un provider, senza riscrivere l'app.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Protocol

JsonValue = Any


class DataProvider(Protocol):
    """Fonte di attività e dati di benessere. Implementazioni: Garmin Personal API, import di FIT."""

    name: str

    def list_activities(self, start: date, end: date) -> list[JsonValue]:
        """Riepiloghi delle attività nell'intervallo, nel formato grezzo della fonte."""
        ...

    def get_activity_detail(self, activity_id: str) -> JsonValue:
        """Dettaglio di un'attività (split, metadati, feedback)."""
        ...

    def get_planned_workout(self, activity_id: str) -> JsonValue | None:
        """Workout pianificato associato all'attività (per esempio Garmin Coach), se esiste."""
        ...

    def download_fit(self, activity_id: str) -> bytes:
        """File FIT originale dell'attività."""
        ...

    def get_hr_zones(self) -> JsonValue:
        """Zone di frequenza cardiaca configurate dall'atleta."""
        ...

    def close(self) -> None:
        """Libera le connessioni."""
        ...

    def get_wellness(self, start: date, end: date) -> dict[str, JsonValue]:
        """Dati giornalieri di benessere (HRV, sonno, FC a riposo, Body Battery…) per tipo."""
        ...
