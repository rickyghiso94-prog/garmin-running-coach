"""Lettura delle dinamiche di corsa: fasce di riferimento, confronto con lo storico, effetto della fatica.

Funzioni pure. Tre lenti, dalla più debole alla più forte:
1. **Fasce Garmin** (percentili di una popolazione di runner): orientano, ma dipendono molto dal passo e dalla statura.
2. **Confronto con te stesso allo stesso passo**: è il dato che conta per capire se la tecnica migliora.
3. **Deriva con la fatica** dentro la corsa (inizio contro fine, a passo simile): mostra dove la forma "cede".
"""

from __future__ import annotations

from typing import Any

import numpy as np

from running_coach.analytics.segments import dynamics, gap_speed
from running_coach.analytics.streams import RunStream, moving_mask, sample_durations, weighted_mean

ALGO_VERSION = 1

# Fasce colore di Garmin (dal più al meno efficiente). Fonte: manuale Forerunner, "Running Dynamics".
BAND_LABELS = ["top 5% dei runner", "sopra la media", "nella media", "sotto la media", "ultimo 5%"]
BANDS: dict[str, tuple[list[float], bool]] = {
    # metrica: (soglie, True se "più alto è meglio")
    "cadence_spm": ([183, 174, 164, 153], True),
    "gct_ms": ([218, 249, 278, 309], False),
    "vo_cm": ([6.4, 8.1, 9.8, 11.6], False),
    "vr_pct": ([6.1, 7.5, 8.7, 10.2], False),
}

METRICS: dict[str, dict[str, Any]] = {
    "cadence_spm": {
        "name": "Cadenza", "unit": "passi/min", "digits": 0, "better": "higher",
        "what": "Passi al minuto. Cresce con la velocità.",
        "why": "Una cadenza un po' più alta, a parità di passo, accorcia la falcata davanti al corpo: meno frenata e "
               "meno carico su ginocchio e anca. Si alza gradualmente (+3-5% alla volta), non a forza.",
    },
    "step_cm": {
        "name": "Lunghezza del passo", "unit": "cm", "digits": 0, "better": None,
        "what": "Distanza tra un appoggio e l'altro. Velocità = cadenza × passo.",
        "why": "Si allunga con la spinta, non allungando la gamba in avanti. Se cala nel finale a parità di cadenza, "
               "la spinta sta calando per fatica.",
    },
    "gct_ms": {
        "name": "Tempo di contatto al suolo", "unit": "ms", "digits": 0, "better": "lower",
        "what": "Quanto resta a terra il piede a ogni passo. Scende quando vai più veloce.",
        "why": "A parità di passo, un contatto più breve indica un appoggio più reattivo: la caviglia e il tendine "
               "d'Achille restituiscono energia elastica invece di dissiparla. Se cresce nel finale, i muscoli "
               "stanno perdendo rigidità per fatica e l'impatto si scarica di più su articolazioni e tendini. "
               "Migliora con esercizi di reattività (skip, saltelli, andature) e forza del polpaccio.",
    },
    "gct_balance_pct": {
        "name": "Bilanciamento del contatto", "unit": "% sinistra", "digits": 1, "better": "balanced",
        "what": "Quota del tempo di contatto sul piede sinistro (50% = simmetrico).",
        "why": "Uno scarto stabile entro ±1% è normale. Oltre ±1,5-2%, o se cambia all'improvviso, può indicare una "
               "differenza di forza o mobilità tra le gambe, o che stai proteggendo un lato. Se compare insieme a un "
               "dolore, va fatto vedere da un fisioterapista.",
    },
    "vo_cm": {
        "name": "Oscillazione verticale", "unit": "cm", "digits": 1, "better": "lower",
        "what": "Quanto sale e scende il busto a ogni passo.",
        "why": "Energia spesa per andare in su invece che in avanti; ogni ricaduta è anche un impatto. Valori alti "
               "vanno letti insieme al passo: conta di più il rapporto verticale.",
    },
    "vr_pct": {
        "name": "Rapporto verticale", "unit": "%", "digits": 1, "better": "lower",
        "what": "Oscillazione verticale divisa per la lunghezza del passo.",
        "why": "È il miglior indice sintetico di economia: quanta energia va in verticale per ogni metro in avanti. "
               "Più basso è meglio. Cala con forza, reattività e una cadenza adeguata.",
    },
    "power_w": {
        "name": "Potenza", "unit": "W", "digits": 0, "better": None,
        "what": "Potenza di corsa stimata dall'orologio.",
        "why": "Utile per confrontare sedute nello stesso terreno: se a parità di passo serve più potenza, "
               "l'economia è peggiorata.",
    },
}

