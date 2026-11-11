"""Session reference construction and timing-line station estimation."""

import numpy as np
import pytest

from apex.alignment.method_e import MethodEConfig
from apex.alignment.session import build_session_reference, event_station
from apex.alignment.synthetic import SimOptions, figure_eight_circuit, simulate_lap


@pytest.fixture(scope="module")
def built():
    ref, kappa = figure_eight_circuit()
    laps = []
    for seed in range(6):
        raw, truth = simulate_lap(
            ref, kappa, SimOptions(speed_offset=-0.3 * seed, lag=0.09, speed_scale=1.003,
                                   t0=1000.0 + 200 * seed), seed=seed)
        laps.append(raw)
    sref, lines = build_session_reference(laps, MethodEConfig())
    return ref, truth, laps, sref, lines


def test_reference_length_and_lines_close_to_truth(built):
    ref, truth, laps, sref, lines = built
    assert sref.length == pytest.approx(ref.length, abs=3.0)
    assert lines.length == pytest.approx(sref.length)
    assert lines.s1 == pytest.approx(truth.s1, abs=3.0)
    assert lines.s2 == pytest.approx(truth.s2, abs=3.0)


def test_station_zero_is_the_finish_line(built):
    ref, truth, laps, sref, lines = built
    p0 = sref.point_at(np.array([0.0]))[0]
    assert np.linalg.norm(p0 - ref.point_at(np.array([0.0]))[0]) < 3.0


def test_event_station_of_lap_start_is_near_zero(built):
    ref, truth, laps, sref, lines = built
    s = event_station(laps[0], sref, MethodEConfig(), laps[0].anchors.t_start)
    assert abs((s + sref.length / 2) % sref.length - sref.length / 2) < 3.0


def test_requires_at_least_two_laps(built):
    _, _, laps, _, _ = built
    with pytest.raises(ValueError):
        build_session_reference(laps[:1], MethodEConfig())
