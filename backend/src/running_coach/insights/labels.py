"""Etichette in italiano per i valori Garmin e formattazione."""

from __future__ import annotations

TE_LABELS = {
    "RECOVERY": "Recupero",
    "AEROBIC_BASE": "Base aerobica",
    "BASE": "Base aerobica",
    "TEMPO": "Tempo",
    "LACTATE_THRESHOLD": "Soglia",
    "THRESHOLD": "Soglia",
    "VO2MAX": "VO2 max",
    "ANAEROBIC_CAPACITY": "Capacità anaerobica",
    "SPRINT": "Sprint",
    "NO_BENEFIT": "Nessun beneficio",
}

EASY_TE_LABELS = {"RECOVERY", "AEROBIC_BASE", "BASE"}

INTENSITY_LABELS = {
    "WARMUP": "Riscaldamento",
    "COOLDOWN": "Defaticamento",
    "ACTIVE": "Corsa",
    "INTERVAL": "Ripetuta",
    "RECOVERY": "Recupero",
    "REST": "Pausa",
}

FEEL_LABELS = {0: "Molto debole", 25: "Debole", 50: "Normale", 75: "Forte", 100: "Molto forte"}

SPORT_LABELS = {
    "running": "Corsa",
    "treadmill_running": "Tapis roulant",
    "trail_running": "Trail",
    "track_running": "Pista",
    "tennis_v2": "Tennis",
    "tennis": "Tennis",
    "strength_training": "Forza",
    "hiit": "HIIT",
    "resort_skiing": "Sci",
}


def te_label(raw: str | None) -> str | None:
    return TE_LABELS.get(raw or "", raw) if raw else None


def rpe_from_raw(raw: float | None) -> float | None:
    """Garmin salva l'RPE 1-10 moltiplicato per 10 (verificato: tutti multipli di 10, massimo 100)."""
    return raw / 10 if raw is not None else None


def feel_label(raw: float | None) -> str | None:
    return FEEL_LABELS.get(int(raw)) if raw is not None else None


def pace(speed_ms: float | None) -> str | None:
    """Velocità in m/s → passo "m:ss/km"."""
    if not speed_ms or speed_ms <= 0:
        return None
    total = round(1000 / speed_ms)
    return f"{total // 60}:{total % 60:02d}/km"
