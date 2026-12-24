"""Provider DEMO: sei settimane di allenamento SINTETICO per sviluppo, screenshot e prove dell'interfaccia.

Tutti i dati sono inventati. Quando il database demo è in uso l'interfaccia mostra il banner "DATI SINTETICI".
Lo schema settimanale imita una preparazione maratona: martedì ripetute con piano, giovedì corsa facile
con piano, sabato tennis, domenica lungo. Alcune settimane contengono di proposito problemi da far emergere
negli insight (lungo con deriva cardiaca, corsa facile troppo intensa, ripetute sotto ritmo).
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from typing import Any

import numpy as np

from running_coach.analytics.streams import RunStream
from running_coach.synthetic import encode_run_fit, synthetic_wellness

# (durata s, velocità m/s, FC obiettivo, intensità FIT, indice step)
Segment = tuple[int, float, float, str, int | None]


def _build(segments: list[Segment], drift_bpm_per_h: float, seed: int, hilly: bool = True):
    rng = np.random.default_rng(seed)
    speed = np.concatenate([np.full(d, v) for d, v, *_ in segments]) + rng.normal(0, 0.06, sum(s[0] for s in segments))
    target = np.concatenate([np.full(d, h) for d, _, h, *_ in segments])
    n = len(speed)
    t = np.arange(n, dtype=float)
    hr = np.empty(n)
    hr[0] = 95.0
    for i in range(1, n):  # la FC insegue l'obiettivo con un ritardo di circa 25 s
        hr[i] = hr[i - 1] + (target[i] + drift_bpm_per_h * t[i] / 3600 - hr[i - 1]) / 25
    hr += rng.normal(0, 1.2, n)
    distance = np.concatenate(([0.0], np.cumsum(speed[:-1])))
    altitude = 120 + 9 * np.sin(distance / 900) + 4 * np.sin(distance / 230) if hilly else None
    laps, i = [], 0
    for d, _v, _h, intensity, step in segments:
        laps.append((i, i + d - 1, intensity, step))
        i += d
    return RunStream(t=t, distance=distance, speed=speed, heart_rate=hr, altitude=altitude), laps


def _step(idx: int, intensity: str, dtype: str, dval: float, ttype: str | None = None,
          lo: float | None = None, hi: float | None = None) -> dict[str, Any]:
    return {"stepIndex": idx, "intensity": intensity, "durationType": dtype, "durationValue": dval,
            "targetType": ttype, "targetValueLow": lo, "targetValueHigh": hi}


def _intervals(week: int, tired: bool):
    rep_speed = 4.12 + 0.02 * week - (0.12 if tired else 0)
    segs: list[Segment] = [(900, 2.9, 138, "warmup", 0)]
    for _ in range(6):
        rest_speed = 2.75 if week % 2 else 2.55
        segs += [(int(1000 / rep_speed), rep_speed, 168, "active", 1), (120, rest_speed, 146, "rest", 2)]
    segs.append((600, 2.8, 140, "cooldown", 4))
    steps = [
        _step(0, "WARMUP", "TIME", 900, "SPEED", 2.78, 3.03),
        _step(1, "INTERVAL", "DISTANCE", 1000, "SPEED", 4.08, 4.26),
        _step(2, "RECOVERY", "TIME", 120, "SPEED", 2.38, 2.63),
        {"stepIndex": 3, "durationType": "REPEAT_UNTIL_STEPS_CMPLT", "durationValue": 1, "targetValue": 6},
        _step(4, "COOLDOWN", "TIME", 600, "OPEN"),
    ]
    return segs, steps, "6 x 1 km a ritmo soglia", "VO2MAX" if not tired else "LACTATE_THRESHOLD", 0.0


def _easy(week: int, too_hard: bool):
    segs: list[Segment] = [(3000, 3.05 if too_hard else 2.85, 156 if too_hard else 141, "active", 0)]
    steps = [_step(0, "ACTIVE", "TIME", 3000, "SPEED", 2.70, 3.00)]
    return segs, steps, "Corsa facile", "AEROBIC_BASE", 1.5


def _long(week: int, drifting: bool):
    minutes = 85 + 8 * week
    segs: list[Segment] = [(minutes * 60, 2.95, 141, "active", 0)]
    steps = [_step(0, "ACTIVE", "TIME", minutes * 60, "SPEED", 2.82, 3.08)]
    return segs, steps, f"Lungo {minutes} minuti", "AEROBIC_BASE", 9.0 if drifting else 3.0


class DemoProvider:
    name = "demo"

    def __init__(self, weeks: int = 6, today: date | None = None) -> None:
        self._acts: dict[str, dict[str, Any]] = {}
        today = today or date.today()
        self._today = today
        monday = today - timedelta(days=today.weekday() + 7 * weeks)
        aid = 900000
        for w in range(weeks):
            plan = [
                (1, "running", _intervals(w, tired=(w == weeks - 2))),
                (3, "running", _easy(w, too_hard=(w == weeks - 1))),
                (5, "tennis_v2", None),
                (6, "running", _long(w, drifting=(w in (1, weeks - 1)))),
            ]
            for weekday, sport, spec in plan:
                day = monday + timedelta(days=7 * w + weekday)
                if day >= today:
                    continue
                aid += 1
                start = datetime.combine(day, time(7, 15) if sport == "running" else time(18, 30))
                self._add(str(aid), sport, start, spec, seed=aid)

    def _add(self, aid: str, sport: str, start: datetime, spec, seed: int) -> None:
        if spec is None:
            self._acts[aid] = {"summary": {
                "activityId": int(aid), "activityName": "Tennis (sintetico)", "activityType": {"typeKey": sport},
                "startTimeLocal": start.isoformat(sep=" "), "startTimeGMT": start.isoformat(sep=" "),
                "duration": 5400.0, "averageHR": 128.0, "maxHR": 171.0, "activityTrainingLoad": 95.0,
                "aerobicTrainingEffect": 2.6, "trainingEffectLabel": "AEROBIC_BASE"}}
            return
        segs, steps, name, te, drift = spec
        stream, laps = _build(segs, drift, seed)
        fit = encode_run_fit(stream, start=start.replace(tzinfo=UTC), laps=laps, realistic=True)
        dur = float(stream.t[-1] + 1)
        hard = te not in ("AEROBIC_BASE", "RECOVERY")
        self._acts[aid] = {
            "summary": {
                "activityId": int(aid), "activityName": f"{name} (sintetico)", "activityType": {"typeKey": sport},
                "startTimeLocal": start.isoformat(sep=" "), "startTimeGMT": start.isoformat(sep=" "),
                "duration": dur, "movingDuration": dur, "elapsedDuration": dur,
                "distance": float(stream.distance[-1]), "averageSpeed": float(stream.distance[-1] / dur),
                "avgGradeAdjustedSpeed": float(stream.distance[-1] / dur) * 1.01,
                "averageHR": float(np.mean(stream.heart_rate)), "maxHR": float(np.max(stream.heart_rate)),
                "avgPower": float(np.mean(75 * stream.speed + 15)), "averageRunningCadenceInStepsPerMinute": 171.0,
                "avgGroundContactTime": 238.0, "avgVerticalOscillation": 8.6, "avgVerticalRatio": 7.9,
                "avgStrideLength": 104.0, "elevationGain": 60.0 + dur / 120, "elevationLoss": 60.0 + dur / 120,
                "activityTrainingLoad": dur / 60 * (2.4 if hard else 1.3),
                "aerobicTrainingEffect": 3.8 if hard else 2.9 + dur / 36000,
                "anaerobicTrainingEffect": 2.1 if hard else 0.3,
                "trainingEffectLabel": te, "vO2MaxValue": 50.0,
            },
            "fit": fit,
            "detail": {"summaryDTO": {"directWorkoutRpe": 80 if hard else 40, "directWorkoutFeel": 50,
                                      "directWorkoutComplianceScore": 85}},
            "workouts": [{"workoutName": name, "sport": "RUNNING", "workoutPhrase": te, "steps": steps}],
        }

    # ---- DataProvider ----
    def list_activities(self, start: date, end: date) -> list[dict[str, Any]]:
        return [a["summary"] for a in self._acts.values()
                if start <= datetime.fromisoformat(a["summary"]["startTimeLocal"]).date() <= end]

    def download_fit(self, activity_id: str) -> bytes:
        return self._acts[activity_id]["fit"]

    def get_activity_detail(self, activity_id: str) -> dict[str, Any]:
        return self._acts[activity_id].get("detail", {})

    def get_planned_workout(self, activity_id: str) -> Any:
        return self._acts[activity_id].get("workouts", [])

    def get_hr_zones(self) -> list[dict[str, Any]]:
        return [{"sport": "RUNNING", "trainingMethod": "HR_RESERVE", "zone1Floor": 112, "zone2Floor": 131,
                 "zone3Floor": 149, "zone4Floor": 159, "zone5Floor": 170}]

    def get_wellness(self, start: date, end: date) -> dict[str, Any]:
        # Ultimi 3 giorni con segnali di affaticamento, per mostrare gli avvisi della pagina Recupero.
        strained = frozenset(self._today - timedelta(days=k) for k in (1, 2, 3))
        return synthetic_wellness(start, min(end, self._today), strained_days=strained, seed=start.toordinal())

    def close(self) -> None:
        pass
