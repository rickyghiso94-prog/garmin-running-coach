"""API su un database popolato con dati sintetici."""

from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from running_coach.api import deps
from running_coach.ingest.sync import sync_activities
from running_coach.main import app


@pytest.fixture
def client(db, db_url, fake_provider, tmp_path: Path, monkeypatch):
    sync_activities(db, fake_provider, tmp_path, since=date(2026, 3, 1))
    monkeypatch.setattr(deps.config, "database_url", lambda: db_url)
    deps._factory.cache_clear()
    return TestClient(app)


def test_list(client) -> None:
    body = client.get("/api/activities").json()
    assert body["total"] == 3
    assert [i["sport"] for i in body["items"]] == ["Tapis roulant", "Tennis", "Corsa"]  # più recente prima
    run = body["items"][2]
    assert run["pace"] == "5:33/km" and run["distance_km"] == 10.8
    assert run["te_label"] == "Base aerobica"
    assert client.get("/api/activities?group=tennis").json()["total"] == 1


def test_detail(client) -> None:
    run_id = client.get("/api/activities?group=running").json()["items"][-1]["id"]
    d = client.get(f"/api/activities/{run_id}").json()
    assert d["feedback"] == {"rpe": 5.0, "feel": "Forte", "compliance": None}
    assert d["derived"]["decoupling_reliability"] == "alta"
    assert d["zones"]["floors"] == [110, 130, 145, 160, 175]
    assert d["planned"]["name"] == "Fondo lento"
    assert len(d["stream"]["t_min"]) <= 1200
    assert d["stream"]["power_w"][0] == 250
    titles = [i["title"] for i in d["insights"]]
    assert "Buona tenuta aerobica" in titles  # decoupling sintetico 4.65% < 5%


def test_detail_404(client) -> None:
    assert client.get("/api/activities/99999").status_code == 404


def test_status(client) -> None:
    s = client.get("/api/status").json()
    assert s["activities"] == 3 and s["last_sync"] is not None
