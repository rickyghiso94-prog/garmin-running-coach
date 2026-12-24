"""Training Override: valuta la seduta pianificata di oggi contro recupero, diario e raccomandazione Garmin.

Funzioni pure e deterministiche. Principi (vincoli del progetto):
- non si ignora mai un segnale di recupero: con una raccomandazione Garmin di recupero, o con segnali in rosso,
  una seduta dura non viene mai confermata "come prevista";
- dolore o sintomi di malattia portano sempre a riposo e al consiglio di sentire un professionista;
- l'esito è un'indicazione di buon senso, non una previsione medica.
"""

from __future__ import annotations

from typing import Any

ALGO_VERSION = 1

HARD_TYPES = {"ripetute", "soglia", "medio", "gara"}
LONG_TYPES = {"lungo"}
EASY_TYPES = {"facile", "recupero"}
TYPE_LABELS = {
    "facile": "Corsa facile", "recupero": "Corsa di recupero", "lungo": "Lungo", "medio": "Medio / ritmo maratona",
    "soglia": "Soglia", "ripetute": "Ripetute", "gara": "Gara o test", "riposo": "Riposo",
}

DECISIONS = {
    "as_planned": "Esegui come previsto",
    "reduce": "Esegui in versione ridotta",
    "easy": "Sostituisci con una corsa facile",
    "rest": "Riposo o recupero attivo",
}


def _points(signals: dict[str, str], diary: dict[str, Any] | None, garmin: dict[str, Any] | None) -> tuple[int, list]:
    pts = 0
    reasons: list[str] = []
    names = {"hrv": "HRV", "rhr": "FC a riposo", "sleep": "sonno", "load": "carico"}
    for k, level in signals.items():
        if level == "attention":
            pts += 2
            reasons.append(f"{names.get(k, k)} in attenzione")
        elif level == "watch":
            pts += 1
            reasons.append(f"{names.get(k, k)} da osservare")
    if diary:
        if (e := diary.get("energy")) is not None and e <= 2:
            pts += 1
            reasons.append(f"energia percepita bassa ({e}/5)")
        if (s := diary.get("soreness")) is not None and s >= 6:
            pts += 1
            reasons.append(f"indolenzimento alto ({s}/10)")
        if (p := diary.get("pain_level")) is not None and 1 <= p <= 3:
            pts += 1
            reasons.append(f"dolore lieve ({p}/10{', ' + diary['pain_area'] if diary.get('pain_area') else ''})")
    if garmin:
        score = garmin.get("readiness")
        if score is not None and score < 25:
            pts += 2
            reasons.append(f"Training Readiness Garmin molto bassa ({score})")
        elif score is not None and score < 50:
            pts += 1
            reasons.append(f"Training Readiness Garmin bassa ({score})")
        if garmin.get("advice") == "recover":
            pts += 1
            reasons.append("Garmin consiglia recupero")
    return pts, reasons


def _zone(floors: list[int] | None, z: int) -> str:
    if not floors:
        return f"Z{z}"
    lo = floors[z - 1]
    hi = floors[z] - 1 if z < len(floors) else None
    return f"Z{z} ({lo}–{hi} bpm)" if hi else f"Z{z} (≥{lo} bpm)"


def _easy_steps(minutes: int, floors: list[int] | None) -> list[dict[str, str]]:
    return [
        {"step": "Riscaldamento", "duration": "5 min", "target": _zone(floors, 1)},
        {"step": "Corsa", "duration": f"{max(minutes - 10, 10)} min", "target": _zone(floors, 2)},
        {"step": "Defaticamento", "duration": "5 min", "target": _zone(floors, 1)},
    ]


def _reduced(planned: dict[str, Any], floors: list[int] | None) -> tuple[list[dict[str, str]], str]:
    kind = planned.get("type")
    minutes = int(planned.get("duration_min") or 50)
    reps = planned.get("reps")
    if kind in HARD_TYPES and reps:
        new_reps = max(1, round(reps * 0.7))
        rep = planned.get("rep_desc") or "ripetuta"
        steps = [{"step": "Riscaldamento", "duration": "15 min", "target": _zone(floors, 2)}]
        steps.append({"step": f"Ripeti {new_reps} volte", "duration": rep,
                      "target": "passo previsto, lato più lento dell'intervallo"})
        steps.append({"step": "Recupero tra le ripetute", "duration": planned.get("rec_desc") or "come previsto",
                      "target": _zone(floors, 1)})
        steps.append({"step": "Defaticamento", "duration": "10 min", "target": _zone(floors, 1)})
        return steps, (f"{new_reps} ripetute invece di {reps}, al limite lento del passo previsto. "
                       f"Interrompi se la FC nelle ripetute supera {_zone(floors, 5)}.")
    if kind in HARD_TYPES:
        q = round(minutes * 0.7)
        return ([{"step": "Riscaldamento", "duration": "15 min", "target": _zone(floors, 2)},
                 {"step": "Parte di qualità", "duration": f"circa {max(q - 25, 10)} min (−30%)",
                  "target": "passo previsto, lato più lento"},
                 {"step": "Defaticamento", "duration": "10 min", "target": _zone(floors, 1)}],
                "Parte di qualità ridotta del 30% circa, al limite lento del passo previsto.")
    if kind in LONG_TYPES:
        m = round(minutes * 0.75)
        return _easy_steps(m, floors), f"Lungo accorciato a circa {m} min, tutto in Z2, senza finale veloce."
    m = min(minutes, 40)
    return _easy_steps(m, floors), f"Corsa facile di circa {m} min, rigorosamente in Z1-Z2."


