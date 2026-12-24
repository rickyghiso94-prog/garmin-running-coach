"""Sync end-to-end con un provider finto che restituisce SOLO dati sintetici (vedi conftest.py)."""

from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import func, select

from running_coach.db.models import Activity, RawPayload
from running_coach.db.session import upgrade
from running_coach.ingest.streams_store import load_stream
from running_coach.ingest.sync import sync_activities


def test_upgrade_creates_missing_data_dir(tmp_path: Path) -> None:
    db_file = tmp_path / "non" / "ancora" / "creata" / "rc.db"
    upgrade(f"sqlite:///{db_file.as_posix()}")
    assert db_file.exists()


def test_sync_end_to_end(db, fake_provider, tmp_path: Path) -> None:
    report = sync_activities(db, fake_provider, tmp_path, since=date(2026, 3, 1), until=date(2026, 3, 31))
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


def test_sync_is_idempotent(db, fake_provider, tmp_path: Path) -> None:
    sync_activities(db, fake_provider, tmp_path, since=date(2026, 3, 1))
    report = sync_activities(db, fake_provider, tmp_path, since=date(2026, 3, 1))
    assert report.activities_new == 0
    assert report.fit_processed == 0
    assert fake_provider.fit_downloads == 2  # i FIT non vengono riscaricati
    with db() as s:
        assert s.scalar(select(func.count()).select_from(Activity)) == 3
        summaries = select(func.count()).select_from(RawPayload).where(RawPayload.endpoint == "activity_summary")
        assert s.scalar(summaries) == 3


def test_failed_activity_does_not_block_others_and_is_retried(db, fake_provider, tmp_path: Path) -> None:
    fake_provider.fail_on = {"1"}
    report = sync_activities(db, fake_provider, tmp_path, since=date(2026, 3, 1))
    assert len(report.errors) == 1 and "ConnectionError" in report.errors[0]
    assert report.fit_processed == 1

    fake_provider.fail_on = set()
    report = sync_activities(db, fake_provider, tmp_path, since=date(2026, 3, 1))
    assert report.errors == [] and report.fit_processed == 1