# Soglie per dire che un cambiamento "conta" (oltre il rumore di misura).
CHANGE = {"cadence_spm": 2.0, "step_cm": 3.0, "gct_ms": 3.0, "vo_cm": 4.0, "vr_pct": 4.0, "power_w": 4.0}  # in %
BALANCE_WATCH = 1.5  # punti percentuali di scostamento da 50
BALANCE_SHIFT = 1.0  # variazione inizio/fine in punti
MIN_DRIFT_MOVING_S = 30 * 60
MIN_PART_S = 5 * 60  # almeno 5' allo stesso passo in ciascuna delle due parti
SPEED_COMPARABLE = 0.05


def band(metric: str, value: float | None) -> dict[str, Any] | None:
    if value is None or metric not in BANDS:
        return None
    thresholds, higher_better = BANDS[metric]
    idx = len(thresholds)
    for i, t in enumerate(thresholds):
        if (higher_better and value > t) or (not higher_better and value < t):
            idx = i
            break
    return {"index": idx, "label": BAND_LABELS[idx]}


def _pct(new: float | None, old: float | None) -> float | None:
    if new is None or old is None or old == 0:
        return None
    return round((new - old) / old * 100, 1)


def fatigue_drift(st: RunStream) -> dict[str, Any] | None:
    """Stessa velocità (GAP entro ±6% della mediana), prima metà utile contro ultimo terzo della corsa.

    Confrontare solo i tratti allo stesso passo esclude riscaldamento, finali veloci, ripetute e defaticamento:
    la differenza che resta è l'effetto della fatica sulla tecnica.
    """
    w = sample_durations(st.t)
    moving = moving_mask(st.speed)
    t_moving = np.cumsum(np.where(moving, w, 0.0))
    total = float(t_moving[-1]) if len(t_moving) else 0.0
    if total < MIN_DRIFT_MOVING_S:
        return None
    gap = gap_speed(st)
    ref = float(np.nanmedian(gap[moving]))
    same_pace = moving & (np.abs(np.nan_to_num(gap) - ref) <= ref * 0.06)
    early = same_pace & (t_moving >= 0.15 * total) & (t_moving < 0.5 * total)
    late = same_pace & (t_moving >= 0.67 * total) & (t_moving < 0.98 * total)
    if w[early].sum() < MIN_PART_S or w[late].sum() < MIN_PART_S:
        return None

    def part(mask: np.ndarray) -> dict[str, Any]:
        hr = st.heart_rate[mask]
        return {
            "speed_ms": float(weighted_mean(gap[mask], w[mask])),
            "hr": None if np.all(np.isnan(hr)) else float(weighted_mean(hr, w[mask])),
            **dynamics(st, mask, w),
        }

    a, b = part(early), part(late)
    speed_change = (b["speed_ms"] - a["speed_ms"]) / a["speed_ms"] if a["speed_ms"] else 0.0
    changes = {k: _pct(b.get(k), a.get(k)) for k in METRICS if k != "gct_balance_pct"}
    bal = None
    if a.get("gct_balance_pct") is not None and b.get("gct_balance_pct") is not None:
        bal = round(b["gct_balance_pct"] - a["gct_balance_pct"], 1)
    return {"early": a, "late": b, "speed_change_pct": round(speed_change * 100, 1),
            "comparable": abs(speed_change) <= SPEED_COMPARABLE, "change_pct": changes, "balance_shift": bal,
            "hr_change": None if a["hr"] is None or b["hr"] is None else round(b["hr"] - a["hr"])}


