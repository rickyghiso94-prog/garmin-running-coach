"""Sync end-to-end con un provider finto che restituisce SOLO dati sintetici."""

from datetime import date
from pathlib import Path

import numpy as np
import pytest
from sqlalchemy import func, select

from running_coach.db.models import Activity, RawPayload
from running_coach.db.session import session_factory, upgrade
from running_coach.ingest.streams_store import load_stream
from running_coach.ingest.sync import sync_activities
from running_coach.synthetic import encode_run_fit, steady_run


def _summary(aid: int, type_key: str, start: str) -> dict:
    return {
        "activityId": aid,
        "activityName": "Corsa sintetica",
        "activityType": {"typeKey": type_key},
        "startTimeLocal": start,
        "startTimeGMT": start,
        "duration": 3600.0,
        "distance": 10800.0,
        "averageSpeed": 3.0,
        "averageHR": 147.0,
        "averageRunningCadenceInStepsPerMinute": 171.0,
        "avgVerticalOscillation": 8.5,
        "avgStrideLength": 105.0,
        "activityTrainingLoad": 120.0,
        "hrTimeInZone_1": 600.0,
        "hrTimeInZone_2": 3000.0,
    }


class FakeProvider:
    name = "fake"

    def __init__(self) -> None:
        run = steady_run(duration_s=3600, hr_start=140, hr_end=154, hr_ramp_start_s=600,
                         altitude=np.full(3600, 100.0))
        self.fit = encode_run_fit(run)
        self.fit_downloads = 0
        self.fail_on: set[str] = set()

    def list_activities(self, start: date, end: date) -> list[dict]:
        return [
            _summary(1, "running", "2026-03-10 07:00:00"),
            _summary(2, "tennis_v2", "2026-03-11 18:00:00"),
            _summary(3, "treadmill_running", "2026-03-12 07:00:00"),
        ]

    def download_fit(self, activity_id: str) -> bytes:
        if activity_id in self.fail_on:
            raise ConnectionError("rete giù")
        self.fit_downloads += 1
        return self.fit

    def get_activity_detail(self, activity_id: str) -> dict:
        return {"summaryDTO": {"directWorkoutRpe": 50, "directWorkoutFeel": 75}}

    def get_planned_workout(self, activity_id: str) -> list:
        return [{"workoutName": "Fondo lento", "sport": "RUNNING", "workoutPhrase": "BASE",
                 "steps": [{"stepIndex": 0, "intensity": "ACTIVE"}]}]

    def get_hr_zones(self) -> list:
        return [{"sport": "RUNNING", "zone1Floor": 110, "zone2Floor": 130, "zone3Floor": 145,
                 "zone4Floor": 160, "zone5Floor": 175}]

    def get_wellness(self, start, end):  # noqa: ANN001
        return {}

    def close(self) -> None:
        pass


@pytest.fixture
def db(tmp_path: Path):
    url = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"
    upgrade(url)
    return session_factory(url)


def test_upgrade_creates_missing_data_dir(tmp_path: Path) -> None:
    db_file = tmp_path / "non" / "ancora" / "creata" / "rc.db"
    upgrade(f"sqlite:///{db_file.as_posix()}")
    assert db_file.exists()


def test_sync_end_to_end(db, tmp_path: Path) -> None:
    provider = FakeProvider()
    report = sync_activities(db, provider, tmp_path, since=date(2026, 3, 1), until=date(2026, 3, 31))
    assert report.errors == []
    assert report.activities_new == 3
    assert report.fit_processed == 2  # solo le corse (outdoor + tapis roulant), non il tennis

    with db() as s:
        run = s.scalar(select(Activity).where(Activity.provider_activity_id == "1"))
        assert run.sport_group == "running"
        assert run.avg_vertical_oscillation_cm == 8.5
        assert run.hr_zone_seconds_provider == [600.0, 3000.0, None, None, None]
        stream = load_stream(run.stream.data)
        assert len(stream.t) == 3600
        assert run.derived.decoupling_pct == pytest.approx(4.65, abs=0.05)
        assert run.derived.decoupling_reliability == "alta"
        assert sum(run.derived.hr_zone_seconds.values()) == pytest.approx(3600)
        assert run.feedback.rpe_raw == 50
        assert run.planned_workout.name == "Fondo lento"
        assert len(run.laps) == 4
        assert Path(run.fit_path).exists()

        tennis = s.scalar(select(Activity).where(Activity.provider_activity_id == "2"))
        assert tennis.sport_group == "tennis" and tennis.stream is None


def test_sync_is_idempotent(db, tmp_path: Path) -> None:
    provider = FakeProvider()
    sync_activities(db, provider, tmp_path, since=date(2026, 3, 1))
    report = sync_activities(db, provider, tmp_path, since=date(2026, 3, 1))
    assert report.activities_new == 0
    assert report.fit_processed == 0
    assert provider.fit_downloads == 2  # i FIT non vengono riscaricati
    with db() as s:
        assert s.scalar(select(func.count()).select_from(Activity)) == 3
        summaries = select(func.count()).select_from(RawPayload).where(RawPayload.endpoint == "activity_summary")
        assert s.scalar(summaries) == 3


def test_failed_activity_does_not_block_others_and_is_retried(db, tmp_path: Path) -> None:
    provider = FakeProvider()
    provider.fail_on = {"1"}
    report = sync_activities(db, provider, tmp_path, since=date(2026, 3, 1))
    assert len(report.errors) == 1 and "ConnectionError" in report.errors[0]
    assert report.fit_processed == 1

    provider.fail_on = set()
    report = sync_activities(db, provider, tmp_path, since=date(2026, 3, 1))
    assert report.errors == [] and report.fit_processed == 1
