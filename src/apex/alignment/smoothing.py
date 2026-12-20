"""Penalised weighted least squares on a regular grid (numpy only).

Estimate f on grid nodes g_0..g_{M-1} (spacing h) from scattered observations:

    minimise  sum_i w_i (y_i - (H f)_i)^2  +  lam * integral f''(s)^2 ds

H linearly interpolates f to the observation locations. The integral is discretised
as h * sum_j ((f_{j-1} - 2 f_j + f_{j+1}) / h^2)^2, so lam carries units of
[y^2 / f''^2 / length] and is independent of grid spacing. With w_i = 1 / sigma_i^2
and the penalty read as a Gaussian prior, inv(A) is the posterior covariance of f.

Within `banded_open_fits()` an open fit without covariance is solved by the banded routine
(apex.alignment.banded, equivalence tested there): the same system in O(m) instead of
O(m^3) time and memory. Outside it, which is the default and every published result, the
dense routine below runs unchanged.
"""

from __future__ import annotations

import contextlib
import contextvars

import numpy as np

# Per thread (and task): a fit in another thread is never affected.
_OPEN_BANDED = contextvars.ContextVar("apex_open_fits_banded", default=False)


@contextlib.contextmanager
def banded_open_fits():
    """Solve open fits without covariance by the banded routine within this block."""
    token = _OPEN_BANDED.set(True)
    try:
        yield
    finally:
        _OPEN_BANDED.reset(token)


def _interp_weights(x, grid, periodic, period):
    g0 = grid[0]
    h = grid[1] - grid[0]
    m = len(grid)
    if periodic:
        pos = np.mod(x - g0, period) / h
        i0 = np.floor(pos).astype(int) % m
        frac = pos - np.floor(pos)
        i1 = (i0 + 1) % m
    else:
        if np.any(x < g0 - 1e-9) or np.any(x > grid[-1] + 1e-9):
            raise ValueError("Observation locations must lie within the grid")
        pos = (x - g0) / h
        i0 = np.clip(np.floor(pos).astype(int), 0, m - 2)
        frac = pos - i0
        i1 = i0 + 1
    return i0, i1, frac


def interp_matrix(x, grid, periodic: bool = False, period: float | None = None) -> np.ndarray:
    """Dense (len(x), len(grid)) linear-interpolation matrix."""
    x, grid = np.asarray(x, dtype=float), np.asarray(grid, dtype=float)
    i0, i1, frac = _interp_weights(x, grid, periodic, period)
    H = np.zeros((len(x), len(grid)))
    np.add.at(H, (np.arange(len(x)), i0), 1.0 - frac)
    np.add.at(H, (np.arange(len(x)), i1), frac)
    return H


def second_difference(m: int, periodic: bool = False) -> np.ndarray:
    rows = np.arange(m) if periodic else np.arange(1, m - 1)
    D = np.zeros((len(rows), m))
    D[np.arange(len(rows)), (rows - 1) % m] += 1.0
    D[np.arange(len(rows)), rows] -= 2.0
    D[np.arange(len(rows)), (rows + 1) % m] += 1.0
    return D


def penalized_fit(
    x: np.ndarray,
    y: np.ndarray,
    w: np.ndarray,
    grid: np.ndarray,
    lam: float,
    *,
    periodic: bool = False,
    period: float | None = None,
    return_cov: bool = False,
) -> tuple[np.ndarray, np.ndarray | None]:
    """Return (f on grid, posterior covariance or None)."""
    if not periodic and not return_cov and _OPEN_BANDED.get():
        from apex.alignment.banded import penalized_fit_banded

        return penalized_fit_banded(x, y, w, grid, lam)
    x, y, w, grid = (np.asarray(a, dtype=float) for a in (x, y, w, grid))
    if not (len(x) == len(y) == len(w)):
        raise ValueError("x, y and w must have equal length")
    if len(grid) < 3 or not np.allclose(np.diff(grid), grid[1] - grid[0]):
        raise ValueError("grid must be regular with at least three nodes")
    if np.any(w < 0) or not np.all(np.isfinite(np.concatenate([x, y, w]))):
        raise ValueError("Observations must be finite with non-negative weights")
    if periodic and period is None:
        raise ValueError("period required for periodic fits")

    m = len(grid)
    h = grid[1] - grid[0]
    i0, i1, frac = _interp_weights(x, grid, periodic, period)
    a0, a1 = 1.0 - frac, frac

    A = np.zeros((m, m))
    b = np.zeros(m)
    np.add.at(A, (i0, i0), w * a0 * a0)
    np.add.at(A, (i1, i1), w * a1 * a1)
    np.add.at(A, (i0, i1), w * a0 * a1)
    np.add.at(A, (i1, i0), w * a0 * a1)
    np.add.at(b, i0, w * a0 * y)
    np.add.at(b, i1, w * a1 * y)

    D = second_difference(m, periodic)
    A += (lam / h**3) * (D.T @ D)

    f = np.linalg.solve(A, b)
    cov = np.linalg.inv(A) if return_cov else None
    return f, cov
