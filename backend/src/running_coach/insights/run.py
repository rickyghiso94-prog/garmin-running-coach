"""Insight deterministici per una singola corsa.

Ogni insight dice COSA si osserva, PERCHÉ conta e QUANTO fidarsi. Nessun LLM: solo regole esplicite,
con soglie documentate qui sotto. Un insight non è mai una diagnosi.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from statistics import median
from typing import Any

from running_coach.analytics.compliance import StepComparison
from running_coach.insights.labels import EASY_TE_LABELS, INTENSITY_LABELS, pace, rpe_from_raw

# Soglie (modificarle qui e aggiornare i test)
DECOUPLING_GOOD = 5.0  # % · Friel: sotto il 5% buona tenuta aerobica
DECOUPLING_HIGH = 10.0
EASY_RUN_MAX_Z3PLUS = 0.20  # oltre il 20% del tempo in Z3+ una corsa "facile" non è più facile
EF_BASELINE_MIN_RUNS = 5
EF_MEANINGFUL_CHANGE = 0.03  # ±3%
RPE_HIGH = 7.0
AEROBIC_TE_MODERATE = 3.0
EASY_INTENSITIES = {"WARMUP", "COOLDOWN", "RECOVERY", "REST"}


@dataclass(frozen=True)
class Insight:
    level: str  # positive, attention, info
    title: str
    text: str
    reliability: str  # alta, media, bassa
    topic: str

    def as_dict(self) -> dict[str, str]:
        return asdict(self)


@dataclass(frozen=True)
class RunContext:
    te_label: str | None
    aerobic_te: float | None
    rpe_raw: float | None
    decoupling_pct: float | None
    decoupling_reliability: str | None
    decoupling_notes: list[str]
    analysed_minutes: float | None
    efficiency_factor: float | None
    ef_reliability: str | None
    zone_seconds: dict[str, float] | None
    comparisons: list[StepComparison]
    ef_history: list[float]  # EF di corse simili precedenti (stesso tipo), già filtrate per affidabilità


def _decoupling(ctx: RunContext) -> Insight | None:
    if ctx.decoupling_pct is None:
        return None
    d = ctx.decoupling_pct
    rel = ctx.decoupling_reliability or "media"
    minutes = f" su {ctx.analysed_minutes:.0f} minuti" if ctx.analysed_minutes else ""
    if d < DECOUPLING_GOOD:
        return Insight("positive", "Buona tenuta aerobica",
                       f"Decoupling {d:.1f}%{minutes}: la frequenza cardiaca è rimasta stabile rispetto al passo "
                       f"(soglia di riferimento {DECOUPLING_GOOD:.0f}%).", rel, "decoupling")
    level_text = "marcata" if d >= DECOUPLING_HIGH else "moderata"
    return Insight("attention", f"Deriva cardiaca {level_text}",
                   f"Decoupling {d:.1f}%{minutes}: nella seconda metà la FC è salita più del passo. "
                   "Cause tipiche: resistenza aerobica ancora da costruire su questa durata, caldo, "
                   "disidratazione o fatica accumulata.", rel, "decoupling")


MAIN_INTENSITIES = {"INTERVAL", "ACTIVE"}


def _followed_plan_target(ctx: RunContext) -> bool:
    """True se tutti i tratti principali con target (passo o FC) sono stati corsi nel target del piano."""
    main = [c for c in ctx.comparisons if c.intensity in MAIN_INTENSITIES and c.status != "no_target"
            and c.status != "no_data"]
    return bool(main) and all(c.status == "in_target" for c in main)


def _easy_run_intensity(ctx: RunContext) -> Insight | None:
    if ctx.te_label not in EASY_TE_LABELS or not ctx.zone_seconds:
        return None
    total = sum(v for k, v in ctx.zone_seconds.items() if k != "n/d")
    if total <= 0:
        return None
    hard = sum(ctx.zone_seconds.get(z, 0) for z in ("Z3", "Z4", "Z5")) / total
    if hard <= EASY_RUN_MAX_Z3PLUS:
        return None
    if _followed_plan_target(ctx):
        # Taratura 2026-12-26: sui dati reali l'avviso scattava quasi sempre su corse "Base" di Garmin Coach
        # corse nel target di passo. Se il piano è stato rispettato non è un errore di esecuzione: il dubbio
        # riguarda le zone FC (o il target del piano), non l'atleta.
        return Insight("info", "Piano rispettato, ma molto tempo in Z3",
                       f"Hai corso nel target di Garmin Coach, eppure il {hard:.0%} del tempo risulta in Z3 o sopra. "
                       "Di solito vuol dire che le zone FC in uso sono più basse del tuo reale: controllale in "
                       "Impostazioni con lo stimatore delle zone.", "media", "intensita")
    return Insight("attention", "Corsa facile non proprio facile",
                   f"Il {hard:.0%} del tempo è stato in Z3 o sopra in una corsa classificata come facile. "
                   "Le corse facili servono a costruire la base senza aggiungere fatica: tenerle in Z1-Z2 "
                   "lascia energie per le sedute di qualità.", "alta", "intensita")


def _compliance(ctx: RunContext) -> list[Insight]:
    rows = [c for c in ctx.comparisons if c.status not in ("no_target", "no_data")]
    if not rows:
        return []
    out = []
    ok = sum(c.status == "in_target" for c in rows)
    share = ok / len(rows)
    level = "positive" if share >= 0.8 else "attention" if share < 0.5 else "info"
    out.append(Insight(level, "Aderenza al programma",
                       f"{ok} segmenti su {len(rows)} nel target di Garmin Coach ({share:.0%}).", "alta", "piano"))

    easy_fast = [c for c in rows if c.intensity in EASY_INTENSITIES and c.status == "faster"]
    if easy_fast:
        names = ", ".join(sorted({INTENSITY_LABELS.get(c.intensity or "", c.intensity or "") for c in easy_fast}))
        out.append(Insight("attention", "Parti facili troppo veloci",
                           f"{len(easy_fast)} segmenti di {names.lower()} più veloci del target: "
                           "il recupero tra le ripetute serve a far rendere quelle successive.", "alta", "piano"))
    work = [c for c in rows if c.intensity in ("INTERVAL", "ACTIVE") and c.target_type == "SPEED"]
    slow = [c for c in work if c.status == "slower"]
    fast = [c for c in work if c.status == "faster"]
    if work and len(slow) >= max(2, len(work) // 2):
        out.append(Insight("attention", "Ripetute sotto il ritmo",
                           f"{len(slow)} ripetute su {len(work)} più lente del target. Se la fatica percepita era alta "
                           "può essere un segnale di stanchezza; se era bassa, forse il target è ambizioso.",
                           "media", "piano"))
    elif work and len(fast) >= max(2, len(work) // 2):
        out.append(Insight("info", "Ripetute più veloci del target",
                           f"{len(fast)} ripetute su {len(work)} oltre il range: bene se controllate, "
                           "ma correre sopra il target sposta lo stimolo e aumenta la fatica.", "media", "piano"))
    return out


def _efficiency(ctx: RunContext) -> Insight | None:
    if ctx.efficiency_factor is None or ctx.ef_reliability == "non valutabile":
        return None
    if len(ctx.ef_history) < EF_BASELINE_MIN_RUNS:
        return None
    base = median(ctx.ef_history)
    change = (ctx.efficiency_factor - base) / base
    if abs(change) < EF_MEANINGFUL_CHANGE:
        return Insight("info", "Efficienza nella norma",
                       f"Efficiency Factor in linea con la tua mediana delle ultime {len(ctx.ef_history)} corse "
                       f"simili ({change:+.0%}).", "media", "efficienza")
    better = change > 0
    return Insight("positive" if better else "attention",
                   "Più efficiente del solito" if better else "Meno efficiente del solito",
                   f"Efficiency Factor {change:+.0%} rispetto alla tua mediana delle ultime "
                   f"{len(ctx.ef_history)} corse "
                   "simili: " + ("più velocità a parità di battiti." if better else
                                 "meno velocità a parità di battiti. Caldo, percorso o stanchezza possono influire."),
                   "media", "efficienza")


def _rpe_vs_load(ctx: RunContext) -> Insight | None:
    rpe = rpe_from_raw(ctx.rpe_raw)
    if rpe is None or ctx.aerobic_te is None:
        return None
    if rpe >= RPE_HIGH and ctx.aerobic_te < AEROBIC_TE_MODERATE:
        return Insight("attention", "Fatica percepita alta per il carico",
                       f"Hai indicato RPE {rpe:.0f}/10 per una seduta con Training Effect aerobico "
                       f"{ctx.aerobic_te:.1f}. Se succede più volte di fila può indicare fatica accumulata: "
                       "da guardare insieme a sonno e HRV.", "media", "fatica")
    return None


def run_insights(ctx: RunContext) -> list[Insight]:
    candidates: list[Insight | None] = [
        _decoupling(ctx), _easy_run_intensity(ctx), _efficiency(ctx), _rpe_vs_load(ctx)
    ]
    found = [i for i in candidates if i is not None] + _compliance(ctx)
    order = {"attention": 0, "positive": 1, "info": 2}
    return sorted(found, key=lambda i: order.get(i.level, 3))


def describe_target(c: StepComparison) -> str:
    if c.target_type == "SPEED" and c.target_low and c.target_high:
        slow, fast = min(c.target_low, c.target_high), max(c.target_low, c.target_high)
        return f"{pace(slow)} – {pace(fast)}"
    if c.target_type == "HEART_RATE" and c.target_low and c.target_high:
        return f"{c.target_low:.0f}–{c.target_high:.0f} bpm"
    return "libero"


def comparison_rows(comparisons: list[StepComparison]) -> list[dict[str, Any]]:
    return [
        {
            "step_index": c.step_index,
            "lap_number": c.lap_number,
            "segment": INTENSITY_LABELS.get(c.intensity or "", c.intensity or "—"),
            "target": describe_target(c),
            "target_type": c.target_type,
            "target_low": c.target_low,
            "target_high": c.target_high,
            "actual_speed_ms": c.actual_speed_ms,
            "actual_pace": pace(c.actual_speed_ms),
            "actual_hr": round(c.actual_hr) if c.actual_hr else None,
            "status": c.status,
            "deviation_pct": c.deviation_pct,
            "duration_completion": c.duration_completion,
        }
        for c in comparisons
    ]
