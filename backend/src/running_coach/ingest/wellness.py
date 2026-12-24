"""Sincronizzazione del benessere giornaliero (HRV, sonno, FC a riposo, Body Battery, stress, VO2 max).

Formati verificati sull'account reale il 2026-12-23 (solo struttura): vedi docs/research/personal-api-validation.md.
I log contengono solo conteggi e date, mai valori di salute.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from running_coach.db.models import DailyWellness, SyncState
from running_coach.ingest.sync import DEFAULT_START, save_raw
from running_coach.providers.base import DataProvider

log = logging.getLogger(__name__)

CHUNK_DAYS = 28
OVERLAP_DAYS = 3  # Garmin completa sonno e HRV della notte nelle ore successive


def _pos(v: Any) -> float | None:
    """Garmin usa valori negativi (-1, -2) per "dato insufficiente"."""
    if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0:
        return float(v)
    return None


def _day(v: Any) -> date | None:
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


def _items(payload: Any, key: str | None = None) -> list[dict[str, Any]]:
    if payload is None:
        return []
    if isinstance(payload, dict):
        payload = payload.get(key) if key else None
    return [x for x in (payload or []) if isinstance(x, dict)]


def wellness_rows(raw: dict[str, Any]) -> dict[date, dict[str, Any]]:
    """Dai payload grezzi a un dizionario giorno → campi di DailyWellness (solo i campi presenti)."""
    rows: dict[date, dict[str, Any]] = {}

    def put(d: date | None, **values: Any) -> None:
        if d is None:
            return
        target = rows.setdefault(d, {})
        target.update({k: v for k, v in values.items() if v is not None})

    for it in _items(raw.get("daily"), "data"):
        hr, bb, st, resp = (it.get(k) or {} for k in ("heartRate", "bodyBattery", "stress", "respiration"))
        put(_day(it.get("calendarDate")), resting_hr=_pos(hr.get("restingValue")),
            body_battery_max=_pos(bb.get("maxValue")), body_battery_min=_pos(bb.get("minValue")),
            body_battery_charged=_pos(bb.get("chargedValue")), stress_avg=_pos(st.get("avgLevel")),
            respiration_avg=_pos(resp.get("avgValue")))

    for it in _items(raw.get("hrv"), "hrvSummaries"):
        base = it.get("baseline") or {}
        put(_day(it.get("calendarDate")), hrv_night_ms=_pos(it.get("lastNightAvg")),
            hrv_weekly_ms=_pos(it.get("weeklyAvg")),
            hrv_status=it.get("status") if it.get("status") not in (None, "", "NONE") else None,
            hrv_baseline_low_ms=_pos(base.get("balancedLow")), hrv_baseline_high_ms=_pos(base.get("balancedUpper")))

    for it in _items(raw.get("sleep")):
        scores = it.get("sleepScores") or {}
        need = it.get("sleepNeed") or {}
        put(_day(it.get("calendarDate")), sleep_s=_pos(it.get("sleepTimeSeconds")),
            sleep_deep_s=_pos(it.get("deepSleepSeconds")), sleep_rem_s=_pos(it.get("remSleepSeconds")),
            sleep_awake_s=_pos(it.get("awakeSleepSeconds")),
            sleep_score=_pos((scores.get("overall") or {}).get("value")),
            sleep_need_s=_pos(need.get("actual")) * 60 if _pos(need.get("actual")) else None,  # minuti
            sleep_avg_hr=_pos(it.get("avgHeartRate")), sleep_avg_stress=_pos(it.get("avgSleepStress")))

    for it in _items(raw.get("vo2max")):
        g = it.get("generic") or {}
        put(_day(g.get("calendarDate")), vo2max=_pos(g.get("vo2MaxPreciseValue") or g.get("vo2MaxValue")))

    return {d: v for d, v in rows.items() if v}


@dataclass
class WellnessReport:
    days_updated: int = 0
    chunks: int = 0
    errors: list[str] = field(default_factory=list)


def _default_since(session: Session) -> date:
    last = session.scalar(select(func.max(DailyWellness.day)))
    return (last - timedelta(days=OVERLAP_DAYS)) if last else DEFAULT_START


def sync_wellness(sessions: sessionmaker[Session], provider: DataProvider,
                  since: date | None = None, until: date | None = None) -> WellnessReport:
    report = WellnessReport()
    with sessions() as session:
        start = since or _default_since(session)
    end = until or date.today()
    while start <= end:
        chunk_end = min(start + timedelta(days=CHUNK_DAYS - 1), end)
        try:
            raw = provider.get_wellness(start, chunk_end)
            rows = wellness_rows(raw)
            with sessions() as session:
                key = f"{start.isoformat()}_{chunk_end.isoformat()}"
                for kind, payload in raw.items():
                    if payload is not None:
                        save_raw(session, provider.name, f"wellness_{kind}", key, payload)
                now = datetime.now()
                for d, values in rows.items():
                    row = session.get(DailyWellness, d) or DailyWellness(day=d)
                    for k, v in values.items():
                        setattr(row, k, v)
                    row.updated_at = now
                    session.add(row)
                session.commit()
            report.days_updated += len(rows)
            report.chunks += 1
        except Exception as e:  # noqa: BLE001
            report.errors.append(f"{start}..{chunk_end}: {type(e).__name__}")
            log.warning("Benessere %s..%s non sincronizzato: %s", start, chunk_end, type(e).__name__)
        start = chunk_end + timedelta(days=1)

    with sessions() as session:
        state = session.get(SyncState, "wellness") or SyncState(name="wellness")
        if not report.errors:
            state.last_success_at = datetime.now()
        state.last_error = "; ".join(report.errors[:10]) or None
        session.add(state)
        session.commit()
    log.info("Benessere: %d giorni aggiornati in %d blocchi, errori %d",
             report.days_updated, report.chunks, len(report.errors))
    return report
