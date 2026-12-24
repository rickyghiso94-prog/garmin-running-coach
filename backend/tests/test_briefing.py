"""Parziali al km e briefing per Claude, su dati SINTETICI."""

import numpy as np

from running_coach.analytics.splits import km_splits
from running_coach.synthetic import steady_run


def test_km_splits_steady_run() -> None:
    # 3 m/s per 3600 s = 10,8 km: 10 parziali interi + 800 m
    run = steady_run(duration_s=3600, hr_start=140, hr_end=140, hr_ramp_start_s=600, altitude=np.full(3600, 100.0))
    s = km_splits(run)
    assert len(s) == 11
    assert all(abs(x["pace_s_per_km"] - 333) <= 1 for x in s)  # 1000/3 = 333,3 s/km
    assert 790 <= s[-1]["distance_m"] <= 800  # la serie sintetica termina a ~10,8 km
    assert s[0]["avg_hr"] == 140 and s[0]["elev_delta_m"] == 0


def test_briefing_endpoint(client) -> None:
    run_id = client.get("/api/activities?group=running").json()["items"][-1]["id"]
    body = client.get(f"/api/activities/{run_id}/briefing").json()
    md = body["markdown"]
    assert md.startswith("# Briefing corsa")
    for section in ("## Atleta e obiettivo", "## Parziali al km", "## Pianificato vs eseguito (Fondo lento)",
                    "## Contesto: le 4 settimane prima", "## Cosa ti chiedo"):
        assert section in md
    assert "Maratona" in md and "Z2 130–144" in md
    # Dettaglio per lap con target del piano, metri e dinamiche; dinamiche anche nei parziali al km
    assert "## Dettaglio di ogni lap / segmento" in md
    assert "| 1 | Corsa | — | 2997 | 16:40 | 5:33/km |" in md  # lap sintetici da 1000 s, senza step del piano
    assert "## Parziali al km (con dinamiche di corsa)" in md and "| cadenza | passo cm | contatto |" in md
    assert "| 250 |" in md  # potenza sintetica costante a 250 W
    assert "## Tecnica: oggi contro le tue corse precedenti allo stesso passo" in md
    assert "UN focus tecnico" in md
    # Minimizzazione: niente nome dell'attività (può contenere luoghi), niente orario, niente ID
    assert "Corsa sintetica" not in md
    assert "07:00" not in md
    assert "attivita/" not in md and "activityId" not in md and "RPE 5/10" in md


def test_briefing_only_for_runs(client) -> None:
    tennis_id = client.get("/api/activities?group=tennis").json()["items"][0]["id"]
    assert client.get(f"/api/activities/{tennis_id}/briefing").status_code == 400


def test_coach_instructions(client) -> None:
    md = client.get("/api/coach/instructions").json()["markdown"]
    assert md.startswith("# Istruzioni per il Claude Project")
    assert "Non sei un medico" in md
