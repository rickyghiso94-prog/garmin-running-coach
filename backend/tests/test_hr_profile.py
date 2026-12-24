"""Stimatore delle zone FC, su dati SINTETICI."""

import numpy as np
import pytest

from running_coach.analytics.hr_profile import best_window_hr, friel_floors, is_hard_effort, sustained_max_hr
from running_coach.analytics.streams import RunStream
from running_coach.zones_service import validate_floors


def _run(hr: np.ndarray) -> RunStream:
    n = len(hr)
    t = np.arange(n, dtype=float)
    return RunStream(t=t, distance=t * 3.0, speed=np.full(n, 3.0), heart_rate=hr.astype(float))


def test_sustained_max_ignores_single_spike() -> None:
    hr = np.full(1800, 150.0)
    hr[900] = 225.0  # picco spurio della fascia
    assert sustained_max_hr(_run(hr)) < 153  # 150 + 75/30 = 152,5


def test_sustained_max_finds_real_effort() -> None:
    hr = np.full(1800, 150.0)
    hr[1000:1120] = 182.0  # 2 minuti a 182
    assert sustained_max_hr(_run(hr)) == pytest.approx(182.0)


def test_best_20_minutes() -> None:
    hr = np.concatenate([np.full(600, 150.0), np.full(1200, 170.0)])  # 10' facili + 20' a 170
    assert best_window_hr(_run(hr)) == pytest.approx(170.0, abs=0.1)  # la finestra include un campione di bordo
    assert best_window_hr(_run(np.full(1000, 160.0))) is None  # corsa più corta di 20'


def test_best_20_needs_hr_coverage() -> None:
    hr = np.full(1800, 165.0)
    hr[::5] = np.nan  # 80% di copertura: sotto la soglia del 90%
    assert best_window_hr(_run(hr)) is None


def test_friel_floors() -> None:
    assert friel_floors(160) == [104, 136, 144, 152, 160]


def test_hard_effort() -> None:
    assert is_hard_effort("LACTATE_THRESHOLD", 3.0, None)
    assert is_hard_effort("AEROBIC_BASE", 4.2, None)
    assert is_hard_effort("AEROBIC_BASE", 3.0, 8.0)
    assert not is_hard_effort("AEROBIC_BASE", 3.0, 5.0)


@pytest.mark.parametrize("floors", [[110, 130, 145, 160], [110, 130, 130, 160, 175], [40, 130, 145, 160, 175]])
def test_validate_floors_rejects(floors) -> None:
    with pytest.raises(ValueError):
        validate_floors(floors)


def test_hr_zones_api_flow(client) -> None:
    state = client.get("/api/settings/hr-zones").json()
    assert state["source"] == "garmin" and state["garmin"] == [110, 130, 145, 160, 175]
    prof = state["profile"]
    assert prof["runs_analysed"] == 2
    assert prof["max_hr"]["bpm"] > 0 and prof["lthr"]["reliability"] == "bassa"  # nessuna seduta dura nei dati finti
    assert len(prof["proposal"]["floors"]) == 5

    res = client.put("/api/settings/hr-zones", json={"floors": [100, 120, 140, 150, 165]}).json()
    assert res["source"] == "personalizzate" and res["recomputed"] == 2
    run_id = client.get("/api/activities?group=running").json()["items"][-1]["id"]
    assert client.get(f"/api/activities/{run_id}").json()["zones"]["floors"] == [100, 120, 140, 150, 165]

    assert client.put("/api/settings/hr-zones", json={"floors": [100, 90, 140, 150, 165]}).status_code == 422
    back = client.put("/api/settings/hr-zones", json={"floors": None}).json()
    assert back["source"] == "garmin" and back["effective"] == [110, 130, 145, 160, 175]


def test_best_20_ignores_interval_sessions() -> None:
    # 6 x (4' veloce a 175 bpm + 2' lento a 140): niente tratto costante di 20', quindi nessuna stima
    fast, slow = 240, 120
    speed = np.tile(np.concatenate([np.full(fast, 4.2), np.full(slow, 2.5)]), 6)
    hr = np.tile(np.concatenate([np.full(fast, 175.0), np.full(slow, 140.0)]), 6)
    t = np.arange(len(hr), dtype=float)
    st = RunStream(t=t, distance=np.cumsum(speed), speed=speed, heart_rate=hr)
    assert best_window_hr(st) is None
