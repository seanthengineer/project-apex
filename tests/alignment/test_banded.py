"""The opt-in banded solver must reproduce the dense published routine (M06 Stage 0c)."""

import numpy as np
import pytest

from apex.alignment import baselines, method_e
from apex.alignment.banded import penalized_fit_banded, use_banded
from apex.alignment.method_e import LineStations, MethodEConfig, fit_method_e
from apex.alignment.smoothing import penalized_fit
from apex.alignment.synthetic import SimOptions, figure_eight_circuit, simulate_lap


@pytest.mark.parametrize("lam,step,span", [
    (1e-3, 0.05, 60.0), (0.01, 0.05, 100.0),        # C: time grid (s), lam_pos
    (1e3, 0.05, 100.0),                              # E-time
    (1e6, 5.0, 5000.0), (1e7, 5.0, 6000.0),          # E-dist: distance grid (m), lam_c
])
def test_banded_equals_dense_open_fit(lam, step, span):
    """Configurations as used by Methods C and E (pathologically conditioned combinations,
    e.g. lam_c on a 0.05 grid, are not used by any method and are not tested)."""
    rng = np.random.default_rng(3)
    grid = np.arange(0.0, span, step)
    x = np.sort(rng.uniform(0, grid[-1], 400))
    y = np.cumsum(rng.normal(50, 5, 400)) + rng.normal(0, 1, 400)
    w = rng.uniform(0.05, 1.0, 400)
    f_d, _ = penalized_fit(x, y, w, grid, lam)
    f_b, _ = penalized_fit_banded(x, y, w, grid, lam)
    np.testing.assert_allclose(f_b, f_d, rtol=0, atol=1e-6 * max(1.0, np.abs(f_d).max()))


def test_periodic_and_covariance_requests_fall_back_to_dense():
    grid = np.arange(100) * 1.0
    x = np.linspace(0, 99, 250)
    y = np.sin(x / 10)
    w = np.ones_like(x)
    a = penalized_fit(x, y, w, grid, 5.0, periodic=True, period=100.0)
    b = penalized_fit_banded(x, y, w, grid, 5.0, periodic=True, period=100.0)
    np.testing.assert_array_equal(a[0], b[0])
    c = penalized_fit_banded(x, y, w, grid, 5.0, return_cov=True)
    assert c[1] is not None


def test_methods_c_d_e_unchanged_under_banded_and_context_restores():
    ref, kappa = figure_eight_circuit()
    raw, truth = simulate_lap(ref, kappa, SimOptions(), seed=4)
    lines = LineStations(truth.s1, truth.s2, truth.length)
    cfg = MethodEConfig(compute_cov=False)
    fns = {"C": lambda: baselines.method_c(raw, ref, lines, cfg),
           "D": lambda: baselines.method_d(raw, ref, lines, cfg),
           "E-dist": lambda: fit_method_e(raw, ref, lines, cfg)}
    dense = {k: f() for k, f in fns.items()}
    with use_banded():
        band = {k: f() for k, f in fns.items()}
    for k in fns:
        np.testing.assert_array_equal(band[k].t, dense[k].t)
        np.testing.assert_allclose(band[k].sigma, dense[k].sigma, rtol=0, atol=1e-6)
        t1 = dense[k].time_at(np.array([lines.s1, lines.s2]))
        t2 = band[k].time_at(np.array([lines.s1, lines.s2]))
        assert np.max(np.abs(t1 - t2)) < 1e-6          # < 1 microsecond
    assert baselines.penalized_fit is penalized_fit and method_e.penalized_fit is penalized_fit


# ------------------------------------------- banded open fits within an explicit context


def _open_problem(seed=5):
    rng = np.random.default_rng(seed)
    grid = np.arange(0.0, 90.0, 0.05)                  # a lap on the Method C time grid
    x = np.sort(rng.uniform(0, grid[-1], 900))
    y = np.cumsum(rng.normal(60, 4, 900))
    w = rng.uniform(0.05, 1.0, 900)
    return x, y, w, grid


def test_open_fits_are_dense_by_default_and_banded_only_in_the_context():
    x, y, w, grid = _open_problem()
    from apex.alignment import smoothing

    dense, _ = smoothing.penalized_fit(x, y, w, grid, 1e-3)
    with smoothing.banded_open_fits():
        inside, _ = smoothing.penalized_fit(x, y, w, grid, 1e-3)
    after, _ = smoothing.penalized_fit(x, y, w, grid, 1e-3)
    np.testing.assert_array_equal(inside, penalized_fit_banded(x, y, w, grid, 1e-3)[0])
    np.testing.assert_array_equal(after, dense)                 # restored
    np.testing.assert_allclose(inside, dense, rtol=0, atol=1e-6 * np.abs(dense).max())


def test_periodic_and_covariance_fits_stay_dense_in_the_context():
    from apex.alignment import smoothing

    grid = np.arange(100) * 1.0
    x = np.linspace(0, 99, 250)
    y = np.sin(x / 10)
    w = np.ones_like(x)
    periodic = smoothing.penalized_fit(x, y, w, grid, 5.0, periodic=True, period=100.0)
    cov = smoothing.penalized_fit(x, y, w, grid, 5.0, return_cov=True)
    with smoothing.banded_open_fits():
        p2 = smoothing.penalized_fit(x, y, w, grid, 5.0, periodic=True, period=100.0)
        c2 = smoothing.penalized_fit(x, y, w, grid, 5.0, return_cov=True)
    np.testing.assert_array_equal(p2[0], periodic[0])
    np.testing.assert_array_equal(c2[0], cov[0])
    np.testing.assert_array_equal(c2[1], cov[1])


def test_the_context_is_per_thread_and_restored_after_an_error():
    import threading

    from apex.alignment import smoothing

    x, y, w, grid = _open_problem(6)
    dense, _ = smoothing.penalized_fit(x, y, w, grid, 1e-3)
    seen = {}

    def other():
        seen["f"] = smoothing.penalized_fit(x, y, w, grid, 1e-3)[0]
    with smoothing.banded_open_fits():
        thread = threading.Thread(target=other)
        thread.start()
        thread.join()
    np.testing.assert_array_equal(seen["f"], dense)             # another thread: dense
    with pytest.raises(RuntimeError):
        with smoothing.banded_open_fits():
            raise RuntimeError("stage failed")
    np.testing.assert_array_equal(smoothing.penalized_fit(x, y, w, grid, 1e-3)[0], dense)


def test_method_c_in_the_context_matches_the_dense_method():
    from apex.alignment import smoothing

    ref, kappa = figure_eight_circuit()
    raw, truth = simulate_lap(ref, kappa, SimOptions(), seed=7)
    lines = LineStations(truth.s1, truth.s2, truth.length)
    cfg = MethodEConfig(compute_cov=False)
    dense = baselines.method_c(raw, ref, lines, cfg)
    with smoothing.banded_open_fits():
        band = baselines.method_c(raw, ref, lines, cfg)
    with use_banded():
        opted = baselines.method_c(raw, ref, lines, cfg)
    np.testing.assert_array_equal(band.sigma, opted.sigma)      # the same solver as M06
    np.testing.assert_allclose(band.sigma, dense.sigma, rtol=0, atol=1e-6)
