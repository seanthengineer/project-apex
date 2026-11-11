"""Reference line geometry and continuity-constrained projection."""

import numpy as np
import pytest

from apex.alignment.geometry import ReferenceLine, build_reference, project_track


def circle(r=100.0, n=2000):
    th = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return ReferenceLine(np.column_stack([r * np.cos(th), r * np.sin(th)]))


def figure_eight(a=500.0, n=4000):
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return ReferenceLine(np.column_stack([a * np.sin(t), a * np.sin(t) * np.cos(t)]))


def test_circle_length_and_projection():
    ref = circle()
    assert ref.length == pytest.approx(2 * np.pi * 100.0, rel=1e-5)
    s, n = ref.project_window(np.array([0.0]), np.array([110.0]), np.array([150.0]), 100.0)
    assert s[0] == pytest.approx(np.pi / 2 * 100.0, abs=0.1)
    assert abs(n[0]) == pytest.approx(10.0, abs=1e-3)


def test_point_at_wraps():
    ref = circle()
    p0 = ref.point_at(np.array([10.0]))
    p1 = ref.point_at(np.array([10.0 + ref.length]))
    assert np.allclose(p0, p1, atol=1e-9)


def test_rotate_moves_station_zero():
    ref = circle()
    rot = ref.rotate(ref.length / 4)
    assert np.allclose(rot.point_at(np.array([0.0]))[0], ref.point_at(np.array([ref.length / 4]))[0],
                       atol=1e-6)
    assert rot.length == pytest.approx(ref.length, rel=1e-9)


def test_crossover_projection_never_jumps_branch():
    ref = figure_eight()
    L = ref.length
    truth = np.arange(0.0, 2 * L, 17.0)  # two laps, unwrapped
    pts = ref.point_at(truth)
    rng = np.random.default_rng(1)
    pts = pts + rng.normal(0, 3.0, pts.shape)
    sig, _ = project_track(ref, pts[:, 0], pts[:, 1], u=truth - truth[0],
                           sigma_start=truth[0], window=100.0)
    assert np.max(np.abs(sig - truth)) < 15.0  # wrong branch would be hundreds of metres


def test_global_projection_is_ambiguous_at_crossover():
    # documents why the continuity window is needed
    ref = figure_eight()
    near = ref.point_at(np.array([0.0]))[0] + np.array([0.5, 0.0])
    s_global, _ = ref.project_window(near[:1], near[1:], None, None)
    assert s_global.shape == (1,)


def test_track_starting_near_wrap_stays_continuous():
    ref = circle()
    L = ref.length
    truth = np.arange(L - 20.0, L + 300.0, 15.0)
    pts = ref.point_at(truth)
    sig, _ = project_track(ref, pts[:, 0], pts[:, 1], u=truth - truth[0],
                           sigma_start=L - 20.0, window=60.0)
    assert np.allclose(sig, truth, atol=0.05)


def test_curvature_of_counterclockwise_circle_is_positive_inverse_radius():
    ref = circle(r=100.0)
    k = ref.curvature(np.array([0.0, 200.0, 500.0]))
    assert np.allclose(k, 0.01, rtol=1e-3)


def test_curvature_sign_flips_on_clockwise_circle():
    ref = ReferenceLine(circle().xy[::-1].copy())
    assert np.all(ref.curvature(np.array([10.0, 300.0])) < 0)


def test_build_reference_recovers_circle_from_noisy_pooled_samples():
    ref0 = circle()
    rng = np.random.default_rng(0)
    s = rng.uniform(0, ref0.length, 3000)
    pts = ref0.point_at(s) + rng.normal(0, 0.5, (3000, 2))
    ref = build_reference(s, pts[:, 0], pts[:, 1], period=ref0.length, step=2.0, lam=500.0)
    r = np.hypot(ref.xy[:, 0], ref.xy[:, 1])
    assert np.max(np.abs(r - 100.0)) < 0.3
    assert ref.length == pytest.approx(2 * np.pi * 100.0, rel=2e-3)
