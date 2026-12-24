"""Tipo comune per i risultati dei calcoli: il valore viaggia sempre con la sua affidabilità."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class Reliability(StrEnum):
    HIGH = "alta"
    MEDIUM = "media"
    LOW = "bassa"
    NOT_ASSESSABLE = "non valutabile"


@dataclass(frozen=True)
class MetricResult:
    """Valore calcolato più il motivo per cui ci si può fidare (o no)."""

    value: float | None
    reliability: Reliability
    notes: list[str] = field(default_factory=list)
    details: dict[str, float] = field(default_factory=dict)

    @classmethod
    def not_assessable(cls, *notes: str) -> MetricResult:
        return cls(value=None, reliability=Reliability.NOT_ASSESSABLE, notes=list(notes))
