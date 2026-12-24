"""Test delle formule su dati sintetici con risultati ricavati a mano."""

import numpy as np
import pytest

from running_coach.analytics.aerobic import aerobic_decoupling, efficiency_factor
from running_coach.analytics.gap import grade_adjusted_speed, grade_from_altitude, minetti_cost
from running_coach.analytics.result import Reliability
from running_coach.analytics.streams import RunStream, sample_durations
from running_coach.analytics.zones import time_in_hr_zones
from running_coach.synthetic import interval_run, steady_run

# ---------- GAP / Minetti ----------


def test_minetti_flat_cost_is_3_6() -> None:
    assert minetti_cost(0.0) == pytest.approx(3.6)


def test_minetti_10_percent_by_hand() -> None:
    # 155.4·0.1⁵ − 30.4·0.1⁴ − 43.3·0.1³ + 46.3·0.1² + 19.5·0.1 + 3.6 = 5.968214
    assert minetti_cost(0.10) == pytest.approx(5.968214, abs=1e-6)


def test_minetti_grade_is_clipped_at_45_percent() -> None:
    assert minetti_cost(0.9) == pytest.approx(minetti_cost(0.45))


def test_gap_equals_speed_on_flat_and_is_higher_uphill() -> None:
    speed = np.array([3.0, 3.0])
    assert grade_adjusted_speed(speed, np.array([0.0, 0.0])) == pytest.approx([3.0, 3.0])
    assert grade_adjusted_speed(speed, np.array([0.05, 0.05]))[0] > 3.0


def test_grade_from_constant_5_percent_climb() -> None:
    distance = np.arange(0, 1000, 3.0)
    altitude = 100 + 0.05 * distance
    grade = grade_from_altitude(distance, altitude)
    assert grade[50:-50] == pytest.approx(0.05, abs=1e-9)


def test_grade_is_zero_without_distance_progress() -> None:
    distance = np.zeros(10)
    altitude = np.linspace(0, 10, 10)
    assert np.all(grade_from_altitude(distance, altitude) == 0)


# ---------- Streams ----------


def test_sample_durations_cap_pauses() -> None:
    # La pausa di 98 s viene ridotta alla mediana (1 s).
    assert sample_durations(np.array([0, 1, 2, 100, 101.0])).tolist() == [1, 1, 1, 1, 1]


def test_runstream_rejects_mismatched_lengths() -> None:
    with pytest.raises(ValueError):
        RunStream(t=np.arange(3.0), distance=np.zeros(2), speed=np.zeros(3), heart_rate=np.zeros(3))


# ---------- Decoupling ----------


def test_decoupling_is_zero_with_constant_hr() -> None:
    result = aerobic_decoupling(steady_run(duration_s=3600, hr_start=145, hr_end=145))
    assert result.value == pytest.approx(0.0, abs=1e-9)


def test_decoupling_matches_hand_calculation() -> None:
    # Velocità costante. FC 140 fino a t=600, poi rampa lineare fino a 154 a t=3599.
    # Analisi su t=600…3599 (3000 s): metà 1 = t 600…2099, metà 2 = t 2100…3599.
    # FC media metà 1 = 140 + 14·749.5/2999 = 143.49883; metà 2 = 140 + 14·2249.5/2999 = 150.50117.
    # Decoupling = (1 − 143.49883/150.50117)·100 = 4.6527%
    run = steady_run(duration_s=3600, hr_start=140, hr_end=154, hr_ramp_start_s=600)
    result = aerobic_decoupling(run)
    assert result.value == pytest.approx(4.65, abs=0.01)
    assert result.details["analysed_minutes"] == pytest.approx(50.0)


def test_decoupling_reliability_is_medium_without_altitude() -> None:
    result = aerobic_decoupling(steady_run(duration_s=3600))
    assert result.reliability == Reliability.MEDIUM
    assert any("Altitudine" in n for n in result.notes)


def test_decoupling_high_reliability_with_flat_altitude() -> None:
    result = aerobic_decoupling(steady_run(duration_s=3600, altitude=np.full(3600, 120.0)))
    assert result.reliability == Reliability.HIGH


def test_decoupling_not_assessable_for_short_run() -> None:
    result = aerobic_decoupling(steady_run(duration_s=1800))
    assert result.reliability == Reliability.NOT_ASSESSABLE
    assert result.value is None


def test_decoupling_not_assessable_for_intervals() -> None:
    result = aerobic_decoupling(interval_run())
    assert result.reliability == Reliability.NOT_ASSESSABLE
    assert "non costante" in result.notes[0]


def test_decoupling_robust_to_noise() -> None:
    run = steady_run(duration_s=3600, hr_start=140, hr_end=154, hr_ramp_start_s=600, noise=0.05, seed=7)
    assert aerobic_decoupling(run).value == pytest.approx(4.65, abs=0.3)


def test_decoupling_not_assessable_when_hr_mostly_missing() -> None:
    run = steady_run(duration_s=3600)
    hr = run.heart_rate.copy()
    hr[::2] = np.nan  # metà dei campioni senza FC
    broken = RunStream(t=run.t, distance=run.distance, speed=run.speed, heart_rate=hr)
    assert aerobic_decoupling(broken).reliability == Reliability.NOT_ASSESSABLE


# ---------- Efficiency Factor ----------


def test_efficiency_factor_by_hand() -> None:
    # 3 m/s = 180 m/min; 180 / 150 bpm = 1.2
    result = efficiency_factor(steady_run(duration_s=1800, speed_ms=3.0, hr_start=150, hr_end=150))
    assert result.value == pytest.approx(1.2)


# ---------- Zone FC ----------


def test_time_in_zones_by_hand() -> None:
    t = np.arange(6.0)
    hr = np.array([100, 130, 150, 165, 180, np.nan])
    zones = time_in_hr_zones(t, hr, [110, 130, 145, 160, 175])
    assert zones == {"Z0": 1, "Z1": 0, "Z2": 1, "Z3": 1, "Z4": 1, "Z5": 1, "n/d": 1}


def test_time_in_zones_rejects_bad_floors() -> None:
    with pytest.raises(ValueError):
        time_in_hr_zones(np.arange(3.0), np.array([1, 2, 3.0]), [150, 140, 160, 170, 180])
