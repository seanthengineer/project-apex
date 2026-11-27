"""M06 scoring rules and candidates on synthetic laps with known truth."""

from dataclasses import replace

import numpy as np
import pytest

from apex.alignment.baselines import method_d
from apex.alignment.method_e import LineStations, MethodEConfig
from apex.alignment.synthetic import SimOptions, figure_eight_circuit, simulate_lap
from apex.validation.heldout import (
    CrossingError,
    anchor_list,
    c_trajectory,
    candidates_from_c,
    crossing_time,
    crossings,
    masked_anchors,
)

CFG = MethodEConfig()


@pytest.fixture(scope="module")
def lap():
    ref, kappa = figure_eight_circuit()
    raw, truth = simulate_lap(ref, kappa, SimOptions(noise_free=True), seed=1)
    lines = LineStations(s1=truth.s1, s2=truth.s2, length=truth.length)
    return ref, raw, truth, lines


def test_crossing_time_interpolates_linear_segment():
    t = np.array([0.0, 1.0, 2.0, 3.0, 4.0])
    s = np.array([0.0, 10.0, 20.0, 30.0, 40.0])
    assert crossing_time(t, s, 25.0, lo=15.0, hi=35.0) == pytest.approx(2.5)


@pytest.mark.parametrize("s", [
    np.array([0.0, 10.0, 22.0, 21.0, 30.0, 40.0]),   # non-monotone inside the window
    np.array([0.0, 10.0, 20.0, 30.0]),               # window not covered on the right
])
def test_crossing_time_rejects_violations(s):
    t = np.arange(len(s), dtype=float)
    with pytest.raises(CrossingError):
        crossing_time(t, s, 25.0, lo=15.0, hi=35.0)


def test_crossing_rule_ignores_non_monotonicity_far_from_lines():
    s = np.array([0.0, 5.0, 4.0, 100.0, 200.0, 300.0, 400.0, 390.0, 500.0])
    t = np.arange(len(s), dtype=float)
    lines = LineStations(s1=150.0, s2=250.0, length=500.0)
    h1, h2 = crossings(t, s, lines, margin=40.0)
    assert (h1, h2) == pytest.approx((3.5, 4.5))


def test_masked_anchors_hide_interior_events():
    a = masked_anchors(1.0, 9.0, 4.0, 6.0, "sf")
    assert np.isnan(a.t_s1) and np.isnan(a.t_s2) and (a.t_start, a.t_end) == (1.0, 9.0)
    assert np.isnan(masked_anchors(1.0, 9.0, 4.0, 6.0, "s1w").t_s1)
    assert masked_anchors(1.0, 9.0, 4.0, 6.0, "s1w").t_s2 == 6.0


def test_d_candidate_equals_published_method_d(lap):
    ref, raw, truth, lines = lap
    raw3 = replace(raw, anchors=raw.anchors.withhold("s1"))
    t, s = c_trajectory(raw3, ref, CFG)
    cand, _ = candidates_from_c(t, s, anchor_list(raw3.anchors, lines), CFG)
    d = method_d(raw3, ref, lines, CFG)
    np.testing.assert_array_equal(cand["D"][0], d.t)
    np.testing.assert_allclose(cand["D"][1], d.sigma, rtol=0, atol=1e-9)


@pytest.mark.parametrize("a", [0.03, -0.05])
def test_k1a_recovers_and_removes_an_injected_position_lag(lap, a):
    """C built on positions that run `a` s late: tau_hat ~ +a; K1a removes the shift;
    durations of K0 and K1a are identical (a pure translation cancels)."""
    ref, raw, truth, lines = lap
    late = replace(raw, pos_t=raw.pos_t + a)
    t, s = c_trajectory(late, ref, CFG)
    anc = anchor_list(masked_anchors(raw.anchors.t_start, raw.anchors.t_end, np.nan, np.nan,
                                     "sf"), lines)
    cand, est = candidates_from_c(t, s, anc, CFG)
    assert est["tau"] == pytest.approx(a, abs=0.006)
    t1, t2 = truth.time_at(lines.s1), truth.time_at(lines.s2)
    k0 = crossings(*cand["K0"], lines)
    k1 = crossings(*cand["K1a"], lines)
    assert k0[0] - t1 == pytest.approx(a, abs=0.008)
    assert abs(k1[0] - t1) < 0.006 and abs(k1[1] - t2) < 0.006
    assert (k1[1] - k1[0]) == pytest.approx(k0[1] - k0[0], abs=1e-9)


def test_k1b_recovers_a_constant_station_offset(lap):
    ref, raw, truth, lines = lap
    t, s = c_trajectory(raw, ref, CFG)
    anc = anchor_list(raw.anchors, lines)
    _, e0 = candidates_from_c(t, s, anc, CFG)
    _, e1 = candidates_from_c(t, s - 1.5, anc, CFG)
    assert e1["b"] - e0["b"] == pytest.approx(1.5, abs=1e-9)


def test_crossing_accepts_sample_exactly_at_window_edges():
    s = np.array([15.0, 20.0, 30.0, 35.0])
    t = np.arange(len(s), dtype=float)
    assert crossing_time(t, s, 25.0, lo=15.0, hi=35.0) == pytest.approx(1.5)


def test_crossing_accepts_bracket_spanning_whole_window():
    s = np.array([0.0, 10.0, 50.0, 60.0])
    t = np.arange(len(s), dtype=float)
    assert crossing_time(t, s, 25.0, lo=15.0, hi=35.0) == pytest.approx(1.375)


def test_crossing_rejects_second_crossing_elsewhere():
    s = np.array([0.0, 10.0, 30.0, 40.0, 5.0, 60.0])   # leaves and jumps across s again
    t = np.arange(len(s), dtype=float)
    with pytest.raises(CrossingError):
        crossing_time(t, s, 25.0, lo=15.0, hi=35.0)


def test_k1c_failure_does_not_fail_other_candidates(lap):
    ref, raw, truth, lines = lap
    t, s = c_trajectory(raw, ref, CFG)
    # anchors at the very edges of the C time range: a large translation makes K1c (and K1a's
    # translated anchors) fall outside, but K0, K1b and D must still be produced
    anc = [(float(t[0]), 0.0), (float(t[-1]), float(s[-1] - s[0]) + 300.0)]
    cand, est, fails = candidates_from_c(t, s, anc, CFG, return_failures=True)
    assert {"K0", "K1b", "D"} <= set(cand)
    assert "K1c" in fails


def test_k0_survives_when_anchors_fall_outside_the_trajectory(lap):
    ref, raw, truth, lines = lap
    t, s = c_trajectory(raw, ref, CFG)
    anc = [(float(t[0]) - 5.0, 0.0), (float(t[-1]) + 5.0, lines.length)]
    cand, est, fails = candidates_from_c(t, s, anc, CFG, return_failures=True)
    assert set(cand) == {"K0"} and {"K1a", "K1b", "K1c", "D"} <= set(fails)


def test_crossing_rejects_non_finite_trajectory():
    s = np.array([0.0, 10.0, np.nan, 40.0])
    with pytest.raises(CrossingError):
        crossing_time(np.arange(4.0), s, 25.0, lo=15.0, hi=35.0)
