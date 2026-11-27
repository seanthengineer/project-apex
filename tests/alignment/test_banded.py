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
