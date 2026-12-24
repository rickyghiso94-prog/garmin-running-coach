"""Modello dati (SQLAlchemy 2). Vedi docs/ARCHITETTURA_E_MVP.md §4.

Principi:
- il dato grezzo del provider resta sempre in `raw_payload`: tutto il resto si può ricalcolare;
- i valori derivati portano `algo_version`;
- unità nei nomi dei campi (`_s`, `_m`, `_ms`, `_cm`…) per evitare ambiguità.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Setting(Base):
    """Impostazioni dell'atleta (obiettivo gara, zone personalizzate…), valore JSON per chiave."""

    __tablename__ = "setting"

    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    value: Mapped[Any] = mapped_column(JSON)
    updated_at: Mapped[datetime] = mapped_column(DateTime)


class RawPayload(Base):
    """Ultima risposta grezza di un provider per (endpoint, chiave). Permette di riprocessare tutto."""

    __tablename__ = "raw_payload"
    __table_args__ = (UniqueConstraint("provider", "endpoint", "key"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    provider: Mapped[str] = mapped_column(String(40))
    endpoint: Mapped[str] = mapped_column(String(80))
    key: Mapped[str] = mapped_column(String(80))
    fetched_at: Mapped[datetime] = mapped_column(DateTime)
    payload: Mapped[str] = mapped_column(Text)  # JSON serializzato


class SyncState(Base):
    __tablename__ = "sync_state"

    name: Mapped[str] = mapped_column(String(80), primary_key=True)
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_error: Mapped[str | None] = mapped_column(Text)


class Activity(Base):
    __tablename__ = "activity"
    __table_args__ = (UniqueConstraint("provider", "provider_activity_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    provider: Mapped[str] = mapped_column(String(40))
    provider_activity_id: Mapped[str] = mapped_column(String(40))
    start_time_local: Mapped[datetime] = mapped_column(DateTime, index=True)
    start_time_utc: Mapped[datetime | None] = mapped_column(DateTime)
    sport: Mapped[str] = mapped_column(String(60))  # typeKey del provider, per esempio "running"
    sport_group: Mapped[str] = mapped_column(String(20), index=True)  # running, tennis, strength, other
    name: Mapped[str | None] = mapped_column(String(200))

    duration_s: Mapped[float | None] = mapped_column(Float)
    moving_duration_s: Mapped[float | None] = mapped_column(Float)
    elapsed_s: Mapped[float | None] = mapped_column(Float)
    distance_m: Mapped[float | None] = mapped_column(Float)
    avg_speed_ms: Mapped[float | None] = mapped_column(Float)
    avg_gap_speed_ms: Mapped[float | None] = mapped_column(Float)
    avg_hr: Mapped[float | None] = mapped_column(Float)
    max_hr: Mapped[float | None] = mapped_column(Float)
    avg_power_w: Mapped[float | None] = mapped_column(Float)
    norm_power_w: Mapped[float | None] = mapped_column(Float)
    avg_cadence_spm: Mapped[float | None] = mapped_column(Float)
    avg_gct_ms: Mapped[float | None] = mapped_column(Float)
    avg_gct_balance_pct: Mapped[float | None] = mapped_column(Float)
    avg_vertical_oscillation_cm: Mapped[float | None] = mapped_column(Float)
    avg_vertical_ratio_pct: Mapped[float | None] = mapped_column(Float)
    avg_stride_cm: Mapped[float | None] = mapped_column(Float)
    elevation_gain_m: Mapped[float | None] = mapped_column(Float)
    elevation_loss_m: Mapped[float | None] = mapped_column(Float)
    training_load: Mapped[float | None] = mapped_column(Float)  # Garmin, proprietario (EPOC)
    aerobic_te: Mapped[float | None] = mapped_column(Float)
    anaerobic_te: Mapped[float | None] = mapped_column(Float)
    te_label: Mapped[str | None] = mapped_column(String(40))
    vo2max: Mapped[float | None] = mapped_column(Float)
    hr_zone_seconds_provider: Mapped[list[float] | None] = mapped_column(JSON)  # Z1…Z5 secondo Garmin

    fit_path: Mapped[str | None] = mapped_column(String(300))
    synced_at: Mapped[datetime] = mapped_column(DateTime)

    stream: Mapped[ActivityStream | None] = relationship(back_populates="activity", cascade="all, delete-orphan")
    laps: Mapped[list[ActivityLap]] = relationship(
        back_populates="activity", cascade="all, delete-orphan", order_by="ActivityLap.lap_index"
    )
    feedback: Mapped[ActivityFeedback | None] = relationship(back_populates="activity", cascade="all, delete-orphan")
    planned_workout: Mapped[PlannedWorkout | None] = relationship(
        back_populates="activity", cascade="all, delete-orphan"
    )
    derived: Mapped[DerivedActivity | None] = relationship(back_populates="activity", cascade="all, delete-orphan")


class ActivityStream(Base):
    """Serie al secondo, compresse (npz). Ricostruibili in ogni momento dal FIT originale."""

    __tablename__ = "activity_stream"

    activity_id: Mapped[int] = mapped_column(ForeignKey("activity.id", ondelete="CASCADE"), primary_key=True)
    format_version: Mapped[int] = mapped_column(Integer, default=1)
    samples: Mapped[int] = mapped_column(Integer)
    data: Mapped[bytes] = mapped_column(LargeBinary)

    activity: Mapped[Activity] = relationship(back_populates="stream")


class ActivityLap(Base):
    __tablename__ = "activity_lap"

    id: Mapped[int] = mapped_column(primary_key=True)
    activity_id: Mapped[int] = mapped_column(ForeignKey("activity.id", ondelete="CASCADE"), index=True)
    lap_index: Mapped[int] = mapped_column(Integer)
    start_offset_s: Mapped[float | None] = mapped_column(Float)
    duration_s: Mapped[float | None] = mapped_column(Float)
    distance_m: Mapped[float | None] = mapped_column(Float)
    avg_speed_ms: Mapped[float | None] = mapped_column(Float)
    avg_hr: Mapped[float | None] = mapped_column(Float)
    max_hr: Mapped[float | None] = mapped_column(Float)
    avg_power_w: Mapped[float | None] = mapped_column(Float)
    avg_cadence_spm: Mapped[float | None] = mapped_column(Float)
    intensity: Mapped[str | None] = mapped_column(String(20))  # active, rest, warmup, cooldown…
    workout_step_index: Mapped[int | None] = mapped_column(Integer)

    activity: Mapped[Activity] = relationship(back_populates="laps")


class ActivityFeedback(Base):
    """Feedback soggettivo. `rpe_raw` e `feel_raw` sono nella scala Garmin (da normalizzare negli insight)."""

    __tablename__ = "activity_feedback"

    activity_id: Mapped[int] = mapped_column(ForeignKey("activity.id", ondelete="CASCADE"), primary_key=True)
    source: Mapped[str] = mapped_column(String(20))  # garmin, manual
    rpe_raw: Mapped[float | None] = mapped_column(Float)
    feel_raw: Mapped[float | None] = mapped_column(Float)
    compliance_score: Mapped[float | None] = mapped_column(Float)
    notes: Mapped[str | None] = mapped_column(Text)

    activity: Mapped[Activity] = relationship(back_populates="feedback")


class PlannedWorkout(Base):
    """Workout pianificato associato alla corsa (per esempio Garmin Coach), con gli step così come arrivano."""

    __tablename__ = "planned_workout"

    activity_id: Mapped[int] = mapped_column(ForeignKey("activity.id", ondelete="CASCADE"), primary_key=True)
    name: Mapped[str | None] = mapped_column(String(200))
    sport: Mapped[str | None] = mapped_column(String(40))
    phrase: Mapped[str | None] = mapped_column(String(200))
    steps: Mapped[list[dict[str, Any]]] = mapped_column(JSON)

    activity: Mapped[Activity] = relationship(back_populates="planned_workout")


class DerivedActivity(Base):
    __tablename__ = "derived_activity"

    activity_id: Mapped[int] = mapped_column(ForeignKey("activity.id", ondelete="CASCADE"), primary_key=True)
    algo_version: Mapped[int] = mapped_column(Integer)
    computed_at: Mapped[datetime] = mapped_column(DateTime)
    decoupling_pct: Mapped[float | None] = mapped_column(Float)
    decoupling_reliability: Mapped[str | None] = mapped_column(String(20))
    efficiency_factor: Mapped[float | None] = mapped_column(Float)
    ef_reliability: Mapped[str | None] = mapped_column(String(20))
    hr_zone_seconds: Mapped[dict[str, float] | None] = mapped_column(JSON)
    notes: Mapped[dict[str, list[str]] | None] = mapped_column(JSON)

    activity: Mapped[Activity] = relationship(back_populates="derived")


class DailyWellness(Base):
    """Benessere di un giorno (calendario locale). I valori grezzi restano in raw_payload."""

    __tablename__ = "daily_wellness"

    day: Mapped[date] = mapped_column(Date, primary_key=True)
    resting_hr: Mapped[float | None] = mapped_column(Float)
    hrv_night_ms: Mapped[float | None] = mapped_column(Float)  # media notturna
    hrv_weekly_ms: Mapped[float | None] = mapped_column(Float)
    hrv_status: Mapped[str | None] = mapped_column(String(30))  # BALANCED, UNBALANCED, LOW, POOR…
    hrv_baseline_low_ms: Mapped[float | None] = mapped_column(Float)
    hrv_baseline_high_ms: Mapped[float | None] = mapped_column(Float)
    sleep_s: Mapped[float | None] = mapped_column(Float)
    sleep_deep_s: Mapped[float | None] = mapped_column(Float)
    sleep_rem_s: Mapped[float | None] = mapped_column(Float)
    sleep_awake_s: Mapped[float | None] = mapped_column(Float)
    sleep_score: Mapped[float | None] = mapped_column(Float)
    sleep_need_s: Mapped[float | None] = mapped_column(Float)
    sleep_avg_hr: Mapped[float | None] = mapped_column(Float)
    sleep_avg_stress: Mapped[float | None] = mapped_column(Float)
    body_battery_max: Mapped[float | None] = mapped_column(Float)
    body_battery_min: Mapped[float | None] = mapped_column(Float)
    body_battery_charged: Mapped[float | None] = mapped_column(Float)
    stress_avg: Mapped[float | None] = mapped_column(Float)
    respiration_avg: Mapped[float | None] = mapped_column(Float)
    vo2max: Mapped[float | None] = mapped_column(Float)
    updated_at: Mapped[datetime] = mapped_column(DateTime)


class DiaryEntry(Base):
    """Diario soggettivo di un giorno: lo compila l'atleta (fase 3)."""

    __tablename__ = "diary_entry"

    day: Mapped[date] = mapped_column(Date, primary_key=True)
    energy: Mapped[int | None] = mapped_column(Integer)  # 1 (a terra) … 5 (ottima)
    soreness: Mapped[int | None] = mapped_column(Integer)  # indolenzimento muscolare 0…10
    pain_level: Mapped[int | None] = mapped_column(Integer)  # dolore localizzato 0…10
    pain_area: Mapped[str | None] = mapped_column(String(80))
    illness: Mapped[bool | None] = mapped_column(Boolean)  # sintomi di malattia (febbre, raffreddore…)
    motivation: Mapped[int | None] = mapped_column(Integer)  # 1…5
    sleep_quality: Mapped[int | None] = mapped_column(Integer)  # percepita, 1…5
    notes: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime)


class OverrideDecision(Base):
    """Valutazione di una seduta pianificata (Training Override) e scelta finale dell'atleta."""

    __tablename__ = "override_decision"

    id: Mapped[int] = mapped_column(primary_key=True)
    day: Mapped[date] = mapped_column(Date, index=True)
    planned: Mapped[dict[str, Any]] = mapped_column(JSON)  # tipo, durata, ripetute… come inseriti
    garmin: Mapped[dict[str, Any] | None] = mapped_column(JSON)  # raccomandazione Garmin inserita a mano
    evaluation: Mapped[dict[str, Any]] = mapped_column(JSON)  # decisione, motivi, alternativa, algo_version
    choice: Mapped[str | None] = mapped_column(String(20))  # planned, alternative, rest
    outcome_notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime)