def _fmt(v: float, digits: int) -> str:
    return (f"{v:.{digits}f}" if digits else f"{round(v)}").replace(".", ",")


def findings(today: dict[str, Any], baseline: dict[str, Any] | None, drift: dict[str, Any] | None) -> list[dict]:
    """Osservazioni in italiano, ciascuna con livello: ok, watch (da lavorare), attention (da non ignorare), info."""
    out: list[dict] = []

    def add(metric: str, level: str, text: str) -> None:
        out.append({"metric": metric, "level": level, "text": text})

    # 1. Confronto con te stesso allo stesso passo
    if baseline:
        for k, info in METRICS.items():
            if k == "gct_balance_pct" or k not in CHANGE:
                continue
            d = _pct(today.get(k), baseline.get(k))
            if d is None or abs(d) < CHANGE[k]:
                continue
            better = info["better"]
            improved = (better == "higher" and d > 0) or (better == "lower" and d < 0)
            if better is None:
                add(k, "info", f"{info['name']} {_fmt(d, 1)}% rispetto alle tue corse allo stesso passo.")
            else:
                add(k, "ok" if improved else "watch",
                    f"{info['name']} {'migliore' if improved else 'peggiore'} del tuo solito allo stesso passo "
                    f"({_fmt(today[k], info['digits'])} contro {_fmt(baseline[k], info['digits'])} {info['unit']}, "
                    f"{'+' if d > 0 else ''}{_fmt(d, 1)}%).")

    # 2. Simmetria
    bal = today.get("gct_balance_pct")
    if bal is not None and abs(bal - 50) >= BALANCE_WATCH:
        side = "sinistro" if bal > 50 else "destro"
        level = "attention" if abs(bal - 50) >= 2.5 else "watch"
        add("gct_balance_pct", level,
            f"Bilanciamento {_fmt(bal, 1)}% / {_fmt(100 - bal, 1)}%: resti più a lungo a terra sul piede {side}. "
            "Se è nuovo o accompagnato da un fastidio, segnalalo.")
    if baseline and bal is not None and baseline.get("gct_balance_pct") is not None:
        shift = bal - baseline["gct_balance_pct"]
        if abs(shift) >= BALANCE_SHIFT:
            add("gct_balance_pct", "watch", f"Il bilanciamento si è spostato di {_fmt(abs(shift), 1)} punti verso il "
                f"piede {'sinistro' if shift > 0 else 'destro'} rispetto al tuo solito.")

    # 3. Fatica dentro la corsa
    if drift:
        c = drift["change_pct"]
        prefix = "Nella parte finale, allo stesso passo dell'inizio," if drift["comparable"] else \
            "Nella parte finale (passo un po' diverso, confronto meno pulito)"
        broke = []
        if (c.get("gct_ms") or 0) >= CHANGE["gct_ms"]:
            broke.append(f"il contatto al suolo cresce del {_fmt(c['gct_ms'], 1)}%")
        if (c.get("cadence_spm") or 0) <= -CHANGE["cadence_spm"]:
            broke.append(f"la cadenza cala del {_fmt(-c['cadence_spm'], 1)}%")
        if (c.get("vr_pct") or 0) >= CHANGE["vr_pct"]:
            broke.append(f"il rapporto verticale sale del {_fmt(c['vr_pct'], 1)}%")
        if (c.get("step_cm") or 0) <= -CHANGE["step_cm"] and drift["speed_change_pct"] <= 0:
            broke.append(f"il passo si accorcia del {_fmt(-c['step_cm'], 1)}%")
        if drift.get("balance_shift") is not None and abs(drift["balance_shift"]) >= BALANCE_SHIFT:
            broke.append(f"il bilanciamento si sposta di {_fmt(abs(drift['balance_shift']), 1)} punti")
        if broke:
            add("fatigue", "watch", f"{prefix} {', '.join(broke)}: la forma cede con la fatica. È qui che la "
                "tecnica costa di più (economia e carico su tendini e articolazioni).")
        elif drift["comparable"]:
            add("fatigue", "ok", "Tecnica stabile dall'inizio alla fine: nessun cedimento evidente con la fatica.")

    # 4. Fasce di riferimento (orientative)
    for k in BANDS:
        b = band(k, today.get(k))
        if b and b["index"] >= 3:
            add(k, "info", f"{METRICS[k]['name']} {_fmt(today[k], METRICS[k]['digits'])} {METRICS[k]['unit']}: "
                f"{b['label']} secondo le fasce Garmin (dipendono molto dal passo: conta di più il confronto con te).")
    return out


