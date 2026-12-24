"""Modalità demo: dati SINTETICI, sync senza errori, flag demo e regola di sicurezza su --data-dir."""

from datetime import date

from sqlalchemy import func, select

from running_coach import settings_store
from running_coach.__main__ import _cmd_demo
from running_coach.db.models import Activity, PlannedWorkout
from running_coach.demo import DemoProvider
from running_coach.ingest.sync import sync_activities


def test_demo_sync_creates_synthetic_activities(db, tmp_path):
    report = sync_activities(db, DemoProvider(), tmp_path, since=date(2020, 1, 1))
    assert report.errors == []
    with db() as s:
        assert s.scalar(select(func.count(Activity.id))) == report.activities_new > 0
        assert s.scalar(select(func.count()).select_from(PlannedWorkout)) > 0
        assert settings_store.get(s, "demo") is False


def test_demo_command_refuses_without_data_dir(monkeypatch):
    monkeypatch.delenv("RUNNING_COACH_DATA_DIR", raising=False)
    assert _cmd_demo(None) == 1
