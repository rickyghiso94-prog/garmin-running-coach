"""Carico di allenamento: acuto (ATL), cronico (CTL), forma (TSB) e rapporto acuto/cronico.

Modello impulso-risposta di Banister nella forma esponenziale usata da TrainingPeaks:
    CTL_t = CTL_{t-1} + (carico_t − CTL_{t-1}) / 42      ATL_t = ATL_{t-1} + (carico_t − ATL_{t-1}) / 7
    forma (TSB) del giorno t = CTL_{t-1} − ATL_{t-1}     (com'eri arrivato a quel giorno)
Il carico di partenza è il Training Load di Garmin (EPOC) di ogni attività, corsa e altri sport insieme:
la scala è diversa dal TSS, quindi contano i rapporti e le tendenze, non i valori assoluti.
"""

from __future__ import annotations

from datetime import date, timedelta


def _it(value: float, digits: int) -> str:
    """Numero con la virgola decimale, per i testi in italiano."""
    return f"{value:.{digits}f}".replace(".", ",")


CTL_DAYS = 42
ATL_DAYS = 7
MIN_HISTORY_DAYS = 42  # prima di 6 settimane di storico il CTL è sottostimato

# Rapporto acuto/cronico (ATL/CTL): soglie di prudenza comunemente usate, NON una previsione d'infortunio validata.
ACWR_HIGH = 1.5
ACWR_WATCH = 1.3
# Forma molto negativa rispetto al carico cronico: fatica accumulata.
TSB_DEEP_RATIO = -0.3


def daily_load_series(loads: dict[date, float], start: date, end: date) -> list[tuple[date, float]]:
    """Serie continua giorno per giorno (0 nei giorni senza attività)."""
    out = []
    d = start
    while d <= end:
        out.append((d, float(loads.get(d, 0.0))))
        d += timedelta(days=1)
    return out


def fitness_fatigue(series: list[tuple[date, float]]) -> list[dict]:
    """Per ogni giorno: carico, ATL, CTL (dopo l'allenamento del giorno), forma TSB (prima), ACWR."""
    atl = ctl = 0.0
    out = []
    for i, (d, load) in enumerate(series):
        tsb = ctl - atl
        atl += (load - atl) / ATL_DAYS
        ctl += (load - ctl) / CTL_DAYS
        out.append({
            "day": d, "load": round(load, 1), "atl": round(atl, 1), "ctl": round(ctl, 1), "tsb": round(tsb, 1),
            "acwr": round(atl / ctl, 2) if ctl > 1 else None,
            "reliable": i + 1 >= MIN_HISTORY_DAYS,
        })
    return out


def load_status(point: dict) -> tuple[str, str]:
    """Livello (ok, watch, attention) e spiegazione del carico per un giorno."""
    acwr, ctl, tsb = point.get("acwr"), point.get("ctl") or 0, point.get("tsb") or 0
    if acwr is None:
        return "ok", "Storico di carico insufficiente per un giudizio."
    if acwr >= ACWR_HIGH:
        return "attention", (f"Carico dell'ultima settimana molto sopra la tua media "
                             f"(rapporto acuto/cronico {_it(acwr, 2)}).")
    if ctl > 0 and tsb / ctl <= TSB_DEEP_RATIO:
        return "attention", f"Fatica accumulata alta: forma {tsb:.0f} con carico cronico {ctl:.0f}."
    if acwr >= ACWR_WATCH:
        return "watch", f"Carico in aumento rapido (rapporto acuto/cronico {_it(acwr, 2)})."
    return "ok", f"Carico in linea con quello abituale (rapporto acuto/cronico {_it(acwr, 2)})."
