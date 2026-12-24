"""Segnali di recupero rispetto alle baseline PERSONALI (HRV, FC a riposo, sonno).

Metodo per l'HRV (Plews, Altini): si confronta la media mobile di 7 giorni con la propria normalità,
cioè la media dei 60 giorni precedenti ± 0,5 deviazioni standard (il "più piccolo cambiamento significativo").
Sono indicatori per orientare l'allenamento, non diagnosi: un segnale rosso dice "riduci o recupera", non "sei malato".
"""

from __future__ import annotations

from datetime import date, timedelta
from statistics import mean, stdev


def _it(value: float, digits: int) -> str:
    """Numero con la virgola decimale, per i testi in italiano."""
    return f"{value:.{digits}f}".replace(".", ",")


BASELINE_DAYS = 60
RHR_BASELINE_DAYS = 30
MIN_BASELINE_VALUES = 14
HRV_SWC_SD = 0.5
RHR_WATCH_BPM = 3
RHR_ATTENTION_BPM = 5
SLEEP_SHORT_H = 6.0  # media delle ultime 3 notti
SLEEP_DEBT_RATIO = 0.85  # ultima notte sotto l'85% del fabbisogno indicato da Garmin


def _window(values: dict[date, float], end: date, days: int) -> list[float]:
    """Valori dei `days` giorni che precedono `end` (escluso)."""
    return [v for d in (end - timedelta(days=k) for k in range(1, days + 1)) if (v := values.get(d)) is not None]


def _rolling7(values: dict[date, float], day: date) -> float | None:
    vals = [v for d in (day - timedelta(days=k) for k in range(7)) if (v := values.get(d)) is not None]
    return mean(vals) if len(vals) >= 4 else None


def hrv_assessment(hrv: dict[date, float], day: date) -> dict:
    avg7 = _rolling7(hrv, day)
    base_vals = _window(hrv, day - timedelta(days=6), BASELINE_DAYS)
    if avg7 is None or len(base_vals) < MIN_BASELINE_VALUES:
        return {"level": "na", "text": "HRV: dati insufficienti per la tua baseline.", "avg7": avg7}
    m, sd = mean(base_vals), stdev(base_vals)
    low, high = m - HRV_SWC_SD * sd, m + HRV_SWC_SD * sd
    res = {"avg7": round(avg7, 1), "baseline": round(m, 1), "low": round(low, 1), "high": round(high, 1),
           "today": hrv.get(day)}
    if avg7 < low:
        res |= {"level": "attention",
                "text": f"HRV media 7 giorni {avg7:.0f} ms sotto la tua normalità ({low:.0f}-{high:.0f} ms)."}
    elif avg7 > high:
        res |= {"level": "ok", "text": f"HRV media 7 giorni {avg7:.0f} ms sopra la tua normalità: buon adattamento "
                                       "(se non è accompagnata da FC a riposo alta)."}
    else:
        res |= {"level": "ok",
                "text": f"HRV media 7 giorni {avg7:.0f} ms nella tua normalità ({low:.0f}-{high:.0f} ms)."}
    return res


def rhr_assessment(rhr: dict[date, float], day: date) -> dict:
    today = rhr.get(day)
    base_vals = _window(rhr, day, RHR_BASELINE_DAYS)
    if today is None or len(base_vals) < MIN_BASELINE_VALUES:
        return {"level": "na", "text": "FC a riposo: dati insufficienti.", "today": today}
    base = mean(base_vals)
    delta = today - base
    res = {"today": today, "baseline": round(base, 1), "delta": round(delta, 1)}
    if delta >= RHR_ATTENTION_BPM:
        return res | {"level": "attention",
                      "text": f"FC a riposo {today:.0f}, {delta:+.0f} bpm sulla tua media di 30 giorni."}
    if delta >= RHR_WATCH_BPM:
        return res | {"level": "watch",
                      "text": f"FC a riposo {today:.0f}, {delta:+.0f} bpm sulla tua media: da tenere d'occhio."}
    return res | {"level": "ok", "text": f"FC a riposo {today:.0f} bpm, nella norma ({delta:+.0f} sulla media)."}


def sleep_assessment(sleep_s: dict[date, float], need_s: dict[date, float], day: date) -> dict:
    last = sleep_s.get(day)
    nights = [v for d in (day - timedelta(days=k) for k in range(3)) if (v := sleep_s.get(d)) is not None]
    if last is None:
        return {"level": "na", "text": "Sonno: dato della notte mancante."}
    avg3 = mean(nights) / 3600
    need = need_s.get(day)
    res = {"last_h": round(last / 3600, 1), "avg3_h": round(avg3, 1),
           "need_h": round(need / 3600, 1) if need else None}
    if avg3 < SLEEP_SHORT_H:
        return res | {"level": "attention", "text": f"Sonno corto: media {_it(avg3, 1)} h nelle ultime 3 notti."}
    if need and last < need * SLEEP_DEBT_RATIO:
        return res | {"level": "watch",
                      "text": f"Ultima notte {_it(last / 3600, 1)} h, sotto il fabbisogno stimato da Garmin "
                              f"({_it(need / 3600, 1)} h)."}
    return res | {"level": "ok",
                  "text": f"Sonno adeguato: {_it(last / 3600, 1)} h stanotte, media 3 notti {_it(avg3, 1)} h."}


def overall(levels: list[str]) -> tuple[str, str]:
    """Sintesi trasparente: conta i segnali, non è un punteggio opaco."""
    attention = levels.count("attention")
    watch = levels.count("watch")
    if attention >= 2:
        return "red", "Più segnali di fatica insieme: oggi priorità al recupero (corsa facile breve o riposo)."
    if attention == 1 or watch >= 2:
        return "yellow", "Un segnale da non ignorare: allenamento sì, ma senza forzare la qualità."
    if all(lv == "na" for lv in levels):
        return "grey", "Dati di recupero insufficienti per un giudizio."
    return "green", "Segnali di recupero nella norma: via libera al piano di oggi."
