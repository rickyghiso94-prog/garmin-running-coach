"""Lettura della tecnica: fasce, confronto con lo storico, deriva con la fatica. Solo dati SINTETICI."""

import numpy as np

from running_coach.analytics import technique as tech
from running_coach.analytics.streams import RunStream


def _stream(minutes: int, gct_end: float, cad_end: float, speed: float = 3.2) -> RunStream:
    t = np.arange(0, minutes * 60, 1.0)
    n = len(t)
    sp = np.full(n, speed)
    frac = t / t[-1]
    gct = np.where(frac < 0.5, 240.0, 240.0 + (gct_end - 240.0) * (frac - 0.5) / 0.5)
    cad = np.where(frac < 0.5, 172.0, 172.0 + (cad_end - 172.0) * (frac - 0.5) / 0.5)
    return RunStream(t=t, distance=np.cumsum(sp), speed=sp, heart_rate=np.full(n, 145.0),
                     extra={"gct_ms": gct, "cadence_spm": cad, "gct_balance_pct": np.full(n, 50.2),
                            "vertical_ratio_pct": np.full(n, 7.8)})


def test_bands() -> None:
    assert tech.band("cadence_spm", 185)["index"] == 0
    assert tech.band("gct_ms", 300)["label"] == "sotto la media"
    assert tech.band("vr_pct", 6.0)["index"] == 0
    assert tech.band("power_w", 250) is None


def test_fatigue_drift_detects_form_breakdown() -> None:
    d = tech.fatigue_drift(_stream(60, gct_end=270, cad_end=164))
    assert d is not None and d["comparable"]
    assert d["change_pct"]["gct_ms"] > 3 and d["change_pct"]["cadence_spm"] < -2
    f = tech.findings({"gct_ms": 250, "cadence_spm": 168}, None, d)
    text = " ".join(x["text"] for x in f)
    assert "contatto al suolo cresce" in text and "cadenza cala" in text


def test_stable_technique_and_short_runs() -> None:
    d = tech.fatigue_drift(_stream(60, gct_end=240, cad_end=172))
    assert any(x["metric"] == "fatigue" and x["level"] == "ok" for x in tech.findings({}, None, d))
    assert tech.fatigue_drift(_stream(20, gct_end=260, cad_end=165)) is None  # troppo breve


def test_baseline_and_balance_findings() -> None:
    f = tech.findings({"gct_ms": 252.0, "cadence_spm": 176.0, "gct_balance_pct": 52.0},
                      {"gct_ms": 240.0, "cadence_spm": 170.0, "gct_balance_pct": 50.3}, None)
    by_metric = {x["metric"]: x for x in f}
    assert by_metric["gct_ms"]["level"] == "watch" and "peggiore" in by_metric["gct_ms"]["text"]
    assert by_metric["cadence_spm"]["level"] == "ok"
    assert any(x["metric"] == "gct_balance_pct" and "sinistro" in x["text"] for x in f)
    res = tech.analyze({"gct_ms": 252.0}, {"gct_ms": 240.0}, None)
    assert res["metrics"][0]["vs_baseline_pct"] == 5.0 and "elastica" in res["metrics"][0]["why"]


def test_technique_api_and_briefings(client) -> None:
    items = client.get("/api/activities?group=running").json()["items"]
    r = client.get(f"/api/activities/{items[0]['id']}/technique")
    assert r.status_code == 200
    t = r.json()["technique"]
    if t:
        assert t["metrics"] and "findings" in t
        assert "Lettura della tecnica" in client.get(f"/api/activities/{items[0]['id']}/briefing").json()["markdown"]
    weekly = client.get("/api/briefing/weekly").json()["markdown"]
    assert "## Tecnica e dati completi di ogni corsa" in weekly


def test_pace_band_dynamics() -> None:
    # Passo gara 4.0 m/s. 20' a 3.2 m/s (0.80 → lento), 10' a 4.0 (gara), 2' a 4.4 (veloce, sotto i 3' minimi)
    seg = [(1200, 3.2, 175.0, 250.0), (600, 4.0, 182.0, 230.0), (120, 4.4, 188.0, 215.0)]
    sp = np.concatenate([np.full(n, v) for n, v, _, _ in seg])
    cad = np.concatenate([np.full(n, c) for n, _, c, _ in seg])
    gct = np.concatenate([np.full(n, g) for n, _, _, g in seg])
    t = np.arange(len(sp), dtype=float)
    st = RunStream(t=t, distance=np.cumsum(sp), speed=sp, heart_rate=np.full(len(sp), 150.0),
                   extra={"cadence_spm": cad, "gct_ms": gct, "vertical_ratio_pct": np.full(len(sp), 8.0)})
    out = tech.pace_band_dynamics(st, 4.0)
    assert set(out) == {"lento", "gara"}
    assert out["lento"]["seconds"] == 1200 and out["lento"]["gct_ms"] == 250
    assert out["gara"]["cadence_spm"] == 182 and out["gara"]["vr_pct"] == 8.0
    # Due corse nella stessa fascia: media pesata sul tempo. (250·1200 + 230·600) / 1800 = 243.3 → 243
    week = tech.combine_band_runs([out["lento"], {**out["gara"], "seconds": 600.0}])
    assert week["minutes"] == 30 and week["runs"] == 2 and week["gct_ms"] == 243
    assert tech.combine_band_runs([]) is None
    no_dyn = RunStream(t=t, distance=np.cumsum(sp), speed=sp, heart_rate=np.full(len(sp), 150.0))
    assert tech.pace_band_dynamics(no_dyn, 4.0) == {}
