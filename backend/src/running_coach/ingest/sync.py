"""Sincronizzazione incrementale delle attività.

Per ogni attività nell'intervallo:
1. salva il JSON grezzo e aggiorna i campi di riepilogo (sempre: Garmin può correggere i dati);
2. solo per le corse non ancora complete: scarica il FIT, salva serie e lap, legge feedback e workout
   pianificato, calcola i derivati.

Ogni attività è una transazione a sé: se una fallisce, le altre proseguono e la sync si può rilanciare.
I log contengono solo ID e conteggi, mai valori di salute.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from running_coach import settings_store
from running_coach.db.models import (
    Activity,
    ActivityFeedback,
    ActivityLap,
    ActivityStream,
    DerivedActivity,
    PlannedWorkout,
    RawPayload,
    SyncState,
)
from running_coach.ingest import mapping
from running_coach.ingest.derive import derive_activity
from running_coach.ingest.fit_parser import parse_fit
from running_coach.ingest.streams_store import FORMAT_VERSION, dump_stream
from running_coach.providers.base import DataProvider

log = logging.getLogger(__name__)

DEFAULT_START = date(2026, 3, 1)  # inizio dell'uso di Garmin
OVERLAP_DAYS = 3  # si riguardano gli ultimi giorni: Garmin può aggiornare le attività recenti


@dataclass
class SyncReport:
    activities_seen: int = 0
    activities_new: int = 0
    fit_processed: int = 0
    errors: list[str] = field(default_factory=list)


def _raw_row(session: Session, provider: str, endpoint: str, key: str) -> RawPayload | None:
    return session.scalar(
        select(RawPayload).where(
            RawPayload.provider == provider, RawPayload.endpoint == endpoint, RawPayload.key == key
        )
    )


def save_raw(session: Session, provider: str, endpoint: str, key: str, payload: Any) -> None:
    row = _raw_row(session, provider, endpoint, key)
    text = json.dumps(payload, default=str, ensure_ascii=False)
    if row is None:
        session.add(RawPayload(provider=provider, endpoint=endpoint, key=key, fetched_at=datetime.now(), payload=text))
    else:
        row.payload, row.fetched_at = text, datetime.now()


def latest_raw(session: Session, provider: str, endpoint: str, key: str) -> Any:
    row = _raw_row(session, provider, endpoint, key)
    return json.loads(row.payload) if row else None


def default_since(session: Session) -> date:
    last = session.scalar(select(func.max(Activity.start_time_local)))
    return (last.date() - timedelta(days=OVERLAP_DAYS)) if last else DEFAULT_START


def _process_running_details(
    session: Session, provider: DataProvider, act: Activity, fit_dir: Path, zone_floors: list[int] | None
) -> None:
    pid = act.provider_activity_id
    fit_bytes = provider.download_fit(pid)
    fit_path = fit_dir / f"{provider.name}_{pid}.fit"
    fit_path.write_bytes(fit_bytes)
    act.fit_path = str(fit_path)

    parsed = parse_fit(fit_bytes)
    if parsed.stream is not None:
        act.stream = ActivityStream(format_version=FORMAT_VERSION, samples=len(parsed.stream.t),
                                    data=dump_stream(parsed.stream))
        act.derived = DerivedActivity(**derive_activity(parsed.stream, zone_floors))
    act.laps = [ActivityLap(**lap) for lap in parsed.laps]

    detail = provider.get_activity_detail(pid)
    save_raw(session, provider.name, "activity_detail", pid, detail)
    fb = mapping.feedback_fields(detail or {})
    act.feedback = ActivityFeedback(source=provider.name, **fb) if fb else None

    workouts = provider.get_planned_workout(pid)
    save_raw(session, provider.name, "activity_workouts", pid, workouts)
    planned = mapping.planned_workout_fields(workouts)
    act.planned_workout = PlannedWorkout(**planned) if planned else None


def sync_activities(
    sessions: sessionmaker[Session],
    provider: DataProvider,
    data_dir: Path,
    since: date | None = None,
    until: date | None = None,
) -> SyncReport:
    report = SyncReport()
    fit_dir = data_dir / "fit"
    fit_dir.mkdir(parents=True, exist_ok=True)

    with sessions() as session:
        since = since or default_since(session)
        until = until or date.today()
        zones_raw = provider.get_hr_zones()
        save_raw(session, provider.name, "hr_zones", "latest", zones_raw)
        session.commit()
        custom = settings_store.get(session, "custom_hr_zones")
    # Le zone scelte dall'atleta (Impostazioni) hanno la precedenza su quelle di Garmin.
    zone_floors = list(custom["floors"]) if custom and custom.get("floors") else mapping.running_zone_floors(zones_raw)

    summaries = provider.list_activities(since, until)
    report.activities_seen = len(summaries)
    log.info("Sync %s → %s: %d attività", since, until, len(summaries))

    for summary in sorted(summaries, key=lambda s: str(s.get("startTimeLocal", ""))):
        pid = str(summary.get("activityId"))
        with sessions() as session:
            try:
                save_raw(session, provider.name, "activity_summary", pid, summary)
                fields = mapping.activity_fields(summary)
                act = session.scalar(
                    select(Activity).where(Activity.provider == provider.name, Activity.provider_activity_id == pid)
                )
                if act is None:
                    act = Activity(provider=provider.name, synced_at=datetime.now(), **fields)
                    session.add(act)
                    report.activities_new += 1
                else:
                    for k, v in fields.items():
                        setattr(act, k, v)
                    act.synced_at = datetime.now()
                if act.sport_group == "running" and act.stream is None:
                    _process_running_details(session, provider, act, fit_dir, zone_floors)
                    report.fit_processed += 1
                session.commit()
            except Exception as e:  # noqa: BLE001
                session.rollback()
                msg = f"attività {pid}: {type(e).__name__}"
                log.warning("Sync fallita per %s", msg)
                report.errors.append(msg)

    with sessions() as session:
        state = session.get(SyncState, "activities") or SyncState(name="activities")
        state.last_success_at = datetime.now() if not report.errors else state.last_success_at
        state.last_error = "; ".join(report.errors[:20]) or None
        session.merge(state)
        session.commit()
    return report
