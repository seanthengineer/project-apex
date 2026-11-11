"""Penalised least-squares smoother: known-answer tests."""

import numpy as np
import pytest

from apex.alignment.smoothing import penalized_fit


def test_linear_function_is_reproduced_exactly_for_any_penalty():
    # The second-difference penalty is zero on straight lines.
    grid = np.linspace(0.0, 100.0, 101)
    x = np.array([3.3, 17.0, 45.5, 80.2, 99.0])
    y = 2.0 * x - 7.0
    f, _ = penalized_fit(x, y, np.ones_like(x), grid, lam=1e6)
    assert np.allclose(f, 2.0 * grid - 7.0, atol=1e-6)


def test_small_penalty_interpolates_dense_observations():
    grid = np.linspace(0.0, 10.0, 201)
    x = grid.copy()
    y = np.sin(x)
    f, _ = penalized_fit(x, y, np.ones_like(x), grid, lam=1e-9)
    assert np.max(np.abs(f - y)) < 1e-6


def test_weights_pull_fit_toward_trusted_point():
    grid = np.linspace(0.0, 10.0, 51)
    x = np.array([2.0, 5.0, 8.0])
    y = np.array([0.0, 1.0, 0.0])
    w_soft = np.array([1.0, 1.0, 1.0])
    w_hard = np.array([1.0, 1e6, 1.0])
    f_soft, _ = penalized_fit(x, y, w_soft, grid, lam=10.0)
    f_hard, _ = penalized_fit(x, y, w_hard, grid, lam=10.0)
    i = np.argmin(np.abs(grid - 5.0))
    assert abs(f_hard[i] - 1.0) < 1e-3
    assert abs(f_soft[i] - 1.0) > abs(f_hard[i] - 1.0)


def test_periodic_fit_joins_end_to_start():
    grid = np.arange(0.0, 100.0, 1.0)  # period 100, last node 99
    x = np.linspace(0.0, 99.5, 400)
    y = np.cos(2 * np.pi * x / 100.0)
    f, _ = penalized_fit(x, y, np.ones_like(x), grid, lam=1e-3, periodic=True, period=100.0)
    assert np.max(np.abs(f - np.cos(2 * np.pi * grid / 100.0))) < 1e-3


def test_posterior_sd_is_smaller_near_data():
    grid = np.linspace(0.0, 100.0, 101)
    x = np.array([10.0, 11.0, 12.0, 90.0])
    y = np.zeros_like(x)
    w = np.full_like(x, 1.0)
    _, cov = penalized_fit(x, y, w, grid, lam=1.0, return_cov=True)
    sd = np.sqrt(np.diag(cov))
    assert sd[11] < sd[50]


def test_rejects_observations_outside_grid():
    grid = np.linspace(0.0, 1.0, 11)
    with pytest.raises(ValueError):
        penalized_fit(np.array([1.5]), np.array([0.0]), np.array([1.0]), grid, lam=1.0)
