"""Synthetic known-answer circuit and lap generator."""

import numpy as np
import pytest

from apex.alignment.synthetic import (
    SimOptions,
    count_self_crossings,
    figure_eight_circuit,
    simulate_lap,
    speed_profile,
)


@pytest.fixture(scope="module")
def circuit():
    return figure_eight_circuit()


def test_circuit_is_a_figure_eight_of_plausible_size(circuit):
    ref, _ = circuit
    assert 4000 < ref.length < 7000
    assert count_self_crossings(ref) >= 1


def test_speed_profile_respects_physical_limits(circuit):
    ref, kappa = circuit
    sig, v = speed_profile(ref, kappa, a_lat=40.0, a_brake=45.0, a_acc=12.0, v_max=90.0)
    assert v.max() <= 90.0 + 1e-9
    assert np.all(v**2 * np.abs(np.interp(sig, ref.s, kappa)) <= 40.0 + 1e-6)
    ds = np.diff(sig)
    assert np.all((v[:-1] ** 2 - v[1:] ** 2) / (2 * ds) <= 45.0 + 1e-6)  # braking limit
    assert v.min() < 30.0  # contains genuinely slow corners


def test_noise_free_lap_truth_is_consistent(circuit):
    ref, kappa = circuit
    raw, truth = simulate_lap(ref, kappa, SimOptions(noise_free=True), seed=0)
    a = raw.anchors
    assert a.t_end - a.t_start == pytest.approx(truth.lap_time, abs=1e-3)
    # noise-free positions lie on the reference
    s, n = ref.project_window(raw.x, raw.y, None, None)
    assert np.max(np.abs(n)) < 0.0711  # 0.1 m per-axis quantisation: <= sqrt(2) * 0.05
    # anchors correspond to the truth times at the timing-line stations
    assert truth.time_at(truth.s1) == pytest.approx(a.t_s1, abs=1e-3)


def test_options_degrade_observations(circuit):
    ref, kappa = circuit
    opts = SimOptions(speed_scale=1.005, lag=0.09, pos_jitter=0.033, outages=((30.0, 31.2),))
    raw, truth = simulate_lap(ref, kappa, opts, seed=3)
    rel = raw.car_t - raw.anchors.t_start
    assert not np.any((rel > 30.0) & (rel < 31.2))
    assert np.max(np.diff(raw.car_t)) > 1.1