def evaluate(
    planned: dict[str, Any],
    signals: dict[str, str],
    diary: dict[str, Any] | None,
    garmin: dict[str, Any] | None,
    floors: list[int] | None,
) -> dict[str, Any]:
    """`planned`: type, duration_min, reps, rep_desc, rec_desc, description. `signals`: livello per segnale."""
    kind = planned.get("type") or "facile"
    minutes = int(planned.get("duration_min") or 45)

    # 1. Bandiere rosse: decidono da sole.
    if diary and (diary.get("illness") or (diary.get("pain_level") or 0) >= 4):
        why = "sintomi di malattia" if diary.get("illness") else f"dolore {diary['pain_level']}/10"
        return {
            "decision": "rest", "label": DECISIONS["rest"], "points": None,
            "reasons": [why],
            "summary": f"Con {why} oggi non si corre. Se il dolore è acuto, peggiora o dura più di 2-3 giorni, "
                       "o se hai febbre, senti un medico o un fisioterapista prima di riprendere.",
            "alternative": None, "alternative_note": None, "red_flag": True, "algo_version": ALGO_VERSION,
            "disclaimer": "Indicazione di buon senso, non una diagnosi: per dolori o sintomi decide un professionista.",
        }

    pts, reasons = _points(signals, diary, garmin)
    garmin_recovery = bool(garmin and ((garmin.get("readiness") is not None and garmin["readiness"] < 50)
                                       or garmin.get("advice") == "recover"))
    hard = kind in HARD_TYPES
    long_ = kind in LONG_TYPES

    if kind == "riposo":
        decision = "as_planned"
    elif pts >= 6:
        decision = "rest"
    elif pts >= 4:
        decision = "easy" if (hard or long_) else "rest"
    elif pts >= 2:
        decision = "reduce" if (hard or long_) else "as_planned"
    else:
        decision = "as_planned"
    # Mai confermare una seduta dura quando Garmin (o un segnale rosso) chiede recupero.
    if decision == "as_planned" and hard and (garmin_recovery or "attention" in signals.values()):
        decision = "reduce"
        reasons.append("seduta dura con un segnale di recupero: si sceglie la variante prudente")

    alternative, note = None, None
    if decision == "reduce":
        alternative, note = _reduced(planned, floors)
    elif decision == "easy":
        m = min(minutes, 45)
        alternative, note = _easy_steps(m, floors), f"Corsa facile di {m} min in Z1-Z2 al posto della seduta prevista."
    elif decision == "rest":
        alternative = [{"step": "Recupero attivo (facoltativo)", "duration": "20-30 min",
                        "target": "camminata, bici leggera o mobilità; niente corsa intensa"}]
        note = "Riposo oppure 20-30 minuti di attività molto leggera."

    summaries = {
        "as_planned": "I segnali sono coerenti con la seduta prevista: falla come da piano, restando nei target.",
        "reduce": "Qualche segnale chiede prudenza: mantieni lo stimolo ma riduci il volume di qualità.",
        "easy": "Più segnali insieme indicano che oggi la qualità costerebbe più di quanto rende.",
        "rest": "Il recupero è la priorità di oggi: il piano si riprende domani.",
    }
    if decision == "as_planned" and kind == "riposo":
        summaries["as_planned"] = "Giornata di riposo prevista: rispettala."
    return {
        "decision": decision, "label": DECISIONS[decision], "points": pts, "reasons": reasons,
        "summary": summaries[decision], "alternative": alternative, "alternative_note": note,
        "red_flag": False, "algo_version": ALGO_VERSION,
        "disclaimer": "Indicazione di buon senso basata sui tuoi dati, non una previsione medica né una garanzia.",
    }
