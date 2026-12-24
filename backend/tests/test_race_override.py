"""Race Predictor, Training Override e diario, su dati SINTETICI. Valori attesi da tabelle pubblicate o a mano."""

import math
from datetime import date, timedelta

import numpy as np
import pytest

from running_coach.analytics import override as ov
from running_coach.analytics import race_predictor as rp

FLOORS = [112, 131, 149, 159, 170]
OK = {"hrv": "ok", "rhr": "ok", "sleep": "ok", "load": "ok"}


# ---------- Race Predictor ----------
def test_daniels_matches_published_tables() -> None:
    # Tabelle VDOT di Daniels: VDOT 50 → 10 km 41:21, maratona 3:10:49
    assert rp.vdot_from_performance(10000, 41 * 60 + 21) == pytest.approx(50, abs=0.3)
    assert rp.time_from_vdot(50, rp.MARATHON_M) == pytest.approx(3 * 3600 + 10 * 60 + 49, abs=90)


def test_best_effort_finds_fastest_segment() -> None:
    t = np.arange(0, 4001, 1.0)
    speed = np.full_like(t, 3.0)
    speed[1000:2000] = 4.0  # 1000 s a 4 m/s = 4 km veloci
    distance = np.concatenate([[0.0], np.cumsum(speed[:-1])])
    assert rp.best_effort_s(t, distance, 4000) == pytest.approx(1000, abs=1)
    assert rp.best_effort_s(t, distance, 50000) is None


def test_tanda_formula() -> None:
    expected = (17.1 + 140 * math.exp(-0.0053 * 60) + 0.55 * 330) * 42.195
    assert rp.tanda_marathon_s(60, 330) == pytest.approx(expected)


def test_predict_summary_and_target() -> None:
    p = rp.predict([(10000, 41 * 60 + 21)], 50, 60, 330, 8, 12600)
    assert {m["id"] for m in p["methods"]} == {"efforts", "vo2max", "tanda"}
    assert p["range_s"][0] <= p["central_s"] <= p["range_s"][1]
    assert p["vs_target"]["verdict"] in ("sotto", "in_range", "sopra")
    # Tanda richiede almeno 6 settimane di dati
    assert "tanda" not in {m["id"] for m in rp.predict([], 50, 60, 330, 3, None)["methods"]}
    assert rp.predict([], None, None, None, 0, 12600)["central_s"] is None


# ---------- Training Override ----------
def test_red_flags_always_rest() -> None:
    for diary in ({"pain_level": 5, "pain_area": "tendine d'Achille"}, {"illness": True}):
        ev = ov.evaluate({"type": "ripetute", "reps": 6}, OK, diary, None, FLOORS)
        assert ev["decision"] == "rest" and ev["red_flag"] and "medico" in ev["summary"]


def test_all_green_keeps_plan() -> None:
    ev = ov.evaluate({"type": "ripetute", "reps": 6, "duration_min": 60}, OK, {"energy": 4}, None, FLOORS)
    assert ev["decision"] == "as_planned" and ev["alternative"] is None


def test_never_dismisses_garmin_recovery_on_hard_session() -> None:
    ev = ov.evaluate({"type": "soglia", "duration_min": 60}, OK, None, {"readiness": 40}, FLOORS)
    assert ev["decision"] == "reduce"
    ev = ov.evaluate({"type": "ripetute"}, {**OK, "hrv": "attention"}, None, None, FLOORS)
    assert ev["decision"] != "as_planned"


def test_reduced_reps_and_easy_replacement() -> None:
    ev = ov.evaluate({"type": "ripetute", "reps": 6, "rep_desc": "1000 m"}, {**OK, "sleep": "watch", "rhr": "watch"},
                     None, None, FLOORS)
    assert ev["decision"] == "reduce" and "4 ripetute invece di 6" in ev["alternative_note"]
    ev = ov.evaluate({"type": "lungo", "duration_min": 120}, {**OK, "hrv": "attention", "rhr": "attention"},
                     None, None, FLOORS)
    assert ev["decision"] == "easy"
    assert any("131–148 bpm" in s["target"] for s in ev["alternative"])  # Z2 con le soglie personali
    ev = ov.evaluate({"type": "facile"}, {"hrv": "attention", "rhr": "attention", "sleep": "attention", "load": "ok"},
                     None, None, FLOORS)
    assert ev["decision"] == "rest"


# ---------- API ----------
def test_diary_and_override_api(client) -> None:
    today = date.today().isoformat()
    assert client.put(f"/api/diary/{(date.today() + timedelta(days=1)).isoformat()}", json={}).status_code == 422
    assert client.put(f"/api/diary/{today}", json={"energy": 9}).status_code == 422
    r = client.put(f"/api/diary/{today}", json={"energy": 2, "soreness": 7, "notes": "gambe pesanti"})
    assert r.status_code == 200 and r.json()["soreness"] == 7
    assert client.get("/api/diary").json()["items"][0]["energy"] == 2

    body = {"planned": {"type": "ripetute", "reps": 8, "rep_desc": "800 m", "duration_min": 65},
            "garmin": {"readiness": 35, "advice": "recover"}}
    ev = client.post("/api/override/evaluate", json=body).json()
    assert ev["evaluation"]["decision"] in ("reduce", "easy", "rest")
    assert ev["briefing"].startswith("# Briefing Training Override") and "energia 2/5" in ev["briefing"]

    saved = client.post("/api/override", json={**body, "choice": "alternative"}).json()
    patched = client.patch(f"/api/override/{saved['id']}", json={"outcome_notes": "bene"}).json()
    assert patched["choice"] == "alternative" and patched["outcome_notes"] == "bene"
    assert client.get("/api/override").json()["items"][0]["id"] == saved["id"]
    assert client.patch("/api/override/9999", json={}).status_code == 404

    weekly = client.get("/api/briefing/weekly").json()["markdown"]
    assert "## Diario" in weekly and "## Decisioni di Training Override" in weekly


def test_race_predictor_api(client) -> None:
    p = client.get("/api/race-predictor").json()
    assert "disclaimer" in p and len(p["trend"]) == 12
    if p["methods"]:
        assert p["range_s"][0] <= p["central_s"] <= p["range_s"][1]
