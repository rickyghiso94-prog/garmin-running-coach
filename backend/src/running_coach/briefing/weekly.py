"""Briefing settimanale da incollare nel Claude Project: corse, carico e recupero degli ultimi 7 giorni.

Minimizzato come il briefing della corsa: niente GPS, luoghi, nomi o identificativi; solo date e valori aggregati.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from sqlalchemy.orm import Session

from running_coach import performance_service as ps
from running_coach import settings_store, zones_service
from running_coach.analytics.override import TYPE_LABELS
from running_coach.briefing.run import NA, _hms, _pace, _v
from running_coach.briefing.weekly_technique import technique_sections
from running_coach.db.models import DailyWellness, DiaryEntry, OverrideDecision
from running_coach.insights.labels import SPORT_LABELS, rpe_from_raw, te_label

DAYS_IT = ["lun", "mar", "mer", "gio", "ven", "sab", "dom"]
COLOR_IT = {"green": "via libera", "yellow": "con prudenza", "red": "priorità al recupero",
            "grey": "dati insufficienti"}
LEVEL_IT = {"ok": "ok", "watch": "da osservare", "attention": "attenzione", "na": "n/d"}
SIGNAL_IT = {"hrv": "HRV", "rhr": "FC a riposo", "sleep": "Sonno", "load": "Carico"}
COMPARE_WEEKS = 4


def _day(d: date) -> str:
    return f"{DAYS_IT[d.weekday()]} {d:%d/%m}"


def _pct(v: Any) -> str:
    return NA if v is None else f"{v}%"


def _zone_pcts(z: dict[str, float] | None) -> tuple[str, str, str]:
    z = z or {}
    low = z.get("Z0", 0) + z.get("Z1", 0) + z.get("Z2", 0)
    mid = z.get("Z3", 0)
    high = z.get("Z4", 0) + z.get("Z5", 0)
    tot = low + mid + high
    if not tot:
        return NA, NA, NA
    return tuple(f"{round(x / tot * 100)}%" for x in (low, mid, high))  # type: ignore[return-value]


def _week_row(label: str, w: dict[str, Any]) -> str:
    return (f"| {label} | {w['runs']} | {_v(w['km'], '', 1)} | {_v(w['longest_km'], '', 1)} | {w['load']} | "
            f"{w['other']} | {_pct(w['z_low_pct'])} / {_pct(w['z_mid_pct'])} / {_pct(w['z_high_pct'])} | "
            f"{_v(w['ef_easy'], '', 3)} | {_v(w['cadence_easy'])} | {_v(w['gct_easy'])} |")


def build_weekly_briefing(session: Session, today: date) -> str:
    start = today - timedelta(days=6)
    goal = settings_store.get(session, "goal_race")
    floors, _src = zones_service.effective_floors(session)
    lines: list[str] = ["# Briefing settimanale", ""]
    lines.append("_Generato dall'app Running Coach. Dati Garmin minimizzati: niente GPS, luoghi o identificativi. "
                 "\"n/d\" = dato non disponibile. Gli indicatori di recupero orientano l'allenamento, "
                 "non sono diagnosi mediche._")
    lines.append("")

    lines.append("## Atleta e obiettivo")
    if goal:
        race_day = date.fromisoformat(goal["date"])
        target_pace = int(goal["target_time_s"] / goal["distance_km"])
        lines.append(f"- Gara obiettivo: {goal['name']} ({_v(goal['distance_km'], 'km', 3)}) il {race_day:%d/%m/%Y}, "
                     f"target {_hms(goal['target_time_s'])} ({_pace(target_pace)})")
        lines.append(f"- Mancano {(race_day - today).days / 7:.1f} settimane alla gara".replace(".", ","))
    lines.append("- Il piano è quello di Garmin Coach: non va sostituito, va interpretato")
    if floors:
        lines.append(f"- Zone FC corsa (bpm): Z1 {floors[0]}–{floors[1] - 1}, Z2 {floors[1]}–{floors[2] - 1}, "
                     f"Z3 {floors[2]}–{floors[3] - 1}, Z4 {floors[3]}–{floors[4] - 1}, Z5 ≥{floors[4]}")
    lines.append(f"- Periodo analizzato: {_day(start)} – {_day(today)}")
    lines.append("")

    # Stato di oggi
    r = ps.readiness(session, today)
    lines.append(f"## Stato di oggi: {COLOR_IT[r['color']]}")
    if r["stale"]:
        lines.append(f"_Ultimi dati di benessere disponibili: {_day(date.fromisoformat(r['day']))}._")
    lines.append(f"- Sintesi: {r['summary']}")
    for k, s in r["signals"].items():
        lines.append(f"- {SIGNAL_IT.get(k, k)} ({LEVEL_IT[s['level']]}): {s['text']}")
    lines.append("")

    # Carico
    series = ps.load_series(session, today)
    by_day = {p["day"]: p for p in series}
    lines.append("## Carico (Training Load Garmin, modello forma/fatica)")
    if series:
        lines.append("| | Forma di fondo (CTL 42 g) | Fatica (ATL 7 g) | Forma (TSB) | Acuto/cronico |")
        lines.append("|---|---|---|---|---|")
        for label, d in (("Oggi", today), ("7 giorni fa", today - timedelta(days=7)),
                         ("28 giorni fa", today - timedelta(days=28))):
            p = by_day.get(d)
            if p:
                lines.append(f"| {label} | {_v(p['ctl'])} | {_v(p['atl'])} | {_v(p['tsb'])} | {_v(p['acwr'], '', 2)} |")
        if len(series) < 42:
            lines.append("_Meno di 42 giorni di storico: CTL non ancora affidabile._")
    else:
        lines.append("Nessun carico registrato.")
    lines.append("")

    # Attività degli ultimi 7 giorni
    acts = [(a, d) for a, d in ps._activities_since(session, start) if ps._date(a.start_time_local) <= today]
    runs = [(a, d) for a, d in acts if a.sport_group == "running"]
    others = [a for a, _ in acts if a.sport_group != "running"]
    lines.append(f"## Corse degli ultimi 7 giorni ({len(runs)})")
    if runs:
        lines.append("| Giorno | Allenamento | km | Durata | Passo | FC media | Effetto (TE) | Carico | "
                     "Z1-2 / Z3 / Z4-5 | Deriva FC | EF | RPE | Esecuzione piano |")
        lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        for a, d in runs:
            fb = a.feedback
            pw = a.planned_workout
            zl, zm, zh = _zone_pcts(d.hr_zone_seconds if d else None)
            rpe = rpe_from_raw(fb.rpe_raw) if fb else None
            comp = fb.compliance_score if fb else None
            lines.append(
                f"| {_day(ps._date(a.start_time_local))} | {(pw.name if pw and pw.name else 'libera')} | "
                f"{_v((a.distance_m or 0) / 1000, '', 2)} | {_hms(a.duration_s)} | "
                f"{_pace(1000 / a.avg_speed_ms) if a.avg_speed_ms else NA} | {_v(a.avg_hr)} | "
                f"{te_label(a.te_label) or NA} | {_v(a.training_load)} | {zl} / {zm} / {zh} | "
                f"{_v(d.decoupling_pct if d else None, '%', 1)} | {_v(d.efficiency_factor if d else None, '', 3)} | "
                f"{f'{rpe:g}/10' if rpe is not None else NA} | {_v(comp, '%') if comp is not None else NA} |")
    else:
        lines.append("Nessuna corsa.")
    if others:
        kinds: dict[str, int] = {}
        for a in others:
            label = SPORT_LABELS.get(a.sport, a.sport_group)
            kinds[label] = kinds.get(label, 0) + 1
        lines.append("")
        lines.append("Altre attività: " + ", ".join(f"{k} ×{n}" for k, n in kinds.items())
                     + f" (carico totale {round(sum(a.training_load or 0 for a in others))})")
    lines.append("")

    # Recupero giorno per giorno
    rows = {w.day: w for w in session.query(DailyWellness).filter(DailyWellness.day >= start,
                                                                   DailyWellness.day <= today)}
    lines.append("## Recupero giorno per giorno")
    hrv = r["signals"]["hrv"]
    if hrv.get("low") is not None:
        lines.append(f"_Normalità HRV (60 giorni precedenti): {_v(hrv['low'])}–{_v(hrv['high'])} ms "
                     f"sulla media di 7 giorni._")
    lines.append("| Giorno | HRV notte (ms) | Stato HRV Garmin | FC riposo | Sonno (h) | Fabbisogno (h) | "
                 "Punteggio sonno | Body Battery max | Stress medio |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for i in range(7):
        d = start + timedelta(days=i)
        w = rows.get(d)
        if not w:
            lines.append(f"| {_day(d)} | {' | '.join([NA] * 8)} |")
            continue
        lines.append(
            f"| {_day(d)} | {_v(w.hrv_night_ms)} | {(w.hrv_status or NA).lower()} | {_v(w.resting_hr)} | "
            f"{_v(w.sleep_s / 3600 if w.sleep_s else None, '', 1)} | "
            f"{_v(w.sleep_need_s / 3600 if w.sleep_need_s else None, '', 1)} | {_v(w.sleep_score)} | "
            f"{_v(w.body_battery_max)} | {_v(w.stress_avg)} |")
    lines.append("")

    # Tecnica: dinamiche di ogni corsa, fatica, lap, andamento allo stesso passo, osservazioni
    lines.extend(technique_sections(session, start, today))

    # Diario e decisioni di override (solo se compilati)
    diary = {e.day: e for e in session.query(DiaryEntry).filter(DiaryEntry.day >= start, DiaryEntry.day <= today)}
    if diary:
        lines.append("## Diario (come mi sentivo)")
        lines.append("| Giorno | Energia /5 | Indolenzimento /10 | Dolore /10 | Zona | Malattia | Note |")
        lines.append("|---|---|---|---|---|---|---|")
        for d in sorted(diary):
            e = diary[d]
            lines.append(f"| {_day(d)} | {_v(e.energy)} | {_v(e.soreness)} | {_v(e.pain_level)} | "
                         f"{e.pain_area or '—'} | "
                         f"{'sì' if e.illness else 'no'} | {(e.notes or '—').replace('|', '/')[:200]} |")
        lines.append("")
    decisions = session.query(OverrideDecision).filter(OverrideDecision.day >= start,
                                                       OverrideDecision.day <= today).all()
    if decisions:
        lines.append("## Decisioni di Training Override")
        choice_it = {"planned": "fatto come previsto", "alternative": "fatta l'alternativa", "rest": "riposo",
                     None: "scelta non registrata"}
        for o in sorted(decisions, key=lambda x: x.day):
            lines.append(f"- {_day(o.day)}: previsto {TYPE_LABELS.get(o.planned.get('type'), '?')}, "
                         f"l'app suggeriva \"{o.evaluation.get('label')}\" → {choice_it.get(o.choice, o.choice)}"
                         + (f". Esito: {o.outcome_notes}" if o.outcome_notes else ""))
        lines.append("")

    # Confronto con le settimane precedenti (finestre mobili di 7 giorni)
    lines.append(f"## Confronto con le {COMPARE_WEEKS} settimane precedenti (finestre di 7 giorni)")
    lines.append("| Finestra | Corse | km | Lungo (km) | Carico | Altre attività | Z1-2 / Z3 / Z4-5 | "
                 "EF facili | Cadenza facili | Contatto facili (ms) |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    for k in range(COMPARE_WEEKS + 1):
        hi = today - timedelta(days=7 * k)
        w = ps.window_stats(session, hi - timedelta(days=6), hi)
        lines.append(_week_row("Questa" if k == 0 else f"−{k} sett.", w))
    lines.append("_EF, cadenza e contatto al suolo: mediana delle sole corse facili, per confronti omogenei._")
    lines.append("")

    lines.append("## Cosa ti chiedo")
    lines.append("1. Com'è andata la settimana rispetto al piano e all'obiettivo? Dai un voto da 1 a 10 e motivalo.")
    lines.append("2. Il recupero (HRV, FC a riposo, sonno) è coerente con il carico? Ci sono segnali da non ignorare?")
    lines.append("3. Distribuzione dell'intensità ed efficienza: sto costruendo bene il motore aerobico?")
    lines.append("4. Come interpretare il piano Garmin Coach della prossima settimana: dove spingere, "
                 "dove ammorbidire, cosa fare se i segnali peggiorano.")
    lines.append("5. UN focus tecnico per la prossima settimana, con esercizi, dosaggio e la metrica da guardare.")
    return "\n".join(lines) + "\n"
