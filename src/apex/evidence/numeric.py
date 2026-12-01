"""Numerical-equivalence verification (supplementary software verification, M08A).

Three levels are kept apart:
  bitwise     identical IEEE-754 doubles (and identical NaN positions)
  ulp         equal within n units in the last place of the larger value
  tolerance   |a - b| <= atol + rtol * max(|a|, |b|)

A tolerance must be justified by an error bound. `forward_error_bound_ms` gives one for the
held-out timing error e = 1000 * (h - t) and its duration form: every operand is a session
time of magnitude at most T seconds, each subtraction of two such doubles is exact to within
u * T (u = 2**-53, unit roundoff), and the factor 1000 converts to ms. With k operations the
absolute error of a computed error value is at most 1000 * k * u * T ms (Higham, Accuracy and
Stability of Numerical Algorithms, 2002, ch. 2 and 3: first-order bound).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

UNIT_ROUNDOFF = 2.0 ** -53


def ulp_distance(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Number of representable doubles between a and b (0 for equal values; NaN where either
    value is not finite)."""
    a = np.asarray(a, np.float64)
    b = np.asarray(b, np.float64)
    ia = a.view(np.int64).astype(object)
    ib = b.view(np.int64).astype(object)
    # map the sign-magnitude bit pattern onto a monotonic integer line
    lo = -(2 ** 63)
    fa = np.where(np.asarray(ia < 0), lo - np.asarray(ia), ia)
    fb = np.where(np.asarray(ib < 0), lo - np.asarray(ib), ib)
    d = np.abs(fa - fb).astype(float)
    d[~(np.isfinite(a) & np.isfinite(b))] = np.nan
    return d


def forward_error_bound_ms(t_max_s: float, operations: int = 4) -> float:
    """Absolute error bound (ms) of e = 1000 * (h - t)-type quantities whose operands are
    session times of magnitude at most t_max_s seconds, with `operations` roundings."""
    return 1e3 * operations * UNIT_ROUNDOFF * float(t_max_s)


@dataclass(frozen=True)
class EquivalenceReport:
    n: int
    bitwise_equal: bool
    differing: int
    max_abs: float
    max_ulps: float
    nonfinite_mismatch: int
    atol: float
    rtol: float
    within_tolerance: bool

    @property
    def verdict(self) -> str:
        if self.bitwise_equal:
            return "bitwise identical"
        if self.within_tolerance and self.nonfinite_mismatch == 0:
            return "numerically equivalent within the justified tolerance"
        return "not equivalent"


def equivalence(a, b, *, atol: float, rtol: float = 0.0) -> EquivalenceReport:
    a = np.asarray(a, np.float64).ravel()
    b = np.asarray(b, np.float64).ravel()
    if a.shape != b.shape:
        raise ValueError("arrays differ in length")
    if len(a) == 0:
        raise ValueError("empty comparison")
    same_nan = np.isnan(a) & np.isnan(b)
    fin = np.isfinite(a) & np.isfinite(b)
    nonfinite_mismatch = int((~fin & ~same_nan & ~(a == b)).sum())
    bit = bool(np.array_equal(a.view(np.int64)[~same_nan], b.view(np.int64)[~same_nan]))
    diff = np.abs(a[fin] - b[fin])
    tol = atol + rtol * np.maximum(np.abs(a[fin]), np.abs(b[fin]))
    u = ulp_distance(a[fin], b[fin])
    return EquivalenceReport(
        n=len(a), bitwise_equal=bit and nonfinite_mismatch == 0,
        differing=int((diff > 0).sum()) + nonfinite_mismatch,
        max_abs=float(diff.max()) if len(diff) else 0.0,
        max_ulps=float(np.nanmax(u)) if len(u) else 0.0,
        nonfinite_mismatch=nonfinite_mismatch, atol=atol, rtol=rtol,
        within_tolerance=bool(np.all(diff <= tol)) and nonfinite_mismatch == 0)
