"""Carico (ATL/CTL/TSB), segnali di recupero e API, su dati SINTETICI. Valori attesi calcolati a mano."""

from datetime import date, timedelta

import pytest

from running_coach.analytics import load, recovery
from running_coach.ingest.wellness import sync_wellness

D0 = date(2026, 3, 1)


def _days(n: int, start: date = D0) -> list[date]:
    return [start + timedelta(days=i) for i in range(n)]


def test_fitness_fatigue_first_days() -> None:
    loads = {D0: 100.0, D0 + timedelta(days=1): 100.0}
    s = load.fitness_fatigue(load.daily_load_series(loads, D0, D0 + timedelta(days=2)))
    assert s[0]["atl"] == pytest.approx(14.3, abs=0.05)  # 100/7
    assert s[0]["ctl"] == pytest.approx(2.4, abs=0.05)  # 100/42
    assert s[0]["tsb"] == 0
    assert s[1]["tsb"] == pytest.approx(2.38 - 14.29, abs=0.1)  # forma = CTL - ATL del giorno prima
    assert s[2]["load"] == 0 and not s[2]["reliable"]


def test_fitness_fatigue_steady_state_and_status() -> None:
    days = _days(300)
    s = load.fitness_fatigue(load.daily_load_series({d: 80.0 for d in days}, days[0], days[-1]))
    assert s[-1]["ctl"] == pytest.approx(80, abs=0.5) and s[-1]["acwr"] == pytest.approx(1.0, abs=0.02)
    assert load.load_status(s[-1])[0] == "ok"
    assert load.load_status({"acwr": 1.6, "ctl": 50, "tsb": -5})[0] == "attention"
    assert load.load_status({"acwr": 1.35, "ctl": 50, "tsb": -5})[0] == "watch"
    assert load.load_status({"acwr": 1.1, "ctl": 50, "tsb": -20})[0] == "attention"  # TSB/CTL = -0.4


def test_hrv_assessment_uses_personal_baseline() -> None:
    days = _days(70)
    hrv = {d: (55.0 if i % 2 else 65.0) for i, d in enumerate(days)}  # media 60, deviazione standard ~5
    today = days[-1]
    assert recovery.hrv_assessment(hrv, today)["level"] == "ok"
    for d in days[-7:]:
        hrv[d] = 50.0
    a = recovery.hrv_assessment(hrv, today)
    assert a["level"] == "attention" and a["avg7"] == 50.0
    assert a["low"] == pytest.approx(60 - 0.5 * 5.04, abs=0.1)
    assert recovery.hrv_assessment({today: 60.0}, today)["level"] == "na"


def test_rhr_and_sleep_assessment() -> None:
    days = _days(31)
    rhr = {d: 48.0 for d in days}
    today = days[-1]
    assert recovery.rhr_assessment(rhr, today)["level"] == "ok"
    rhr[today] = 54.0
    assert recovery.rhr_assessment(rhr, today)["level"] == "attention"
    rhr[today] = 51.0
    assert recovery.rhr_assessment(rhr, today)["level"] == "watch"

    need = {today: 8 * 3600.0}
    short = {d: 5 * 3600.0 for d in days[-3:]}
    assert recovery.sleep_assessment(short, need, today)["level"] == "attention"
    ok = {d: 7.5 * 3600.0 for d in days[-3:]}
    assert recovery.sleep_assessment(ok, need, today)["level"] == "ok"
    ok[today] = 6.5 * 3600.0  # 6,5 < 85% di 8 h
    assert recovery.sleep_assessment(ok, need, today)["level"] == "watch"


def test_overall() -> None:
    assert recovery.overall(["ok", "ok", "ok", "ok"])[0] == "green"
    assert recovery.overall(["attention", "ok", "ok", "ok"])[0] == "yellow"
    assert recovery.overall(["watch", "watch", "ok", "ok"])[0] == "yellow"
    assert recovery.overall(["attention", "attention", "ok", "ok"])[0] == "red"
    assert recovery.overall(["na", "na", "na", "na"])[0] == "grey"


def test_recovery_and_performance_api(client, db, fake_provider) -> None:
    sync_wellness(db, fake_provider, since=date.today() - timedelta(days=90), until=date.today())
    r = client.get("/api/recovery?days=30").json()
    assert r["readiness"]["color"] in ("green", "yellow", "red")
    assert set(r["readiness"]["signals"]) == {"hrv", "rhr", "sleep", "load"}
    assert "non diagnosi" in r["readiness"]["disclaimer"]
    assert len(r["series"]) == 30 and r["series"][-1]["hrv_avg7"] is not None

    p = client.get("/api/performance?days=365").json()
    assert p["load"] and {"atl", "ctl", "tsb", "acwr"} <= set(p["load"][-1])
    week = next(w for w in p["weeks"] if w["runs"] > 0)
    assert week["km"] > 0 and week["z_low_pct"] is not None
    assert p["vo2max"]
    dyn = p["dynamics_by_pace"]
    assert dyn["race_pace_s_km"] == round(12600 / 42.195)  # 3:30 in maratona = 299 s/km
    assert [b["key"] for b in dyn["bands"]] == ["lento", "medio", "gara", "veloce"]
    assert all(len(b["points"]) == len(p["weeks"]) for b in dyn["bands"])


def test_weekly_briefing(client, db, fake_provider) -> None:
    from sqlalchemy import func, select

    from running_coach.briefing.weekly import build_weekly_briefing
    from running_coach.db.models import Activity

    with db() as s:
        last = s.scalar(select(func.max(Activity.start_time_local))).date()
    sync_wellness(db, fake_provider, since=last - timedelta(days=90), until=last)
    with db() as s:
        text = build_weekly_briefing(s, last)
    for section in ("## Stato di oggi", "## Carico", "## Corse degli ultimi 7 giorni", "## Recupero giorno per giorno",
                    "## Confronto con le 4 settimane precedenti", "UN focus tecnico"):
        assert section in text
    runs = text.split("## Corse degli ultimi 7 giorni (")[1]
    assert not runs.startswith("0)")
    assert "| Giorno | Allenamento | km |" in text and "| Oggi |" in text

    r = client.get("/api/briefing/weekly").json()
    assert r["markdown"].startswith("# Briefing settimanale") and "demo" in r
