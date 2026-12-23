"""Test di fattibilità della Garmin Personal API (solo lettura).

Cosa fa:
  - legge la chiave da Gestione credenziali di Windows (indirizzo 'garmin-personal-api', utente 'garmin');
  - chiama ogni endpoint utile sugli ultimi N giorni;
  - scarica l'ultima corsa e analizza il file FIT;
  - salva i JSON grezzi in %LOCALAPPDATA%\\garmin-running-coach\\spike-data (sul PC, fuori da OneDrive);
  - scrive un report di sola STRUTTURA (nomi dei campi, conteggi, date): nessun valore di salute.

Non modifica nulla sull'account Garmin: usa solo richieste GET.
Non stampa e non salva mai la chiave o il token.
"""

from __future__ import annotations

import io
import json
import os
import sys
import traceback
import zipfile
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

import keyring
from garmin_personal_api import GarminPersonalApiClient, PersonalApiAuthenticator

DAYS = 30
DATA_DIR = Path(os.environ["LOCALAPPDATA"]) / "garmin-running-coach" / "spike-data"
REPORT = DATA_DIR / "report.md"

# Campi FIT che ci interessano per corsa, running dynamics, potenza e Training Effect.
FIT_FIELDS_OF_INTEREST = {
    "record_mesgs": [
        "heart_rate", "enhanced_speed", "cadence", "fractional_cadence", "power",
        "vertical_oscillation", "stance_time", "stance_time_percent", "stance_time_balance",
        "vertical_ratio", "step_length", "enhanced_altitude", "position_lat",
    ],
    "session_mesgs": [
        "total_training_effect", "total_anaerobic_training_effect", "training_load_peak",
        "avg_power", "normalized_power", "avg_vertical_oscillation", "avg_stance_time",
        "avg_vertical_ratio", "avg_step_length", "avg_heart_rate", "threshold_power",
        "total_ascent", "avg_running_cadence",
    ],
    "lap_mesgs": ["avg_power", "avg_heart_rate", "avg_vertical_oscillation", "avg_stance_time"],
}

lines: list[str] = []


def out(s: str = "") -> None:
    print(s)
    lines.append(s)


def shape(obj, depth: int = 0, max_depth: int = 2) -> str:
    """Descrive la struttura di un JSON senza mostrarne i valori."""
    if isinstance(obj, dict):
        if depth >= max_depth:
            return f"dict({len(obj)} chiavi)"
        inner = ", ".join(f"{k}: {shape(v, depth + 1, max_depth)}" for k, v in sorted(obj.items()))
        return "{" + inner + "}"
    if isinstance(obj, list):
        if not obj:
            return "[]"
        return f"list[{len(obj)}] of {shape(obj[0], depth + 1, max_depth)}"
    if obj is None:
        return "null"
    return type(obj).__name__


def save(name: str, data) -> None:
    (DATA_DIR / f"{name}.json").write_text(json.dumps(data, default=str, indent=1), encoding="utf-8")


def probe(name: str, fn, *args, **kwargs):
    try:
        data = fn(*args, **kwargs)
    except Exception as e:  # noqa: BLE001 - vogliamo sapere cosa fallisce, non fermarci
        status = getattr(e, "status_code", None)
        out(f"### {name}\n- ESITO: errore {type(e).__name__}" + (f" (HTTP {status})" if status else ""))
        out("")
        return None
    save(name, data)
    n = len(data) if isinstance(data, (list, dict)) else ("vuoto" if data is None else 1)
    out(f"### {name}\n- ESITO: ok, elementi: {n}")
    out(f"- struttura: `{shape(data)[:1500]}`")
    out("")
    return data


def activity_history(client) -> None:
    """Scorre l'elenco attività (solo metadati) per capire quanto indietro arriva lo storico."""
    out("## Profondità dello storico attività")
    total, oldest, newest, types = 0, None, None, Counter()
    start, page = 0, 100
    for _ in range(60):  # tetto: 6000 attività
        try:
            batch = client.search_activities(start=start, limit=page)
        except Exception as e:  # noqa: BLE001
            out(f"- paginazione interrotta a start={start}: {type(e).__name__}")
            break
        if not batch:
            break
        for a in batch:
            total += 1
            d = str(a.get("startTimeLocal", ""))[:10]
            if d:
                oldest = d if oldest is None or d < oldest else oldest
                newest = d if newest is None or d > newest else newest
            types[(a.get("activityType") or {}).get("typeKey", "?")] += 1
        if len(batch) < page:
            break
        start += page
    out(f"- attività totali raggiungibili: {total}")
    out(f"- dalla {oldest} alla {newest}")
    out(f"- per tipo: {dict(types.most_common(12))}")
    out("")


def wellness_depth(client) -> None:
    """Verifica se i dati di salute esistono anche lontano nel passato."""
    out("## Profondità dello storico benessere (HRV e sonno)")
    today = date.today()
    for years_back in (1, 2, 3):
        end = today - timedelta(days=365 * years_back)
        start = end - timedelta(days=6)
        for label, fn in (("HRV", client.get_daily_hrv_summaries), ("sonno", client.get_daily_sleep_summaries)):
            try:
                data = fn(start.isoformat(), end.isoformat())
                n = len(data) if isinstance(data, (list, dict)) else 0
                out(f"- {label}, {years_back} anni fa ({start}..{end}): {'dati presenti' if n else 'vuoto'} ({n})")
            except Exception as e:  # noqa: BLE001
                out(f"- {label}, {years_back} anni fa: errore {type(e).__name__} {getattr(e, 'status_code', '')}")
    out("")


