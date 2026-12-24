"""Fixture condivise. Tutti i dati sono SINTETICI."""

from datetime import date
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from running_coach.api import deps
from running_coach.db.session import session_factory, upgrade
from running_coach.ingest.sync import sync_activities
from running_coach.main import app
from running_coach.synthetic import encode_run_fit, steady_run, synthetic_wellness


def make_summary(aid: int, type_key: str, start: str) -> dict:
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
        "aerobicTrainingEffect": 3.1,
        "trainingEffectLabel": "AEROBIC_BASE",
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
            make_summary(1, "running", "2026-03-10 07:00:00"),
            make_summary(2, "tennis_v2", "2026-03-11 18:00:00"),
            make_summary(3, "treadmill_running", "2026-03-12 07:00:00"),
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
                 "steps": [{"stepIndex": 0, "intensity": "ACTIVE", "durationType": "TIME", "durationValue": 3600,
                            "targetType": "SPEED", "targetValueLow": 2.9, "targetValueHigh": 3.1}]}]

    def get_hr_zones(self) -> list:
        return [{"sport": "RUNNING", "zone1Floor": 110, "zone2Floor": 130, "zone3Floor": 145,
                 "zone4Floor": 160, "zone5Floor": 175}]

    def get_wellness(self, start, end):  # noqa: ANN001
        return synthetic_wellness(start, end, strained_days=frozenset({date(2026, 3, 20)}))

    def close(self) -> None:
        pass


@pytest.fixture
def fake_provider() -> FakeProvider:
    return FakeProvider()


@pytest.fixture
def db_url(tmp_path: Path) -> str:
    url = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"
    upgrade(url)
    return url


@pytest.fixture
def db(db_url: str):
    return session_factory(db_url)


@pytest.fixture
def client(db, db_url, fake_provider, tmp_path: Path, monkeypatch):
    sync_activities(db, fake_provider, tmp_path, since=date(2026, 3, 1))
    monkeypatch.setattr(deps.config, "database_url", lambda: db_url)
    deps._factory.cache_clear()
    return TestClient(app)
