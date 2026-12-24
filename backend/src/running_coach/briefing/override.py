"""Briefing "seconda opinione" sul Training Override, da incollare nel Claude Project. Minimizzato."""

from __future__ import annotations

from datetime import date
from typing import Any

from running_coach.analytics.override import TYPE_LABELS
from running_coach.briefing.run import _hms, _pace

LEVEL_IT = {"ok": "ok", "watch": "da osservare", "attention": "attenzione", "na": "n/d"}
SIGNAL_IT = {"hrv": "HRV", "rhr": "FC a riposo", "sleep": "Sonno", "load": "Carico"}
ADVICE_IT = {"ok": "pronto per allenarti", "moderate": "allenamento moderato", "recover": "recupero"}


def build_override_briefing(day: date, planned: dict[str, Any], garmin: dict[str, Any] | None,
                            ev: dict[str, Any], ctx: dict[str, Any], goal: dict[str, Any] | None) -> str:
    lines = ["# Briefing Training Override", ""]
    lines.append("_Generato dall'app Running Coach. Dati minimizzati. La valutazione dell'app è deterministica; "
                 "ti chiedo una seconda opinione._")
    lines.append("")
    if goal:
        target_pace = int(goal["target_time_s"] / goal["distance_km"])
        days_left = (date.fromisoformat(goal["date"]) - day).days
        lines.append(f"Obiettivo: {goal['name']} tra {days_left} giorni, target {_hms(goal['target_time_s'])} "
                     f"({_pace(target_pace)}). Piano: Garmin Coach.")
        lines.append("")
    lines.append(f"## Seduta prevista oggi ({day:%d/%m})")
    lines.append(f"- Tipo: {TYPE_LABELS.get(planned['type'], planned['type'])}")
    if planned.get("duration_min"):
        lines.append(f"- Durata: {planned['duration_min']} min")
    if planned.get("reps"):
        lines.append(f"- Ripetute: {planned['reps']} × {planned.get('rep_desc') or '?'}, "
                     f"recupero {planned.get('rec_desc') or '?'}")
    if planned.get("description"):
        lines.append(f"- Descrizione: {planned['description']}")
    if garmin and (garmin.get("readiness") is not None or garmin.get("advice")):
        parts = []
        if garmin.get("readiness") is not None:
            parts.append(f"Training Readiness {garmin['readiness']}")
        if garmin.get("advice"):
            parts.append(f"consiglio: {ADVICE_IT[garmin['advice']]}")
        lines.append(f"- Garmin (inserito a mano): {', '.join(parts)}")
    lines.append("")
    r = ctx["readiness"]
    lines.append("## Segnali di recupero (rispetto alla mia normalità)")
    for k, s in r["signals"].items():
        lines.append(f"- {SIGNAL_IT.get(k, k)} ({LEVEL_IT[s['level']]}): {s['text']}")
    d = ctx.get("diary")
    if d:
        bits = []
        for key, label, scale in (("energy", "energia", "/5"), ("soreness", "indolenzimento", "/10"),
                                  ("pain_level", "dolore", "/10"), ("motivation", "motivazione", "/5"),
                                  ("sleep_quality", "sonno percepito", "/5")):
            if d.get(key) is not None:
                bits.append(f"{label} {d[key]}{scale}")
        if d.get("pain_area"):
            bits.append(f"zona del dolore: {d['pain_area']}")
        if d.get("illness"):
            bits.append("sintomi di malattia")
        lines.append(f"- Diario di oggi: {', '.join(bits) or 'compilato senza valori'}")
    lines.append("")
    lines.append(f"## Valutazione dell'app: {ev['label']}")
    lines.append(f"- {ev['summary']}")
    if ev.get("reasons"):
        lines.append(f"- Motivi: {'; '.join(ev['reasons'])}")
    if ev.get("alternative"):
        lines.append(f"- Alternativa proposta: {ev['alternative_note']}")
        for s in ev["alternative"]:
            lines.append(f"  - {s['step']}: {s['duration']} · {s['target']}")
    lines.append("")
    lines.append("## Cosa ti chiedo")
    lines.append("1. Sei d'accordo con la valutazione? Se no, perché, citando i segnali.")
    lines.append("2. Se cambio la seduta, come recupero lo stimolo perso nei prossimi giorni senza ammassare carico?")
    lines.append("3. Cosa osservare durante la corsa per decidere se fermarmi o continuare.")
    return "\n".join(lines) + "\n"
