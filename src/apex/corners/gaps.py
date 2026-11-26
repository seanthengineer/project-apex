"""Unobserved intervals in a lap's car feed (M05 scientific-integrity correction, 26 Nov 2026).

When unreliable car samples are removed (telemetry.drop_samples), the retained samples on
either side of a removed run are NOT neighbours in the measurement sense: anything may have
happened in between. This module keeps that information and defines, in one place, when two
retained samples may be treated as adjacent.

Terms
  removed interval   the open time interval between two retained samples that has removed
                     samples inside it (drop_samples records the removed times in
                     tel.meta["removed_car_t"])
  known state        a retained sample whose value of the channel in question is a valid
                     measurement (e.g. throttle within 0-100 %); a retained sample with an
                     invalid value has an UNKNOWN state
  unobserved interval  between two consecutive known-state samples of a channel: removed
                     samples or unknown-state samples lie between them, or their spacing
                     exceeds the cadence limit (GapPolicy.max_dt_s)

None of this changes any measured value. It only decides which conclusions the retained
samples can support. The gap-aware rules are an explicit opt-in (GapPolicy); without it every
function in apex.corners behaves exactly as published in M04.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from apex.corners.telemetry import LapTelemetry


@dataclass(frozen=True)
class GapPolicy:
    """Opt-in gap-aware rules (M05). max_dt_s: the longest spacing between two known-state
    samples that is still treated as contiguous for discrete-state events (raw in-lap car
    sampling at Baku: median 0.24 s, p99 0.56 s, max 1.24 s)."""

    max_dt_s: float = 0.6


def removed_times(tel: LapTelemetry) -> np.ndarray:
    return np.sort(np.asarray(tel.meta.get("removed_car_t", ()), dtype=float))


def removed_between(tel: LapTelemetry) -> np.ndarray:
    """Bool, length n - 1: True where removed samples lie strictly between retained samples
    k and k + 1. All False for a lap from which nothing was removed."""
    t = np.asarray(tel.car_t, dtype=float)
    if len(t) < 2:
        return np.zeros(0, dtype=bool)
    rem = removed_times(tel)
    if rem.size == 0:
        return np.zeros(len(t) - 1, dtype=bool)
    lo = np.searchsorted(rem, t[:-1], side="right")
    hi = np.searchsorted(rem, t[1:], side="left")
    return hi > lo


def known_sequence(t, known, removed_after, max_dt_s=None):
    """Known-state samples of one channel and the unobserved intervals between them.

    t: sample times; known: bool per sample (state is a valid measurement); removed_after:
    bool per interval (removed_between). Returns (K, hidden): K the indices of known samples,
    hidden[i] True if the interval (K[i], K[i+1]) is unobserved."""
    t = np.asarray(t, dtype=float)
    K = np.flatnonzero(np.asarray(known, dtype=bool))
    if K.size < 2:
        return K, np.zeros(0, dtype=bool)
    ra = np.asarray(removed_after, dtype=bool)
    csum = np.concatenate([[0], np.cumsum(ra)])
    a, b = K[:-1], K[1:]
    hidden = (b - a > 1) | (csum[b] - csum[a] > 0)
    if max_dt_s is not None:
        hidden |= (t[b] - t[a]) > max_dt_s
    return K, hidden


def speed_support(v, removed_after):
    """Consecutive finite-speed samples F and, per pair (F[i], F[i+1]), whether linear
    interpolation between them bridges no unknown data: they must be time-adjacent retained
    samples (no NaN-speed sample between) with nothing removed between them."""
    F = np.flatnonzero(np.isfinite(np.asarray(v, dtype=float)))
    if F.size < 2:
        return F, np.zeros(0, dtype=bool)
    ra = np.asarray(removed_after, dtype=bool)
    csum = np.concatenate([[0], np.cumsum(ra)])
    a, b = F[:-1], F[1:]
    return F, (b - a == 1) & (csum[b] - csum[a] == 0)


def interp_supported(x_samples, y_samples, ok_pairs, x_query):
    """Linear interpolation of y at x_query using consecutive samples (x strictly increasing)
    only where the bracketing pair is supported (ok_pairs, length len(x) - 1). Exact sample
    hits are always supported. Returns (y, bracket_dx): y is NaN outside the samples or across
    an unsupported pair; bracket_dx is the spacing of the bracketing pair (0 for exact hits,
    NaN outside)."""
    x = np.asarray(x_samples, dtype=float)
    y = np.asarray(y_samples, dtype=float)
    q = np.atleast_1d(np.asarray(x_query, dtype=float))
    out = np.full(q.shape, np.nan)
    gap = np.full(q.shape, np.nan)
    if x.size == 0:
        return out, gap
    ok_pairs = np.asarray(ok_pairs, dtype=bool)
    j = np.searchsorted(x, q, side="left")
    for n_, (qq, jj) in enumerate(zip(q, j)):
        if not np.isfinite(qq):
            continue
        if jj < x.size and x[jj] == qq:
            out[n_], gap[n_] = y[jj], 0.0
            continue
        if jj == 0 or jj >= x.size:
            continue
        gap[n_] = x[jj] - x[jj - 1]
        if ok_pairs[jj - 1]:
            w = (qq - x[jj - 1]) / (x[jj] - x[jj - 1])
            out[n_] = y[jj - 1] + w * (y[jj] - y[jj - 1])
    return out, gap


def removed_intervals(tel_raw: LapTelemetry, mask) -> list[dict]:
    """One record per run of masked samples in the RAW lap: the retained neighbours, the
    elapsed time between them, their speeds and the number of removed samples. Runs at the
    lap edges have no neighbour on one side (i_prev or i_next = None)."""
    mask = np.asarray(mask, dtype=bool)
    idx = np.flatnonzero(mask)
    out = []
    if idx.size == 0:
        return out
    t, v = tel_raw.car_t, tel_raw.speed_kmh
    for run in np.split(idx, np.flatnonzero(np.diff(idx) > 1) + 1):
        i0, i1 = int(run[0]) - 1, int(run[-1]) + 1
        p = i0 if i0 >= 0 else None
        nx = i1 if i1 < len(t) else None
        out.append(dict(i_prev=p, i_next=nx, n_removed=int(run.size),
                        t_prev=float(t[p]) if p is not None else np.nan,
                        t_next=float(t[nx]) if nx is not None else np.nan,
                        v_prev_kmh=float(v[p]) if p is not None else np.nan,
                        v_next_kmh=float(v[nx]) if nx is not None else np.nan))
    return out


# ---------------------------------------------------------------- bridge stress tests (F1)
G0 = 9.80665


def bridge_distance_bound(v0_ms, v1_ms, dt_s, a_up=1.5 * G0, a_down=6.0 * G0) -> float:
    """Largest |distance - linear-bridge distance| (m) over a gap of dt_s for a speed history
    that is MONOTONE between the endpoint speeds and whose acceleration stays within
    [-a_down, +a_up]. The extremes ramp at the limit first (or last) and hold the other
    speed. With an infinite limit this is the hold-before / hold-after bound |dv| dt / 2.
    If the endpoints cannot be joined within the limit (|dv| >= a dt), the bound is 0: no
    admissible monotone history differs from a ramp at the limit."""
    dv = float(v1_ms - v0_ms)
    a = a_up if dv >= 0 else a_down
    if not np.isfinite(a):
        return abs(dv) * dt_s / 2.0
    t_ramp = abs(dv) / a
    if t_ramp >= dt_s:
        return 0.0
    return abs(dv) * (dt_s - t_ramp) / 2.0


def bridge_profile(t0, t1, v0, v1, mode, *, a_up=np.inf, a_down=np.inf, n=25):
    """Synthetic speed history across one gap, for REGISTRATION STRESS TESTS ONLY (never a
    measurement, never used for descriptors). mode 'early' reaches v1 as soon as the
    acceleration limit allows and then holds it (the largest distance when accelerating);
    'late' holds v0 and reaches v1 as late as possible. Returns interior (t, v) points
    strictly inside (t0, t1)."""
    dv = v1 - v0
    a = a_up if dv >= 0 else a_down
    tr = (abs(dv) / a) if np.isfinite(a) else 0.0
    tr = min(tr, t1 - t0)
    eps = 1e-6 * (t1 - t0)
    tt = np.linspace(t0 + eps, t1 - eps, n)
    if mode == "early":
        k = (tt - t0) / tr if tr > 0 else np.ones_like(tt)
    elif mode == "late":
        k = (tt - (t1 - tr)) / tr if tr > 0 else np.zeros_like(tt)
    else:
        raise ValueError("mode must be 'early' or 'late'")
    return tt, v0 + np.clip(k, 0.0, 1.0) * dv


def bridged_lap(tel_clean: LapTelemetry, gaps: list[dict], modes, **limits) -> LapTelemetry:
    """A copy of a cleaned lap whose SPEED channel carries synthetic bridge samples in the
    removed intervals (modes: one of 'early' / 'late' / None per gap; None keeps the linear
    bridge). For registration stress tests only: the other car channels are padded copies
    and must not be analysed."""
    t = np.asarray(tel_clean.car_t, dtype=float)
    v = np.asarray(tel_clean.raw.speed_ms, dtype=float)
    add_t, add_v = [], []
    for g, mode in zip(gaps, modes):
        if mode is None or not (np.isfinite(g["t_prev"]) and np.isfinite(g["t_next"])):
            continue
        tt, vv = bridge_profile(g["t_prev"], g["t_next"], g["v_prev_kmh"] / 3.6,
                                g["v_next_kmh"] / 3.6, mode, **limits)
        add_t.append(tt)
        add_v.append(vv)
    if not add_t:
        return tel_clean
    T = np.concatenate([t, *add_t])
    V = np.concatenate([v, *add_v])
    o = np.argsort(T, kind="stable")
    T, V = T[o], V[o]
    pad = np.clip(np.searchsorted(t, T, side="right") - 1, 0, len(t) - 1)
    raw = replace(tel_clean.raw, car_t=T, speed_ms=V)
    return LapTelemetry(raw=raw, throttle_pct=np.asarray(tel_clean.throttle_pct)[pad],
                        brake=np.asarray(tel_clean.brake)[pad],
                        gear=np.asarray(tel_clean.gear)[pad],
                        rpm=np.asarray(tel_clean.rpm)[pad],
                        meta=dict(tel_clean.meta, bridge_stress_test=True))