def analyse_fit(client, activities) -> None:
    out("## File FIT dell'ultima corsa")
    runs = [a for a in (activities or []) if "running" in str((a.get("activityType") or {}).get("typeKey", ""))]
    if not runs:
        out("- nessuna corsa negli ultimi giorni: salto l'analisi del FIT")
        return
    run = runs[0]
    out(f"- attività del {str(run.get('startTimeLocal', ''))[:10]}, tipo {(run.get('activityType') or {}).get('typeKey')}")
    try:
        raw = client.download_activity(run["activityId"])
    except Exception as e:  # noqa: BLE001
        out(f"- download fallito: {type(e).__name__} {getattr(e, 'status_code', '')}")
        return
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            names = z.namelist()
            fit_name = next((n for n in names if n.lower().endswith(".fit")), None)
            out(f"- contenuto ZIP: {names}")
            if not fit_name:
                return
            fit_bytes = z.read(fit_name)
    except zipfile.BadZipFile:
        fit_bytes = raw
        out("- il download non è uno ZIP: lo tratto come FIT diretto")
    (DATA_DIR / "latest_run.fit").write_bytes(fit_bytes)

    from garmin_fit_sdk import Decoder, Stream

    decoder = Decoder(Stream.from_byte_array(bytearray(fit_bytes)))
    messages, errors = decoder.read()
    out(f"- errori di decodifica: {len(errors)}")
    out(f"- tipi di messaggio: {sorted(str(k) for k in messages)}")
    for mesg, fields in FIT_FIELDS_OF_INTEREST.items():
        rows = messages.get(mesg, [])
        present = {f for r in rows for f, v in r.items() if v is not None}
        out(f"- {mesg} ({len(rows)} righe)")
        out(f"  - presenti: {sorted(f for f in fields if f in present)}")
        out(f"  - assenti: {sorted(f for f in fields if f not in present)}")
        unknown = sorted(str(f) for f in present if not isinstance(f, str) or f.isdigit())
        out(f"  - campi non documentati (numerici): {len(unknown)} {unknown[:30]}")
    hrv = messages.get("hrv_mesgs", [])
    out(f"- hrv_mesgs (intervalli RR, richiede 'Registra HRV' sull'orologio): {len(hrv)} righe")
    out("")


def main() -> int:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    api_key = keyring.get_password("garmin-personal-api", "garmin")
    if not api_key:
        print("Chiave non trovata in Gestione credenziali (indirizzo 'garmin-personal-api', utente 'garmin').")
        return 1

    end = date.today()
    start = end - timedelta(days=DAYS)
    s, e = start.isoformat(), end.isoformat()

    out(f"# Report del test Garmin Personal API ({end})")
    out(f"Periodo: {s} .. {e}. Solo struttura, nessun valore. JSON grezzi in {DATA_DIR}")
    out("")

    # Il token (24 h) viene messo in cache sul PC, fuori da OneDrive.
    with PersonalApiAuthenticator(bearer_token_cache_file=DATA_DIR.parent / "bearer-token-cache.json") as auth:
        token = auth.obtain_token(api_key)
    del api_key

    with GarminPersonalApiClient(token.access_token) as c:
        out("## Endpoint (ultimi %d giorni)" % DAYS)
        acts = probe("activities_search", c.search_activities, start=0, limit=100, start_date=s, end_date=e)
        if acts:
            probe("activity_detail_latest", c.get_activity, acts[0]["activityId"])
            probe("activity_workouts_latest", c.get_activity_workouts, acts[0]["activityId"])
        probe("activity_types", c.get_activity_types)
        probe("wellness_activity_summaries", c.get_wellness_activity_summaries, s, e)
        probe("sleep_summaries", c.get_daily_sleep_summaries, s, e)
        probe("sleep_yesterday", c.get_daily_sleep, (end - timedelta(days=1)).isoformat())
        probe("hrv_summaries", c.get_daily_hrv_summaries, s, e)
        probe("hrv_yesterday", c.get_daily_hrv, (end - timedelta(days=1)).isoformat())
        probe("stress_daily", c.get_daily_stress, s, e)
        probe("body_battery", c.get_daily_body_battery, s, e)
        probe("heart_rate_yesterday", c.get_daily_heart_rate, (end - timedelta(days=1)).isoformat())
        probe("daily_summaries", c.get_daily_summaries, s, e)
        probe("spo2_yesterday", c.get_daily_spo2, (end - timedelta(days=1)).isoformat())
        probe("weight", c.get_weight_measurements, s, e)
        probe("vo2max_running", c.get_daily_vo2_max, s, e, sport=["RUNNING"])
        probe("vo2max_any", c.get_daily_vo2_max, s, e)
        probe("hr_zones", c.get_heart_rate_zones)
        probe("user_profile_settings", c.get_user_profile_settings)
        probe("fitness_age", c.get_fitness_age, e)

        analyse_fit(c, acts)
        activity_history(c)
        wellness_depth(c)

    REPORT.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nReport scritto in {REPORT}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:  # noqa: BLE001
        # Il traceback non contiene la chiave: viene cancellata prima delle chiamate e non è mai passata ai log.
        traceback.print_exc()
        sys.exit(2)
