"""M06 held-out scoring: candidate registrations and crossing-time rules (proposal §5, §6.1, §10.1).

Units: seconds on the session clock, metres on the fold reference (finish line = 0).
Everything here is a RECONSTRUCTION; nothing is a measurement between timing lines.

Anchor masks (which official events a fit may use):
  "sf"   start and finish only (primary metric: S1->S2 duration)
  "s1w"  start, S2, finish   (S1 withheld; secondary point error, M02b design)
  "s2w"  start, S1, finish   (S2 withheld)
  "all"  all four (anchor canary only)

Candidates on the C trajectory s_C(t) (§5): with retained anchors k at official times t_k and
stations sigma_k, m_k = sigma_k - s_C(t_k), q_k = ds_C/dt at t_k, w_k = 1/(s_g^2+(q_k s_tau)^2)
  K0   C unchanged
  K1a  tau = sum(w m q)/sum(w q^2); C translated exactly in time by -tau (t -> t - tau)
  K1b  b = sum(w m)/sum(w); C stations shifted by +b
  K1c  K1a, then D's linear-in-time station correction through its residual mismatches
  D    C plus the linear-in-time interpolation of m_k (identical to baselines.method_d)
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np

from apex.alignment.baselines import _smoothed_projection, method_a, method_b
from apex.alignment.method_e import LineStations, MethodEConfig, fit_method_e
from apex.alignment.types import RawLap, TimingAnchors

MASKS = ("sf", "s1w", "s2w", "all")


class CrossingError(ValueError):
    """The reconstructed station history violates R-cross near a scored line."""


def masked_anchors(t_start: float, t_end: float, t_s1: float, t_s2: float,
                   mask: str) -> TimingAnchors:
    nan = float("nan")
    if mask == "sf":
        return TimingAnchors(t_start, nan, nan, t_end)
    if mask == "s1w":
        return TimingAnchors(t_start, nan, t_s2, t_end)
    if mask == "s2w":
        return TimingAnchors(t_start, t_s1, nan, t_end)
    if mask == "all":
        return TimingAnchors(t_start, t_s1, t_s2, t_end)
    raise ValueError(f"unknown mask {mask!r}")


def with_anchors(raw: RawLap, anchors: TimingAnchors) -> RawLap:
    return replace(raw, anchors=anchors)


def anchor_list(anchors: TimingAnchors, lines: LineStations):
    """[(t_k, sigma_k)] of the retained (finite) official events."""
    pairs = [(anchors.t_start, 0.0), (anchors.t_s1, lines.s1), (anchors.t_s2, lines.s2),
             (anchors.t_end, lines.length)]
    return [(float(t), float(s)) for t, s in pairs if np.isfinite(t)]


# ---------------------------------------------------------------- crossing rule (R-cross)

def crossing_time(t: np.ndarray, sigma: np.ndarray, s: float, *, lo: float, hi: float) -> float:
    """R-cross: the RAW station array must be strictly increasing over [lo, hi] (which must
    contain s): exactly one upward crossing of s and no downward crossing anywhere, the
    contiguous run of samples around that crossing covers [lo, hi] and increases strictly,
    and no other sample lies inside [lo, hi]. The crossing is the linear interpolation of
    (sigma, t) at the bracketing pair. Any other case raises CrossingError."""
    t, sigma = np.asarray(t, float), np.asarray(sigma, float)
    if not (np.all(np.isfinite(t)) and np.all(np.isfinite(sigma))):
        raise CrossingError("non-finite trajectory")
    if not lo <= s <= hi:
        raise ValueError("scored station outside the window")
    up = np.flatnonzero((sigma[:-1] <= s) & (sigma[1:] > s))
    down = np.flatnonzero((sigma[:-1] > s) & (sigma[1:] <= s))
    if len(up) != 1 or len(down):
        raise CrossingError("no unique upward crossing of the line")
    k = int(up[0])
    i0 = k
    while i0 > 0 and sigma[i0] > lo:
        i0 -= 1
    i1 = k + 1
    while i1 < len(sigma) - 1 and sigma[i1] < hi:
        i1 += 1
    if sigma[i0] > lo or sigma[i1] < hi:
        raise CrossingError("scoring window not covered on both sides")
    if np.any(np.diff(sigma[i0:i1 + 1]) <= 0):
        raise CrossingError("raw station array not strictly increasing near the line")
    outside = np.r_[sigma[:i0], sigma[i1 + 1:]]
    if np.any((outside >= lo) & (outside <= hi)):
        raise CrossingError("trajectory leaves and re-enters the scoring window")
    f = (s - sigma[k]) / (sigma[k + 1] - sigma[k])
    return float(t[k] + f * (t[k + 1] - t[k]))


def crossings(t, sigma, lines: LineStations, margin: float = 50.0):
    """(t_S1, t_S2) under R-cross over [sigma_S1 - margin, sigma_S2 + margin]."""
    lo, hi = lines.s1 - margin, lines.s2 + margin
    return (crossing_time(t, sigma, lines.s1, lo=lo, hi=hi),
            crossing_time(t, sigma, lines.s2, lo=lo, hi=hi))


# ---------------------------------------------------------------- candidates

def c_trajectory(raw: RawLap, ref, cfg: MethodEConfig):
    """Method C (time grid, unwrapped stations). Independent of the anchor mask except that
    the start time seeds the projection (baselines._smoothed_projection)."""
    return _smoothed_projection(raw, ref, cfg)


def _rate(t, s):
    return np.gradient(s, t)


def _anchor_values(t, s, anc):
    ta = np.array([a for a, _ in anc])
    sa = np.array([b for _, b in anc])
    if ta.min() < t[0] or ta.max() > t[-1]:
        raise CrossingError("retained anchor outside the reconstructed time range")
    return ta, sa, np.interp(ta, t, s), np.interp(ta, t, _rate(t, s))


def shift_estimates(t, s, anc, cfg: MethodEConfig) -> dict:
    """tau_hat (s), b_hat (m) and the per-anchor mismatches m_k, rates q_k, weights w_k."""
    ta, sa, sc, q = _anchor_values(t, s, anc)
    m = sa - sc
    w = 1.0 / (cfg.s_g ** 2 + (q * cfg.s_tau) ** 2)
    tau = float(np.sum(w * m * q) / np.sum(w * q * q))
    b = float(np.sum(w * m) / np.sum(w))
    return dict(tau=tau, b=b, m=m, q=q, w=w, ta=ta)


def d_correction(t, s, anc):
    """D: add the linear-in-time interpolation of the anchor mismatches (flat outside)."""
    ta, sa, sc, _ = _anchor_values(t, s, anc)
    return s + np.interp(t, ta, sa - sc)


def candidates_from_c(t, s, anc, cfg: MethodEConfig, *, return_failures: bool = False):
    """{name: (t, sigma)} for K0, K1a, K1b, K1c, D on one anchor set, and the estimates.
    Each candidate fails independently (e.g. a translated anchor outside the time range
    fails K1c only). With return_failures, also {name: reason}."""
    out, fails = {"K0": (t, s)}, {}
    try:
        est = shift_estimates(t, s, anc, cfg)
    except CrossingError as ex:          # K0 never depends on the anchors
        for name in ("K1a", "K1b", "K1c", "D"):
            fails[name] = str(ex)
        est = dict(tau=np.nan, b=np.nan, m=np.array([np.nan, np.nan]),
                   q=np.array([np.nan, np.nan]), w=None, ta=np.array([np.nan, np.nan]))
        return (out, est, fails) if return_failures else (out, est)
    t_a = t - est["tau"]
    out.update({"K1a": (t_a, s), "K1b": (t, s + est["b"])})
    for name, fn in (("D", lambda: (t, d_correction(t, s, anc))),
                     ("K1c", lambda: (t_a, d_correction(t_a, s, anc)))):
        try:
            out[name] = fn()
        except CrossingError as ex:
            fails[name] = str(ex)
    return (out, est, fails) if return_failures else (out, est)


def e_variant(raw: RawLap, ref, lines: LineStations, cfg: MethodEConfig, name: str):
    if name == "E-path":
        tr = fit_method_e(raw, ref, lines, replace(cfg, path_model=True, compute_cov=False))
    elif name == "E-dist":
        tr = fit_method_e(raw, ref, lines, replace(cfg, path_model=False, compute_cov=False))
    elif name == "E-time":
        tr = fit_method_e(raw, ref, lines, replace(cfg, domain="time", path_model=False,
                                                   compute_cov=False))
    else:
        raise ValueError(name)
    return tr.t, tr.sigma


def ab_variant(raw: RawLap, ref, lines: LineStations, cfg: MethodEConfig, name: str):
    tr = (method_a if name == "A" else method_b)(raw, ref, lines, cfg)
    return tr.t, tr.sigma
