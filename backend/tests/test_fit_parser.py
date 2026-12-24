"""Il lettore FIT si prova su file FIT veri, generati da dati sintetici con il FIT SDK ufficiale."""

import io
import zipfile

import numpy as np
import pytest

from running_coach.ingest.fit_parser import extract_fit_bytes, parse_fit
from running_coach.synthetic import encode_run_fit, steady_run


@pytest.fixture(scope="module")
def run_and_fit():
    run = steady_run(duration_s=1800, speed_ms=3.2, hr_start=140, hr_end=150, altitude=np.full(1800, 120.0))
    return run, encode_run_fit(run, lap_every_s=600)


def test_roundtrip_stream(run_and_fit) -> None:
    run, fit = run_and_fit
    parsed = parse_fit(fit)
    s = parsed.stream
    assert parsed.decode_errors == 0
    assert len(s.t) == 1800
    assert s.t[-1] == pytest.approx(1799)
    assert s.speed == pytest.approx(run.speed, abs=0.001)
    assert s.distance[-1] == pytest.approx(run.distance[-1], abs=0.01)
    assert s.heart_rate[0] == 140 and s.heart_rate[-1] == 150
    assert s.altitude == pytest.approx(120.0, abs=0.2)


def test_units_of_extra_fields(run_and_fit) -> None:
    s = parse_fit(run_and_fit[1]).stream
    assert s.extra["cadence_spm"] == pytest.approx(171.0)  # (85 + 0.5) × 2
    assert s.extra["power_w"] == pytest.approx(250)
    assert s.extra["vertical_oscillation_mm"] == pytest.approx(85.0)
    assert s.extra["gct_ms"] == pytest.approx(240.0)
    assert s.extra["step_length_mm"] == pytest.approx(1050.0)


def test_laps(run_and_fit) -> None:
    laps = parse_fit(run_and_fit[1]).laps
    assert len(laps) == 3
    assert laps[1]["start_offset_s"] == pytest.approx(600)
    assert laps[0]["duration_s"] == pytest.approx(600)
    assert laps[0]["intensity"] == "active"


def test_session_fields(run_and_fit) -> None:
    session = parse_fit(run_and_fit[1]).session
    assert session["sport"] == "running"
    assert session["total_training_effect"] == pytest.approx(3.0)


def test_zip_download_is_unwrapped(run_and_fit) -> None:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("123_ACTIVITY.fit", run_and_fit[1])
    assert extract_fit_bytes(buf.getvalue()) == run_and_fit[1]
