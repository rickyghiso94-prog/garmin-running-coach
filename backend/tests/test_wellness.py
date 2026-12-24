"""Sync del benessere su dati SINTETICI nel formato Garmin."""

from datetime import date

from sqlalchemy import func, select

from running_coach.db.models import DailyWellness, RawPayload
from running_coach.ingest.wellness import sync_wellness, wellness_rows
from running_coach.synthetic import synthetic_wellness


def test_wellness_rows_maps_all_sources() -> None:
    raw = synthetic_wellness(date(2026, 3, 1), date(2026, 3, 8), strained_days=frozenset({date(2026, 3, 3)}))
    rows = wellness_rows(raw)
    assert len(rows) == 8
    normal, strained = rows[date(2026, 3, 2)], rows[date(2026, 3, 3)]
    for key in ("resting_hr", "hrv_night_ms", "hrv_status", "sleep_s", "sleep_score", "body_battery_max",
                "stress_avg", "hrv_baseline_low_ms", "sleep_need_s"):
        assert key in normal, key
    assert strained["hrv_status"] == "UNBALANCED" and strained["hrv_night_ms"] < normal["hrv_night_ms"]
    assert rows[date(2026, 3, 8)]["vo2max"] == 50.07  # domenica
    assert normal["sleep_need_s"] == 480 * 60  # Garmin la dà in minuti


def test_wellness_rows_ignores_garmin_placeholders() -> None:
    raw = {"daily": {"data": [{"calendarDate": "2026-03-01", "stress": {"avgLevel": -1},
                               "bodyBattery": {"maxValue": -2}, "heartRate": {"restingValue": 50}}]},
           "hrv": None, "sleep": [{"calendarDate": "2026-03-01", "sleepTimeSeconds": 0}], "vo2max": []}
    assert wellness_rows(raw) == {date(2026, 3, 1): {"resting_hr": 50.0}}


def test_sync_wellness_in_chunks_and_idempotent(db, fake_provider) -> None:
    rep = sync_wellness(db, fake_provider, since=date(2026, 3, 1), until=date(2026, 4, 30))
    assert rep.errors == [] and rep.chunks == 3 and rep.days_updated == 61
    again = sync_wellness(db, fake_provider, since=date(2026, 4, 25), until=date(2026, 4, 30))
    assert again.days_updated == 6
    with db() as s:
        assert s.scalar(select(func.count()).select_from(DailyWellness)) == 61
        assert s.scalar(select(func.count()).select_from(RawPayload).where(
            RawPayload.endpoint == "wellness_hrv")) == 4


def test_sync_wellness_continues_after_error(db) -> None:
    class Flaky:
        name = "fake"
        calls = 0

        def get_wellness(self, start, end):
            self.calls += 1
            if self.calls == 1:
                raise ConnectionError("rete giù")
            return synthetic_wellness(start, end)

    rep = sync_wellness(db, Flaky(), since=date(2026, 3, 1), until=date(2026, 4, 15))
    assert len(rep.errors) == 1 and rep.days_updated == 46 - 28
