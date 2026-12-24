"""Pulsante "Sincronizza ora": sync in background con provider finto (dati SINTETICI)."""

import time

from running_coach.api import sync as sync_api


def _wait(client) -> dict:
    for _ in range(200):
        s = client.get("/api/sync").json()
        if not s["running"]:
            return s
        time.sleep(0.05)
    raise AssertionError("la sync non è terminata")


def test_sync_now_runs_in_background(client, fake_provider, tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("RUNNING_COACH_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setattr(sync_api, "_make_provider", lambda demo: fake_provider)
    r = client.post("/api/sync")
    assert r.status_code == 202 and r.json()["running"] is True
    s = _wait(client)
    assert s["error"] is None and s["result"]["seen"] == 3 and s["result"]["errors"] == 0


def test_sync_now_reports_error_without_details(client, tmp_path, monkeypatch) -> None:
    class Broken:
        def get_hr_zones(self):
            raise ConnectionError("dettaglio interno che non deve finire nella UI")

        def close(self) -> None:
            pass

    monkeypatch.setenv("RUNNING_COACH_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setattr(sync_api, "_make_provider", lambda demo: Broken())
    client.post("/api/sync")
    s = _wait(client)
    assert "ConnectionError" in s["error"] and "dettaglio interno" not in s["error"]
    assert client.post("/api/sync").status_code == 202  # il lock è stato rilasciato
    _wait(client)
