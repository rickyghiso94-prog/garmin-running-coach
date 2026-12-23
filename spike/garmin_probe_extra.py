"""Secondo test, solo lettura e solo struttura.

Verifica:
  - lo stress su intervalli più corti (a 30 giorni risponde HTTP 400);
  - se l'API Personal risponde anche su percorsi NON esposti dal client ufficiale:
    Training Readiness, Training Status, previsioni gara, soglia del lattato.
Questi percorsi non sono documentati: se rispondono, vanno trattati come "non garantiti".
"""

import json
import os
from datetime import date, timedelta
from pathlib import Path

import keyring
from garmin_personal_api import GarminPersonalApiClient, PersonalApiAuthenticator

DATA_DIR = Path(os.environ["LOCALAPPDATA"]) / "garmin-running-coach" / "spike-data"


def shape(o, d=0):
    if isinstance(o, dict):
        return "{" + ", ".join(f"{k}: {shape(v, d + 1)}" for k, v in sorted(o.items())) + "}" if d < 2 else f"dict({len(o)})"
    if isinstance(o, list):
        return f"list[{len(o)}] of {shape(o[0], d + 1)}" if o else "[]"
    return "null" if o is None else type(o).__name__


def try_get(c, name, path, params=None):
    try:
        data = c.get(path, params=params)
    except Exception as e:  # noqa: BLE001
        print(f"- {name}: errore {type(e).__name__} HTTP {getattr(e, 'status_code', '?')}")
        return
    (DATA_DIR / f"extra_{name}.json").write_text(json.dumps(data, default=str), encoding="utf-8")
    print(f"- {name}: OK -> {shape(data)[:900]}")


def main():
    key = keyring.get_password("garmin-personal-api", "garmin")
    with PersonalApiAuthenticator(bearer_token_cache_file=DATA_DIR.parent / "bearer-token-cache.json") as a:
        token = a.obtain_token(key)
    del key
    today = date.today()
    y = (today - timedelta(days=1)).isoformat()
    with GarminPersonalApiClient(token.access_token) as c:
        print("## Stress: lunghezza massima dell'intervallo")
        for days in (7, 14, 28):
            try:
                d = c.get_daily_stress((today - timedelta(days=days)).isoformat(), today.isoformat())
                print(f"- {days} giorni: OK -> {shape(d)[:300]}")
            except Exception as e:  # noqa: BLE001
                print(f"- {days} giorni: errore HTTP {getattr(e, 'status_code', '?')}")

        print("## Percorsi non esposti dal client ufficiale")
        try_get(c, "training_readiness", f"/metrics-service/metrics/trainingreadiness/{y}")
        try_get(c, "training_status", f"/metrics-service/metrics/trainingstatus/aggregated/{y}")
        try_get(c, "race_predictions", "/metrics-service/metrics/racepredictions/latest")
        try_get(c, "endurance_score", "/metrics-service/metrics/endurancescore", {"calendarDate": y})
        try_get(c, "hill_score", "/metrics-service/metrics/hillscore", {"calendarDate": y})
        try_get(c, "lactate_threshold", "/biometric-service/biometric/latestLactateThreshold")


if __name__ == "__main__":
    main()
