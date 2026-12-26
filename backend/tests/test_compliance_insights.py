from running_coach.analytics.compliance import LapActual, compare_workout, missing_steps
from running_coach.insights.labels import pace, rpe_from_raw
from running_coach.insights.run import RunContext, run_insights

# Workout sintetico: riscaldamento libero, ripetuta 4:00-4:10/km (4.0-4.167 m/s), recupero 6:00-6:40/km, ripeti
STEPS = [
    {"stepIndex": 0, "intensity": "WARMUP", "durationType": "TIME", "durationValue": 600, "targetType": "OPEN"},
    {"stepIndex": 1, "intensity": "INTERVAL", "durationType": "DISTANCE", "durationValue": 1000,
     "targetType": "SPEED", "targetValueLow": 4.0, "targetValueHigh": 4.1667},
    {"stepIndex": 2, "intensity": "RECOVERY", "durationType": "TIME", "durationValue": 120,
     "targetType": "SPEED", "targetValueLow": 2.5, "targetValueHigh": 2.7778},
    {"stepIndex": 3, "durationType": "REPEAT_UNTIL_STEPS_CMPLT", "durationValue": 1, "targetValue": 3},
    {"stepIndex": 4, "intensity": "COOLDOWN", "durationType": "TIME", "durationValue": 600, "targetType": None},
]


def lap(step, speed, hr=150.0, dur=None, dist=None):
    return LapActual(step_index=step, duration_s=dur, distance_m=dist, avg_speed_ms=speed, avg_hr=hr)


def test_compare_statuses_and_repeats() -> None:
    laps = [
        lap(0, 2.8, dur=600),
        lap(1, 4.10, dist=1000),  # in target
        lap(2, 3.2, dur=120),     # recupero troppo veloce: (3.2 − 2.7778)/2.7778 = +15.2%
        lap(1, 3.80, dist=1000),  # lenta: (3.8 − 4.0)/4.0 = −5.0%
        lap(2, 2.6, dur=118),
        lap(1, 4.40, dist=950),   # veloce: (4.4 − 4.1667)/4.1667 = +5.6%
    ]
    rows = compare_workout(STEPS, laps)
    assert [r.status for r in rows] == ["no_target", "in_target", "faster", "slower", "in_target", "faster"]
    assert [r.lap_number for r in rows] == [1, 1, 1, 2, 2, 3]
    assert rows[2].deviation_pct == 15.2
    assert rows[3].deviation_pct == -5.0
    assert rows[5].deviation_pct == 5.6
    assert rows[5].duration_completion == 0.95
    assert missing_steps(STEPS, laps) == [4]


def test_tolerance_two_percent_counts_as_in_target() -> None:
    rows = compare_workout(STEPS, [lap(1, 4.1667 * 1.019)])
    assert rows[0].status == "in_target"


def test_hr_target() -> None:
    steps = [{"stepIndex": 0, "intensity": "ACTIVE", "durationType": "TIME", "durationValue": 1800,
              "targetType": "HEART_RATE", "targetValueLow": 130, "targetValueHigh": 145}]
    assert compare_workout(steps, [lap(0, 3.0, hr=152)])[0].status == "hr_above"


def test_labels() -> None:
    assert pace(1000 / 300) == "5:00/km"
    assert pace(4.0) == "4:10/km"
    assert pace(0) is None
    assert rpe_from_raw(70) == 7


def ctx(**kw) -> RunContext:
    base = dict(te_label=None, aerobic_te=None, rpe_raw=None, decoupling_pct=None, decoupling_reliability=None,
                decoupling_notes=[], analysed_minutes=None, efficiency_factor=None, ef_reliability=None,
                zone_seconds=None, comparisons=[], ef_history=[])
    base.update(kw)
    return RunContext(**base)


def titles(c: RunContext) -> list[str]:
    return [i.title for i in run_insights(c)]


def test_decoupling_insights() -> None:
    assert titles(ctx(decoupling_pct=3.2, decoupling_reliability="alta")) == ["Buona tenuta aerobica"]
    assert titles(ctx(decoupling_pct=7.0)) == ["Deriva cardiaca moderata"]
    assert titles(ctx(decoupling_pct=12.0)) == ["Deriva cardiaca marcata"]


def test_easy_run_too_hard() -> None:
    zones = {"Z0": 0, "Z1": 600, "Z2": 1800, "Z3": 900, "Z4": 300, "Z5": 0, "n/d": 0}  # Z3+ = 1200/3600 = 33%
    assert "Corsa facile non proprio facile" in titles(ctx(te_label="AEROBIC_BASE", zone_seconds=zones))
    assert titles(ctx(te_label="TEMPO", zone_seconds=zones)) == []


def test_easy_run_in_plan_target_is_only_info() -> None:
    zones = {"Z1": 600, "Z2": 1800, "Z3": 1200, "n/d": 0}  # Z3+ = 1200/3600 = 33%
    steps = [{"stepIndex": 0, "intensity": "INTERVAL", "durationType": "TIME", "durationValue": 3000,
              "targetType": "SPEED", "targetValueLow": 2.9, "targetValueHigh": 3.1}]
    in_target = compare_workout(steps, [lap(0, 3.0, dur=3000)])
    found = run_insights(ctx(te_label="AEROBIC_BASE", zone_seconds=zones, comparisons=in_target))
    easy = [i for i in found if i.topic == "intensita"]
    assert [(i.level, i.title) for i in easy] == [("info", "Piano rispettato, ma molto tempo in Z3")]
    too_fast = compare_workout(steps, [lap(0, 3.4, dur=3000)])
    assert "Corsa facile non proprio facile" in titles(
        ctx(te_label="AEROBIC_BASE", zone_seconds=zones, comparisons=too_fast))


def test_efficiency_needs_baseline() -> None:
    assert titles(ctx(efficiency_factor=1.2, ef_reliability="alta", ef_history=[1.1] * 4)) == []
    assert titles(ctx(efficiency_factor=1.2, ef_reliability="alta", ef_history=[1.1] * 6)) == [
        "Più efficiente del solito"
    ]
    assert titles(ctx(efficiency_factor=1.11, ef_reliability="alta", ef_history=[1.1] * 6)) == [
        "Efficienza nella norma"
    ]


def test_rpe_vs_load() -> None:
    assert titles(ctx(rpe_raw=80, aerobic_te=2.4)) == ["Fatica percepita alta per il carico"]
    assert titles(ctx(rpe_raw=80, aerobic_te=4.0)) == []


def test_compliance_insights_order_attention_first() -> None:
    laps = [lap(1, 3.8), lap(2, 3.2), lap(1, 3.7), lap(2, 3.1)]
    found = run_insights(ctx(comparisons=compare_workout(STEPS, laps), decoupling_pct=2.0))
    assert found[0].level == "attention"
    t = [i.title for i in found]
    assert "Parti facili troppo veloci" in t and "Ripetute sotto il ritmo" in t and "Aderenza al programma" in t
