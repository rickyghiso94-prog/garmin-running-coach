"""Sezioni tecniche del briefing settimanale: dinamiche di ogni corsa, fatica, lap delle sedute strutturate,
andamento della tecnica a parità di passo e osservazioni calcolate dall'app."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from statistics import median
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from running_coach.analytics import technique as tech
from running_coach.analytics.segments import dynamics_at_speed
from running_coach.analytics.streams import RunStream
from running_coach.briefing.run import LEVEL_TAG, NA, _hms, _signed, _speed_pace, _v
from running_coach.briefing.technique import (
    BASELINE_DAYS,
    BASELINE_MAX_RUNS,
    BASELINE_MIN_RUNS,
    MIN_SECONDS_AT_PACE,
    TECH_KEYS,
    lap_rows,
)
from running_coach.db.models import Activity, ActivityStream
from running_coach.ingest.streams_store import load_stream
from running_coach.insights.labels import EASY_TE_LABELS, te_label

TREND_WINDOWS = 5
TREND_HEADER = ("| Finestra | Corse | Cadenza | Passo (cm) | Contatto (ms) | Bilanciamento (% sx) | Oscillazione (cm) | "
                "Rapporto vert. (%) | Potenza (W) |")


def _day(d: date) -> str:
    return f"{['lun', 'mar', 'mer', 'gio', 'ven', 'sab', 'dom'][d.weekday()]} {d:%d/%m}"


def _pool(session: Session, start: date, end: date) -> list[tuple[Activity, RunStream]]:
    """Corse con serie al secondo nel periodo, decodificate una sola volta (all'aperto e su tapis roulant)."""
    rows = session.execute(
        select(Activity, ActivityStream.data)
        .join(ActivityStream, ActivityStream.activity_id == Activity.id)
        .where(Activity.sport_group == "running",
               Activity.start_time_local >= datetime.combine(start, datetime.min.time()),
               Activity.start_time_local < datetime.combine(end + timedelta(days=1), datetime.min.time()))
        .order_by(Activity.start_time_local)
    ).all()
    return [(a, load_stream(blob)) for a, blob in rows]


def _baseline(pool: list[tuple[Activity, RunStream]], a: Activity, speed: float) -> tuple[dict | None, int]:
    since = a.start_time_local - timedelta(days=BASELINE_DAYS)
    prev = [st for b, st in pool if since <= b.start_time_local < a.start_time_local][-BASELINE_MAX_RUNS:]
    hist: dict[str, list[float]] = {k: [] for k in TECH_KEYS}
    runs = 0
    for st in prev:
        secs, dyn = dynamics_at_speed(st, speed)
        if secs < MIN_SECONDS_AT_PACE:
            continue
        runs += 1
        for k in TECH_KEYS:
            if dyn.get(k) is not None:
                hist[k].append(dyn[k])
    base = {k: (round(median(v), 1) if len(v) >= BASELINE_MIN_RUNS else None) for k, v in hist.items()}
    return (base if any(v is not None for v in base.values()) else None), runs


def _reading(pool, a: Activity, st: RunStream) -> dict[str, Any] | None:
    if not a.avg_speed_ms:
        return None
    secs, today = dynamics_at_speed(st, a.avg_speed_ms)
    if secs < MIN_SECONDS_AT_PACE:
        today = {"cadence_spm": a.avg_cadence_spm, "step_cm": a.avg_stride_cm, "gct_ms": a.avg_gct_ms,
                 "gct_balance_pct": a.avg_gct_balance_pct, "vo_cm": a.avg_vertical_oscillation_cm,
                 "vr_pct": a.avg_vertical_ratio_pct, "power_w": a.avg_power_w}
    if not any(today.get(k) is not None for k in TECH_KEYS):
        return None
    base, runs = _baseline(pool, a, a.avg_speed_ms)
    return {**tech.analyze(today, base, tech.fatigue_drift(st)), "baseline_runs": runs}


def _fat(reading: dict | None, key: str) -> str:
    if not reading or not reading.get("drift"):
        return NA
    if key == "gct_balance_pct":
        return _signed(reading["drift"].get("balance_shift"), "pt")
    return _signed(reading["drift"]["change_pct"].get(key), "%")


def technique_sections(session: Session, start: date, today: date) -> list[str]:
    pool = _pool(session, start - timedelta(days=BASELINE_DAYS + 7 * TREND_WINDOWS), today)
    week = [(a, st) for a, st in pool if start <= a.start_time_local.date() <= today]
    lines: list[str] = []

    # 1. Dinamiche e dati completi di ogni corsa della settimana
    lines.append("## Tecnica e dati completi di ogni corsa")
    lines.append("_Medie della corsa intera. \"Fatica\" = parte finale contro parte iniziale nei tratti allo stesso "
                 "passo (n/d se la corsa è breve o il passo varia troppo)._")
    lines.append("| Giorno | Passo | Passo GAP | Dislivello + | FC media / max | TE aerobico / anaerobico | Cadenza | "
                 "Passo (cm) | Contatto (ms) | Bilanciamento (% sx) | Oscillazione (cm) | Rapporto vert. (%) | "
                 "Potenza (W) | Fatica: contatto / cadenza / rapp. vert. |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    readings: list[tuple[Activity, dict | None]] = []
    for a, st in week:
        r = _reading(pool, a, st)
        readings.append((a, r))
        lines.append(
            f"| {_day(a.start_time_local.date())} | {_speed_pace(a.avg_speed_ms)} | {_speed_pace(a.avg_gap_speed_ms)} | "
            f"{_v(a.elevation_gain_m, 'm')} | {_v(a.avg_hr)} / {_v(a.max_hr)} | "
            f"{_v(a.aerobic_te, '', 1)} / {_v(a.anaerobic_te, '', 1)} | {_v(a.avg_cadence_spm)} | {_v(a.avg_stride_cm)} | "
            f"{_v(a.avg_gct_ms)} | {_v(a.avg_gct_balance_pct, '', 1)} | {_v(a.avg_vertical_oscillation_cm, '', 1)} | "
            f"{_v(a.avg_vertical_ratio_pct, '', 1)} | {_v(a.avg_power_w)} | "
            f"{_fat(r, 'gct_ms')} / {_fat(r, 'cadence_spm')} / {_fat(r, 'vr_pct')} |")
    if not week:
        lines.append("| — | nessuna corsa con dati al secondo |" + " |" * 12)
    lines.append("")

    # 2. Lap delle sedute strutturate (ripetute, progressivi, lavori del piano)
    structured = [(a, st) for a, st in week if a.planned_workout is not None and len(a.laps) > 1]
    if structured:
        lines.append("## Lap delle sedute strutturate")
        for a, st in structured:
            rows = lap_rows(a, st)
            lines.append(f"\n**{_day(a.start_time_local.date())} · {a.planned_workout.name or 'seduta'}**")
            lines.append("| Lap | Segmento | Target | Metri | Tempo | Passo | GAP | FC | Cadenza | Contatto (ms) | "
                         "Bilanc. (% sx) | Rapp. vert. (%) |")
            lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
            for r in rows:
                lines.append(
                    f"| {r['n']} | {r['segment']} | {r['target']} | {_v(r.get('distance_m'))} | {_hms(r.get('duration_s'))} | "
                    f"{_speed_pace(r.get('speed_ms'))} | {_speed_pace(r.get('gap_speed_ms'))} | {_v(r.get('avg_hr'))} | "
                    f"{_v(r.get('cadence_spm'))} | {_v(r.get('gct_ms'))} | {_v(r.get('gct_balance_pct'), '', 1)} | "
                    f"{_v(r.get('vr_pct'), '', 1)} |")
        lines.append("")

    # 3. Andamento della tecnica a parità di passo (5 finestre di 7 giorni)
    easy = [a.avg_speed_ms for a, _ in pool if a.te_label in EASY_TE_LABELS and a.avg_speed_ms
            and a.start_time_local.date() > today - timedelta(days=56)]
    if easy:
        ref = median(easy)
        lines.append(f"## Andamento della tecnica allo stesso passo ({_speed_pace(ref)}, il tuo passo facile tipico)")
        lines.append("_Per ogni finestra: mediana delle corse con almeno 2' a questo passo (±4%). È il modo corretto "
                     "per vedere se la tecnica migliora, perché le dinamiche cambiano con la velocità._")
        lines.append(TREND_HEADER)
        lines.append("|---|---|---|---|---|---|---|---|---|")
        for k in range(TREND_WINDOWS):
            hi = today - timedelta(days=7 * k)
            lo = hi - timedelta(days=6)
            vals: dict[str, list[float]] = {key: [] for key in TECH_KEYS}
            n = 0
            for a, st in pool:
                if not (lo <= a.start_time_local.date() <= hi):
                    continue
                secs, dyn = dynamics_at_speed(st, ref)
                if secs < MIN_SECONDS_AT_PACE:
                    continue
                n += 1
                for key in TECH_KEYS:
                    if dyn.get(key) is not None:
                        vals[key].append(dyn[key])
            med = {key: (median(v) if v else None) for key, v in vals.items()}
            lines.append(f"| {'Questa' if k == 0 else f'−{k} sett.'} | {n} | {_v(med['cadence_spm'])} | "
                         f"{_v(med['step_cm'])} | {_v(med['gct_ms'])} | {_v(med['gct_balance_pct'], '', 1)} | "
                         f"{_v(med['vo_cm'], '', 1)} | {_v(med['vr_pct'], '', 1)} | {_v(med['power_w'])} |")
        lines.append("")

    # 4. Osservazioni calcolate dall'app, corsa per corsa
    notes = [(a, r) for a, r in readings if r and r.get("findings")]
    if notes:
        lines.append("## Osservazioni sulla tecnica (calcolate dall'app)")
        for a, r in notes:
            lines.append(f"\n**{_day(a.start_time_local.date())}** ({te_label(a.te_label) or 'corsa'}, "
                         f"confronto con {r.get('baseline_runs', 0)} corse precedenti allo stesso passo)")
            for f in r["findings"]:
                lines.append(f"- [{LEVEL_TAG.get(f['level'], f['level'])}] {f['text']}")
        lines.append("")
        lines.append("_Come leggere le metriche: il contatto al suolo scende con la velocità e cresce con la fatica "
                     "(appoggio meno reattivo, più carico su tendini e articolazioni); il rapporto verticale è l'indice "
                     "sintetico di economia (più basso è meglio); il bilanciamento oltre ±1,5% o che cambia "
                     "all'improvviso indica un'asimmetria da capire._")
        lines.append("")
    return lines
