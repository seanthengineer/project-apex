"""Opt-in banded solver for OPEN penalised fits (M06 Stage 0c/1b; numpy only, no scipy).

smoothing.penalized_fit assembles a dense m x m system (including a dense D^T D product)
and solves it densely: O(m^3). For an open (non-periodic) grid the system is symmetric
pentadiagonal (linear interpolation couples neighbouring nodes; the second-difference
penalty has bandwidth 2), so it is assembled here directly in band form and solved by an
LDL^T factorisation in O(m).

Scope: open fits without covariance only. Periodic fits (reference building) and fits that
request the posterior covariance fall back to the dense published routine unchanged.
Published results are produced by the dense routine. The banded routine is opt-in: through
`use_banded()` for the M06 scripts, and through `smoothing.banded_open_fits()` (per thread)
for the Trackside website's spatial stages. Its equivalence is tested, not assumed
(tests/alignment/test_banded.py).
"""

from __future__ import annotations

import contextlib

import numpy as np

from apex.alignment import smoothing
from apex.alignment.smoothing import _interp_weights

_dense = smoothing.penalized_fit


def _ldl_solve_penta(d0, d1, d2, b):
    """Solve the symmetric pentadiagonal system with diagonals d0 (m), d1 (m-1), d2 (m-2)."""
    m = len(d0)
    d0, d1, d2, b = (np.asarray(a, dtype=float).tolist() for a in (d0, d1, d2, b))
    Dl, l1l, l2l, zl = [0.0] * m, [0.0] * m, [0.0] * m, [0.0] * m
    for i in range(m):
        a2 = d2[i - 2] / Dl[i - 2] if i >= 2 else 0.0
        a1 = ((d1[i - 1] - a2 * Dl[i - 2] * l1l[i - 1]) / Dl[i - 1]) if i >= 1 else 0.0
        di = d0[i] - (a2 * a2 * Dl[i - 2] if i >= 2 else 0.0) - (a1 * a1 * Dl[i - 1]
                                                                  if i >= 1 else 0.0)
        if not di > 0:
            raise np.linalg.LinAlgError("matrix not positive definite")
        Dl[i], l1l[i], l2l[i] = di, a1, a2
        zl[i] = b[i] - (a1 * zl[i - 1] if i >= 1 else 0.0) - (a2 * zl[i - 2] if i >= 2 else 0.0)
    x = [0.0] * m
    for i in range(m - 1, -1, -1):
        v = zl[i] / Dl[i]
        if i + 1 < m:
            v -= l1l[i + 1] * x[i + 1]
        if i + 2 < m:
            v -= l2l[i + 2] * x[i + 2]
        x[i] = v
    return np.array(x)


def penalized_fit_banded(x, y, w, grid, lam, *, periodic=False, period=None,
                         return_cov=False):
    """Same contract as smoothing.penalized_fit; banded for open fits without covariance."""
    if periodic or return_cov:
        return _dense(x, y, w, grid, lam, periodic=periodic, period=period,
                      return_cov=return_cov)
    x, y, w, grid = (np.asarray(a, dtype=float) for a in (x, y, w, grid))
    if not (len(x) == len(y) == len(w)):
        raise ValueError("x, y and w must have equal length")
    if len(grid) < 3 or not np.allclose(np.diff(grid), grid[1] - grid[0]):
        raise ValueError("grid must be regular with at least three nodes")
    if np.any(w < 0) or not np.all(np.isfinite(np.concatenate([x, y, w]))):
        raise ValueError("Observations must be finite with non-negative weights")
    m = len(grid)
    h = grid[1] - grid[0]
    i0, _, frac = _interp_weights(x, grid, False, None)
    a0, a1 = 1.0 - frac, frac
    d0, d1, d2, b = np.zeros(m), np.zeros(m - 1), np.zeros(m - 2), np.zeros(m)
    np.add.at(d0, i0, w * a0 * a0)
    np.add.at(d0, i0 + 1, w * a1 * a1)
    np.add.at(d1, i0, w * a0 * a1)
    np.add.at(b, i0, w * a0 * y)
    np.add.at(b, i0 + 1, w * a1 * y)
    k = lam / h ** 3
    r = np.arange(1, m - 1)            # second-difference rows: (r-1, r, r+1) = (1, -2, 1)
    np.add.at(d0, r - 1, k * 1.0)
    np.add.at(d0, r, k * 4.0)
    np.add.at(d0, r + 1, k * 1.0)
    np.add.at(d1, r - 1, k * -2.0)
    np.add.at(d1, r, k * -2.0)
    np.add.at(d2, r - 1, k * 1.0)
    return _ldl_solve_penta(d0, d1, d2, b), None


@contextlib.contextmanager
def use_banded():
    """Temporarily route the open penalised fits of Methods C, D and E (dist/time) through
    the banded solver. Reference building (periodic) and covariance requests stay dense."""
    from apex.alignment import baselines, method_e

    saved = (baselines.penalized_fit, method_e.penalized_fit)
    baselines.penalized_fit = penalized_fit_banded
    method_e.penalized_fit = penalized_fit_banded
    try:
        yield
    finally:
        baselines.penalized_fit, method_e.penalized_fit = saved
