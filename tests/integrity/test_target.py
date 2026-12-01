"""M08A target-lap integrity diagnostics on synthetic laps (apex.integrity.target)."""

from dataclasses import replace

import numpy as np
import pytest

from apex.alignment.synthetic import SimOptions, figure_eight_circuit, simulate_lap
from apex.integrity.position import plant_fault
from apex.integrity.target import (
    TargetConfig,
    event_displacement,
    feed_lag,
    target_lap_integrity,
    wilson_interval,
)


@pytest.fixture(scope="module")
def laps():
    ref, kappa = figure_eight_circuit()
    out = []
    for seed in range(8):
        raw, _ = simulate_lap(ref, kappa, SimOptions(speed_offset=-0.3 * seed, lag=0.09,
                                                     t0=1000.0 + 200 * seed), seed=seed)
        out.append(raw)
    return out


def shifted(raw, delta):
    """The position stream displaced in time: at time t it reports the place the car reaches
    at t + delta (ahead of the car for delta > 0). Samples stay on the circuit."""
    tt = raw.pos_t + delta
    keep = (tt >= raw.pos_t[0]) & (tt <= raw.pos_t[-1])     # no stall at either end
    return replace(raw, pos_t=raw.pos_t[keep], x=np.interp(tt[keep], raw.pos_t, raw.x),
                   y=np.interp(tt[keep], raw.pos_t, raw.y), z=raw.z[keep])


def test_clean_laps_carry_no_flag_and_no_lag(laps):
    res = target_lap_integrity(laps)
    assert not any(r.flagged for r in res)
    assert not any(r.truth_displaced for r in res)
    assert max(abs(r.feed_lag_s) for r in res) < 0.06
    assert max(r.interior_dev_m for r in res) < 10.0


def test_a_whole_lap_time_shift_is_invisible_to_drift_but_caught_by_lag(laps):
    """A constant time displacement keeps the stream kinematically consistent (no drift), so
    the frozen kinematic screen cannot see it; the feed-lag estimate and the line checks do."""
    bad = shifted(laps[4], 1.5)
    res = target_lap_integrity(laps[:4] + [bad] + laps[5:])
    r = res[4]
    assert abs(r.feed_lag_s - 1.5) < 0.06
    assert r.flag_lag and r.flag_anchor and not r.flag_kinematic and not r.flag_consensus
    assert r.truth_displaced and r.interior_along_m > 0            # ahead of the car
    assert not any(x.flagged for i, x in enumerate(res) if i != 4)


def test_a_late_stream_has_negative_lag_and_negative_along_track_offset(laps):
    bad = shifted(laps[1], -1.0)
    r = target_lap_integrity([laps[0], bad] + laps[2:])[1]
    assert abs(r.feed_lag_s + 1.0) < 0.06
    assert r.interior_along_m < 0


def test_the_hockenheim_pattern_is_a_line_fault_not_an_interior_fault(laps):
    """Ahead at the start line, then stalled until the car catches up: flagged at the line
    and kinematically; the interior lines are unaffected, so the truth is clean there."""
    bad, _ = plant_fault(laps[2], np.random.default_rng(2), "timewarp", 400.0)
    r = target_lap_integrity(laps[:2] + [bad] + laps[3:])[2]
    assert r.flag_anchor and r.flag_kinematic
    assert not r.truth_displaced


def test_line_displacement_is_leave_one_out(laps):
    """With few laps the faulty lap must not pull the median it is compared with."""
    bad = shifted(laps[0], 2.0)
    d_loo, _ = event_displacement([bad] + laps[1:6], "t_s1", min_laps=5)
    assert d_loo[0] > 50 and np.nanmax(d_loo[1:]) < 10
    d_few, _ = event_displacement(laps[:5], "t_s1", min_laps=5)   # 4 others: not judged
    assert np.isnan(d_few).all()


def test_diagnostics_do_not_modify_their_inputs(laps):
    before = [(r.x.copy(), r.y.copy(), r.pos_t.copy()) for r in laps]
    target_lap_integrity(laps)
    for r, (x, y, t) in zip(laps, before):
        assert np.array_equal(r.x, x) and np.array_equal(r.y, y) and np.array_equal(r.pos_t, t)


def test_feed_lag_needs_enough_usable_pairs(laps):
    r = laps[0]
    short = replace(r, pos_t=r.pos_t[:20], x=r.x[:20], y=r.y[:20], z=r.z[:20])
    lag, corr = feed_lag(short, TargetConfig())
    assert np.isnan(lag) and np.isnan(corr)


def test_unavailable_diagnostics_are_unassessed_not_clean(laps):
    """Review cycle 2, finding 11: with too few laps the line and consensus statistics are
    undefined; the lap is then 'not assessed', never an implicit pass."""
    few = target_lap_integrity(laps[:3])
    assert all(not r.assessed for r in few)
    assert all(not r.truth_complete for r in few)
    full = target_lap_integrity(laps)
    assert all(r.assessed and r.truth_complete for r in full)


def test_wilson_interval_reference_values():
    lo, hi = wilson_interval(0, 10)
    assert lo == 0.0 and abs(hi - 0.2775) < 1e-4
    lo, hi = wilson_interval(5, 10)
    assert abs(lo - 0.2366) < 1e-4 and abs(hi - 0.7634) < 1e-4
    assert all(np.isnan(wilson_interval(0, 0)))
