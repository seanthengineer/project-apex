"""M08 position-integrity screens on synthetic laps (apex.integrity.position)."""

from dataclasses import replace

import numpy as np
import pytest

from apex.alignment.method_e import MethodEConfig
from apex.alignment.session import build_session_reference
from apex.alignment.synthetic import SimOptions, figure_eight_circuit, simulate_lap
from apex.integrity.position import (
    ScreenConfig,
    anchor_deviation,
    apply_screen,
    consensus_support,
    drop_position_samples,
    plant_fault,
    robust_session_reference,
    screen_laps,
    window_drift,
)


@pytest.fixture(scope="module")
def laps():
    ref, kappa = figure_eight_circuit()
    out = []
    for seed in range(8):
        raw, _ = simulate_lap(ref, kappa, SimOptions(speed_offset=-0.3 * seed, lag=0.09,
                                                     t0=1000.0 + 200 * seed), seed=seed)
        out.append(raw)
    return ref, out


def test_clean_laps_are_never_flagged(laps):
    _, raws = laps
    res = screen_laps(raws)
    assert not any(r.flagged for r in res)
    assert all(r.max_drift_m < ScreenConfig().drift_abs_m / 2 for r in res)
    assert np.nanmax(anchor_deviation(raws)) < 10.0


def test_off_circuit_run_is_caught_by_consensus_and_kinematics(laps):
    _, raws = laps
    bad, truth = plant_fault(raws[3], np.random.default_rng(1), "run", 300.0)
    assert truth.sum() == 3
    res = screen_laps(raws[:3] + [bad] + raws[4:])
    assert res[3].flagged_consensus and res[3].flagged_kinematic
    assert not any(r.flagged for i, r in enumerate(res) if i != 3)


def test_timewarp_is_invisible_to_consensus_but_caught_at_the_line(laps):
    """The Hockenheim mechanism: samples on the circuit, displaced in time."""
    _, raws = laps
    bad, truth = plant_fault(raws[2], np.random.default_rng(2), "timewarp", 400.0)
    assert truth.any()
    res = screen_laps(raws[:2] + [bad] + raws[3:])
    assert not res[2].flagged_consensus            # every sample lies on the circuit
    assert res[2].flagged_anchor and res[2].anchor_dev_m > 300
    assert res[2].flagged_kinematic
    assert not any(r.flagged for i, r in enumerate(res) if i != 2)


def test_consensus_and_anchor_checks_need_enough_laps(laps):
    _, raws = laps
    assert all(np.isnan(s).all() for s in consensus_support(raws[:3]))
    assert np.isnan(anchor_deviation(raws[:3])).all()


def test_window_drift_is_unknown_across_a_car_gap(laps):
    _, raws = laps
    r = raws[0]
    a = r.anchors
    keep = ~((r.car_t > a.t_start + 20) & (r.car_t < a.t_start + 22.5))   # 2.5 s car gap
    gapped = replace(r, car_t=r.car_t[keep], speed_ms=r.speed_ms[keep])
    d = window_drift(gapped)
    span = (r.pos_t > a.t_start + 20.2) & (r.pos_t < a.t_start + 26)
    assert np.isnan(d[span]).all()
    # every window that overlaps no car gap above max_car_gap_s is judged
    ct = gapped.car_t + ScreenConfig().lag
    gaps = [(ct[i], ct[i + 1]) for i in np.flatnonzero(np.diff(ct) > 1.0)]
    w = ScreenConfig().window_s
    clear = np.array([all(not (t - w < g1 and t > g0) for g0, g1 in gaps) for t in r.pos_t])
    judged = clear & (r.pos_t > a.t_start + 5) & (r.pos_t < a.t_end)
    assert judged.sum() > 100 and np.isfinite(d[judged]).all()


def test_apply_screen_none_is_the_identity_and_combined_drops_only_faulty_laps(laps):
    _, raws = laps
    bad, _ = plant_fault(raws[5], np.random.default_rng(3), "timewarp", 400.0)
    pool = raws[:5] + [bad] + raws[6:]
    same, kept, res = apply_screen(pool, "none")
    assert same == pool and kept == list(range(len(pool))) and res is None
    out, kept, res = apply_screen(pool, "combined")
    assert kept == [0, 1, 2, 3, 4, 6, 7]
    assert all(o is pool[i] for o, i in zip(out, kept))
    with pytest.raises(ValueError):
        apply_screen(pool, "unknown")


def test_sample_removal_variant_keeps_laps_and_removes_only_unsupported_samples(laps):
    _, raws = laps
    bad, truth = plant_fault(raws[1], np.random.default_rng(4), "spike", 250.0)
    pool = [raws[0], bad] + raws[2:]
    out, kept, _ = apply_screen(pool, "consensus-samples")
    assert kept == list(range(len(pool)))
    assert len(out[1].pos_t) == len(bad.pos_t) - 1
    assert out[0] is pool[0]
    dropped = drop_position_samples(bad, truth)
    assert not np.isin(bad.pos_t[truth], dropped.pos_t).any()


def test_timewarped_calibration_laps_distort_the_reference_and_the_screen_restores_it(laps):
    ref, raws = laps
    cfg = MethodEConfig()
    clean, _ = build_session_reference(raws, cfg)
    pool = list(raws)
    for i in (1, 4):                    # two faulty laps, never the seed lap
        pool[i], _ = plant_fault(raws[i], np.random.default_rng(10 + i), "timewarp", 450.0)
    dist, _ = build_session_reference(pool, cfg)
    kept, _, _ = apply_screen(pool, "combined")
    screened, _ = build_session_reference(kept, cfg)
    assert abs(clean.length - ref.length) < 3.0
    assert abs(dist.length - clean.length) > abs(screened.length - clean.length)
    assert abs(screened.length - clean.length) < 3.0


def test_robust_reference_equals_the_m02_builder_when_nothing_is_trimmed(laps):
    _, raws = laps
    cfg = MethodEConfig()
    a, la = build_session_reference(raws, cfg)
    b, lb, trimmed = robust_session_reference(raws, cfg, max_lateral_m=1e9)
    assert trimmed == 0
    assert np.array_equal(a.xy, b.xy) and (la.s1, la.s2) == (lb.s1, lb.s2)


def test_plant_fault_is_deterministic_and_leaves_the_input_untouched(laps):
    _, raws = laps
    x0 = raws[0].x.copy()
    a, ta = plant_fault(raws[0], np.random.default_rng(7), "drift", 80.0)
    b, tb = plant_fault(raws[0], np.random.default_rng(7), "drift", 80.0)
    assert np.array_equal(a.x, b.x) and np.array_equal(ta, tb)
    assert np.array_equal(raws[0].x, x0)
    with pytest.raises(ValueError):
        plant_fault(raws[0], np.random.default_rng(7), "nonsense", 10.0)