def analyze(today: dict[str, Any], baseline: dict[str, Any] | None, drift: dict[str, Any] | None) -> dict[str, Any]:
    metrics = []
    for k, info in METRICS.items():
        v = today.get(k)
        if v is None:
            continue
        base = baseline.get(k) if baseline else None
        metrics.append({
            "key": k, "name": info["name"], "unit": info["unit"], "digits": info["digits"], "value": v,
            "band": band(k, v),
            "baseline": base, "vs_baseline_pct": _pct(v, base) if k != "gct_balance_pct" else None,
            "fatigue_pct": (drift["change_pct"].get(k) if drift and k != "gct_balance_pct" else
                            (drift.get("balance_shift") if drift else None)),
            "better": info["better"], "what": info["what"], "why": info["why"],
        })
    return {"metrics": metrics, "drift": drift, "findings": findings(today, baseline, drift),
            "algo_version": ALGO_VERSION}


# Fasce di ritmo per il trend delle dinamiche, come quota della velocità di gara (passo maratona obiettivo, GAP).
PACE_BANDS: list[tuple[str, str, float, float]] = [
    ("lento", "Lento (oltre il 12% più lento del passo gara)", 0.0, 0.88),
    ("medio", "Medio (4-12% più lento del passo gara)", 0.88, 0.96),
    ("gara", "Passo gara (±4%)", 0.96, 1.04),
    ("veloce", "Veloce (soglia e ripetute)", 1.04, 9.0),
]
BAND_KEYS = ("cadence_spm", "gct_ms", "vr_pct")
MIN_BAND_RUN_S = 3 * 60  # meno di 3' in una fascia: la corsa non conta per quella fascia


def pace_band_dynamics(st: RunStream, race_speed_ms: float) -> dict[str, dict[str, Any]]:
    """Per ogni fascia di ritmo (GAP rispetto al passo gara): secondi in movimento e dinamiche medie.

    Le fasce con meno di MIN_BAND_RUN_S secondi sono escluse.
    """
    if race_speed_ms <= 0 or not any(st.extra.get(k) is not None for k in
                                     ("cadence_spm", "gct_ms", "vertical_ratio_pct")):
        return {}
    w = sample_durations(st.t)
    ratio = np.nan_to_num(gap_speed(st), nan=0.0) / race_speed_ms
    moving = moving_mask(st.speed)
    out: dict[str, dict[str, Any]] = {}
    for key, _label, lo, hi in PACE_BANDS:
        mask = moving & (ratio >= lo) & (ratio < hi)
        seconds = float(w[mask].sum())
        if seconds < MIN_BAND_RUN_S:
            continue
        dyn = dynamics(st, mask, w)
        out[key] = {"seconds": seconds, **{k: dyn.get(k) for k in BAND_KEYS}}
    return out


def combine_band_runs(runs: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Media pesata sul tempo delle dinamiche di più corse nella stessa fascia (una settimana)."""
    if not runs:
        return None
    total = sum(r["seconds"] for r in runs)
    out: dict[str, Any] = {"minutes": round(total / 60), "runs": len(runs)}
    for k in BAND_KEYS:
        vals = [(r[k], r["seconds"]) for r in runs if r.get(k) is not None]
        wsum = sum(s for _, s in vals)
        out[k] = None if not wsum else round(sum(v * s for v, s in vals) / wsum, 1 if k == "vr_pct" else 0)
    return out
