"""Briefing di una singola corsa per il coach Claude.

Il testo è MINIMIZZATO: niente GPS, niente nome dell'attività (può contenere luoghi), niente ID,
niente orario di partenza, niente credenziali. Solo le metriche che servono all'analisi,
ciascuna con la sua affidabilità, e i dati mancanti dichiarati come tali.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from running_coach.db.models import Activity

CONTEXT_DAYS = 28
NA = "n/d"


def _hms(seconds: float | None) -> str:
    if seconds is None:
        return NA
    s = round(seconds)
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"


def _pace(sec_per_km: float | None) -> str:
    if not sec_per_km:
        return NA
    s = round(sec_per_km)
    return f"{s // 60}:{s % 60:02d}/km"


def _v(value: Any, unit: str = "", digits: int = 0) -> str:
    if value is None:
        return NA
    if isinstance(value, float):
        value = round(value, digits) if digits else round(value)
    text = f"{value}".replace(".", ",")
    return f"{text} {unit}".strip()


def training_context(session: Session, a: Activity) -> dict[str, Any]:
    """Volume delle 4 settimane PRIMA della corsa, a finestre di 7 giorni (la più recente per prima)."""
    start = a.start_time_local - timedelta(days=CONTEXT_DAYS)
    rows = session.scalars(
        select(Activity).where(Activity.start_time_local >= start, Activity.start_time_local < a.start_time_local)
    ).all()
    weeks = []
    for w in range(CONTEXT_DAYS // 7):
        hi = a.start_time_local - timedelta(days=7 * w)
        lo = hi - timedelta(days=7)
        acts = [r for r in rows if lo <= r.start_time_local < hi]
        runs = [r for r in acts if r.sport_group == "running"]
        weeks.append({
            "runs": len(runs),
            "km": round(sum((r.distance_m or 0) for r in runs) / 1000, 1),
            "longest_km": round(max(((r.distance_m or 0) for r in runs), default=0) / 1000, 1),
            "other_sessions": len(acts) - len(runs),
            "load": round(sum((r.training_load or 0) for r in acts)),
        })
    return {"weeks": weeks}


def build_run_briefing(
    detail: dict[str, Any],
    splits: list[dict],
    context: dict[str, Any],
    goal: dict[str, Any] | None,
    today: date,
) -> str:
    sm, fb, der, zones = detail["summary"], detail["feedback"], detail["derived"], detail["zones"]
    run_day = datetime.fromisoformat(detail["date"]).date()
    lines: list[str] = ["# Briefing corsa", ""]
    lines.append("_Generato dall'app Running Coach. Dati Garmin minimizzati: niente GPS, luoghi o identificativi. "
                 "\"n/d\" = dato non disponibile; ogni metrica derivata riporta la sua affidabilità._")
    lines.append("")

    # Atleta e obiettivo
    lines.append("## Atleta e obiettivo")
    if goal:
        race_day = date.fromisoformat(goal["date"])
        weeks_to_race = (race_day - run_day).days / 7
        target_pace = int(goal["target_time_s"] / goal["distance_km"])  # troncato, come nelle tabelle dei passi
        lines.append(f"- Gara obiettivo: {goal['name']} ({_v(goal['distance_km'], 'km', 3)}) il {race_day:%d/%m/%Y}, "
                     f"target {_hms(goal['target_time_s'])} ({_pace(target_pace)})")
        lines.append(f"- Alla data della corsa mancavano {weeks_to_race:.1f} settimane alla gara".replace(".", ","))
    lines.append("- Il piano è quello di Garmin Coach: non va sostituito, va interpretato")
    floors = zones.get("floors")
    if floors:
        lines.append(f"- Zone FC corsa (bpm): Z1 {floors[0]}–{floors[1] - 1}, Z2 {floors[1]}–{floors[2] - 1}, "
                     f"Z3 {floors[2]}–{floors[3] - 1}, Z4 {floors[3]}–{floors[4] - 1}, Z5 ≥{floors[4]}")
    lines.append("")

    # Riepilogo
    lines.append(f"## La corsa ({run_day:%d/%m/%Y}, {detail['sport']})")
    if detail.get("workout"):
        lines.append(f"- Allenamento pianificato: {detail['workout']}")
    lines.append(f"- Distanza {_v(detail.get('distance_km'), 'km', 2)} · tempo {_hms(detail.get('duration_s'))} "
                 f"(in movimento {_hms(sm.get('moving_duration_s'))})")
    lines.append(f"- Passo medio {detail.get('pace') or NA} · "
                 f"passo corretto per pendenza (GAP) {sm.get('gap_pace') or NA}")
    lines.append(f"- FC media {_v(detail.get('avg_hr'), 'bpm')} · max {_v(sm.get('max_hr'), 'bpm')}")
    lines.append(f"- Dislivello positivo {_v(sm.get('elevation_gain_m'), 'm')}")
    lines.append(f"- Training Effect aerobico {_v(sm.get('aerobic_te'), '', 1)} · anaerobico "
                 f"{_v(sm.get('anaerobic_te'), '', 1)} · etichetta Garmin: {detail.get('te_label') or NA} · "
                 f"carico {_v(detail.get('training_load'))}")
    lines.append(f"- Sensazioni dichiarate: RPE {f"{fb['rpe']:g}" if fb.get('rpe') is not None else NA}/10 · "
                 f"{fb.get('feel') or NA}")
    lines.append(f"- Dinamiche medie: cadenza {_v(sm.get('avg_cadence_spm'), 'passi/min')}, contatto al suolo "
                 f"{_v(sm.get('avg_gct_ms'), 'ms')}, oscillazione verticale "
                 f"{_v(sm.get('avg_vertical_oscillation_cm'), 'cm', 1)}, rapporto verticale "
                 f"{_v(sm.get('avg_vertical_ratio_pct'), '%', 1)}, potenza {_v(sm.get('avg_power_w'), 'W')} "
                 "(potenza Garmin: utile solo come trend)")
    lines.append("")

    # Zone
    sec = zones.get("seconds")
    if sec:
        total = sum(v for k, v in sec.items() if k.startswith("Z")) or 1
        parts = [f"{z} {sec.get(z, 0) / 60:.0f}′ ({sec.get(z, 0) / total:.0%})" for z in ("Z1", "Z2", "Z3", "Z4", "Z5")]
        lines.append("## Tempo nelle zone FC")
        lines.append("- " + " · ".join(parts) + (f" · sotto Z1 {sec.get('Z0', 0) / 60:.0f}′" if sec.get("Z0") else ""))
        lines.append("")

    # Derivate
    lines.append("## Metriche calcolate dall'app")
    dec = der.get("decoupling_pct")
    lines.append(f"- Deriva cardiaca (decoupling Pa:HR): {_v(dec, '%', 1) if dec is not None else 'non valutabile'} "
                 f"· affidabilità {der.get('decoupling_reliability') or NA}")
    lines.append(f"- Efficiency Factor (GAP m/min ÷ FC): {_v(der.get('efficiency_factor'), '', 3)} "
                 f"· affidabilità {der.get('ef_reliability') or NA}")
    lines.append("")

    # Parziali
    if splits:
        lines.append("## Parziali al km")
        lines.append("| km | passo | FC | dislivello |")
        lines.append("|---:|---:|---:|---:|")
        for s in splits:
            label = str(s["km"]) if s["distance_m"] >= 990 else f"{s['km']} ({s['distance_m']} m)"
            elev = NA if s["elev_delta_m"] is None else f"{s['elev_delta_m']:+d} m"
            lines.append(f"| {label} | {_pace(s['pace_s_per_km'])} | {_v(s['avg_hr'])} | {elev} |")
        lines.append("")

    # Piano vs eseguito
    planned = detail.get("planned")
    if planned:
        lines.append(f"## Pianificato vs eseguito ({planned['name']})")
        lines.append("| segmento | target | eseguito | FC | esito |")
        lines.append("|---|---|---|---:|---|")
        for r in planned["rows"]:
            seg = r["segment"] + (f" #{r['lap_number']}" if r.get("lap_number", 1) > 1 else "")
            dev = f" ({r['deviation_pct']:+.1f}%)".replace(".", ",") if r.get("deviation_pct") else ""
            lines.append(f"| {seg} | {r['target']} | {r.get('actual_pace') or NA} | {_v(r.get('actual_hr'))} | "
                         f"{r['status'].replace('_', ' ')}{dev} |")
        if planned.get("missing_steps"):
            lines.append(f"\nStep del piano non eseguiti: {len(planned['missing_steps'])}")
        lines.append("")

    # Insight
    if detail.get("insights"):
        lines.append("## Osservazioni automatiche (regole deterministiche, non diagnosi)")
        for i in detail["insights"]:
            lines.append(f"- **{i['title']}** — {i['text']} _(affidabilità {i['reliability']})_")
        lines.append("")

    # Contesto
    weeks = context.get("weeks") or []
    if weeks:
        lines.append("## Contesto: le 4 settimane prima di questa corsa")
        lines.append("| settimana | corse | km | lungo più lungo | altre sessioni | carico |")
        lines.append("|---|---:|---:|---:|---:|---:|")
        for idx, w in enumerate(weeks):
            name = "ultimi 7 giorni" if idx == 0 else f"{7 * idx + 1}–{7 * (idx + 1)} giorni prima"
            lines.append(f"| {name} | {w['runs']} | {_v(w['km'], '', 1)} | {_v(w['longest_km'], 'km', 1)} | "
                         f"{w['other_sessions']} | {w['load']} |")
        lines.append("")

    lines.append("## Cosa ti chiedo")
    lines.append("1. Com'è andata rispetto allo scopo della seduta e al piano Garmin Coach?")
    lines.append("2. Cosa dicono FC, deriva e passo sulla forma aerobica, tenendo conto dell'affidabilità dei dati?")
    lines.append("3. C'è qualcosa da adattare nei prossimi giorni (intensità, recupero) senza stravolgere il piano?")
    lines.append("4. Rispetto all'obiettivo di gara, questa corsa è coerente con il percorso?")
    lines.append("")
    lines.append(f"_Briefing generato il {today:%d/%m/%Y}._")
    return "\n".join(lines)
