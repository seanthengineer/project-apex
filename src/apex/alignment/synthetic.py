"""Synthetic known-answer circuit and laps for testing alignment methods.

The circuit is a closed figure-eight made of straights and circular arcs (turning number
zero, so it must cross itself), with two slow hairpins (R = 15-18 m) and fast sweeps.
Straight lengths are solved so the loop closes exactly. Laps follow a speed profile limited
by lateral grip, braking and traction, and are sampled with configurable, realistic
imperfections. Truth (time at every reference station) is returned separately from the
RawLap observations.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from apex.alignment.geometry import ReferenceLine
from apex.alignment.types import RawLap, TimingAnchors

# (turn in degrees, radius in m); left turns positive
_CORNERS = [(60, 250), (150, 18), (90, 60), (60, 40), (-180, 15), (-60, 30), (-120, 120)]


def _solve_straights(corners, target=700.0, minimum=150.0):
    """Straight lengths before each corner that close the loop (active-set least squares)."""
    rad = [np.deg2rad(a) for a, _ in corners]
    heads = np.concatenate([[0.0], np.cumsum(rad)[:-1]])
    J = np.vstack([np.cos(heads), np.sin(heads)])
    arc_end = np.zeros(2)
    for h, th, (_, r) in zip(heads, rad, corners):
        c = np.sign(th) / r
        arc_end += np.array([np.sin(h + th) - np.sin(h), -(np.cos(h + th) - np.cos(h))]) / c
    lt = np.full(len(corners), target)
    length = lt.copy()
    free = np.ones(len(corners), bool)
    for _ in range(len(corners)):
        resid = -arc_end - J[:, ~free] @ length[~free] - J[:, free] @ lt[free]
        length[free] = lt[free] + np.linalg.pinv(J[:, free]) @ resid
        bad = free & (length < minimum)
        if not bad.any():
            break
        length[bad] = minimum
        free &= ~bad
    if np.linalg.norm(J @ length + arc_end) > 1e-6:
        raise RuntimeError("Could not close synthetic circuit")
    return length


def figure_eight_circuit(step: float = 1.0) -> tuple[ReferenceLine, np.ndarray]:
    """Return (reference line, signed curvature 1/m at each vertex)."""
    straights = _solve_straights(_CORNERS)
    kappa = []
    for ls, (deg, r) in zip(straights, _CORNERS):
        kappa += [0.0] * int(round(ls / step))
        n = int(round(abs(np.deg2rad(deg)) * r / step))
        kappa += [np.deg2rad(deg) / (n * step)] * n  # exact total turn per arc
    kappa = np.array(kappa)
    heading = np.concatenate([[0.0], np.cumsum(kappa * step)[:-1]])
    # midpoint heading integration, then remove the tiny residual closure error
    hm = heading + 0.5 * kappa * step
    xy = np.column_stack([np.cumsum(np.cos(hm)), np.cumsum(np.sin(hm))]) * step
    xy = np.vstack([[0.0, 0.0], xy[:-1]])
    end = xy[-1] + step * np.array([np.cos(hm[-1]), np.sin(hm[-1])])
    xy -= np.outer(np.arange(len(xy)) / len(xy), end)
    return ReferenceLine(xy), kappa


def count_self_crossings(ref: ReferenceLine) -> int:
    """Count proper intersections between non-adjacent polyline segments (O(n^2/blocks))."""
    a = ref.xy
    b = np.roll(a, -1, axis=0)
    n = len(a)
    count = 0
    for i in range(n):
        j = np.arange(i + 2, n if i > 0 else n - 1)
        if len(j) == 0:
            continue
        p, r = a[i], b[i] - a[i]
        q, s = a[j], b[j] - a[j]
        rxs = r[0] * s[:, 1] - r[1] * s[:, 0]
        ok = np.abs(rxs) > 1e-12
        qp = q - p
        t = (qp[:, 0] * s[:, 1] - qp[:, 1] * s[:, 0]) / np.where(ok, rxs, 1)
        u = (qp[:, 0] * r[1] - qp[:, 1] * r[0]) / np.where(ok, rxs, 1)
        count += int(np.sum(ok & (t > 0) & (t < 1) & (u > 0) & (u < 1)))
    return count


def speed_profile(ref, kappa, *, a_lat=40.0, a_brake=45.0, a_acc=12.0, v_max=90.0):
    """Grip/braking/traction-limited speed (m/s) at each reference vertex (periodic).

    Traction falls linearly to zero at v_max (a crude power limit).
    """
    sig = ref.s
    ds = np.diff(np.concatenate([sig, [ref.length]]))
    vlim = np.minimum(v_max, np.sqrt(a_lat / np.maximum(np.abs(kappa), 1e-9)))
    v = vlim.copy()
    n = len(v)
    for _ in range(2):  # two sweeps settle the periodic boundary
        for i in range(n):  # acceleration
            j = (i + 1) % n
            acc = a_acc * max(0.0, 1.0 - v[i] / v_max)
            v[j] = min(v[j], np.sqrt(v[i] ** 2 + 2 * acc * ds[i]))
        for i in range(n - 1, -1, -1):  # braking
            j = (i + 1) % n
            v[i] = min(v[i], np.sqrt(v[j] ** 2 + 2 * a_brake * ds[i]))
    return sig, v


@dataclass(frozen=True)
class SimOptions:
    noise_free: bool = False
    speed_scale: float = 1.0          # multiplicative Speed-channel calibration error
    lag: float = 0.0                  # car sample stamped t reports true speed at t + lag
    pos_jitter: float = 0.033         # s, SD of position timestamp error
    lateral_amp: float = 0.0          # m, amplitude of a sinusoidal driven-line offset
    lateral_waves: int = 7
    outages: tuple = ()               # ((start, end) s relative to lap start), both feeds
    drop_start: float = 0.0           # s of both feeds missing after lap start
    pad: float = 6.0                  # s of data before and after the lap
    t0: float = 1000.0                # session time of lap start
    speed_offset: float = 0.0         # m/s, uniform speed change (e.g. a slower lap)
    timing_lines: tuple = field(default=(0.37, 0.80))  # S1, S2 as fractions of length


@dataclass(frozen=True)
class Truth:
    sigma: np.ndarray      # reference station grid (m), spanning padding (unwrapped)
    t: np.ndarray          # session time at each station
    lap_time: float
    s1: float
    s2: float
    length: float

    def time_at(self, sigma):
        return np.interp(sigma, self.sigma, self.t)


def _stamps(rng, t_a, t_b, noise_free):
    """Irregular timestamps resembling the measured FastF1 cadence (0.16-1.04 s)."""
    if noise_free:
        return np.arange(t_a, t_b, 0.24)
    out = [t_a + rng.uniform(0, 0.24)]
    while out[-1] < t_b:
        r = rng.random()
        dt = rng.uniform(0.16, 0.32) if r < 0.85 else (
            rng.uniform(0.36, 0.44) if r < 0.97 else rng.uniform(0.6, 1.04))
        out.append(out[-1] + dt)
    return np.array(out[:-1])


def simulate_lap(ref: ReferenceLine, kappa: np.ndarray, opts: SimOptions = SimOptions(),
                 seed: int = 0, profile=None) -> tuple[RawLap, Truth]:
    rng = np.random.default_rng(seed)
    L = ref.length
    sig_v, v_ref = profile if profile is not None else speed_profile(ref, kappa)
    v_ref = np.maximum(v_ref + opts.speed_offset, 5.0)

    # driven path, possibly laterally offset; station grid spans padding by wrapping
    step = 0.5
    pad_m = opts.pad * 95.0
    sig = np.arange(-pad_m, L + pad_m, step)
    base = ref.point_at(sig)
    if opts.lateral_amp:
        tang = ref.point_at(sig + 0.5) - ref.point_at(sig - 0.5)
        tang /= np.linalg.norm(tang, axis=1, keepdims=True)
        normal = np.column_stack([-tang[:, 1], tang[:, 0]])
        off = opts.lateral_amp * np.sin(2 * np.pi * opts.lateral_waves * sig / L)
        path = base + off[:, None] * normal
    else:
        path = base
    ds_path = np.linalg.norm(np.diff(path, axis=0), axis=1)
    v = np.interp(np.mod(sig, L), sig_v, v_ref, period=L)
    dt = ds_path / (0.5 * (v[1:] + v[:-1]))
    t = np.concatenate([[0.0], np.cumsum(dt)])
    t = t - np.interp(0.0, sig, t) + opts.t0
    s1, s2 = (f * L for f in opts.timing_lines)
    truth = Truth(sigma=sig, t=t, lap_time=float(np.interp(L, sig, t) - opts.t0),
                  s1=s1, s2=s2, length=L)

    t_end = np.interp(L, sig, t)
    t_a, t_b = opts.t0 - opts.pad + 0.5, t_end + opts.pad - 0.5

    def keep(ts):
        rel = ts - opts.t0
        m = np.ones(len(ts), bool)
        for a, b in opts.outages:
            m &= ~((rel > a) & (rel < b))
        if opts.drop_start:
            m &= ~((rel >= 0) & (rel < opts.drop_start))
        return ts[m]

    # car feed
    car_t = keep(_stamps(rng, t_a, t_b, opts.noise_free))
    v_true_t = np.interp(car_t + (0 if opts.noise_free else opts.lag), t, v)
    speed = v_true_t * (1 if opts.noise_free else opts.speed_scale)
    if not opts.noise_free:
        speed = np.round(speed * 3.6) / 3.6
    # position feed: true position at true time; stamp carries jitter
    pos_true = keep(_stamps(rng, t_a, t_b, opts.noise_free))
    px = np.interp(pos_true, t, path[:, 0])
    py = np.interp(pos_true, t, path[:, 1])
    stamp = pos_true + (0 if opts.noise_free else rng.normal(0, opts.pos_jitter, len(pos_true)))
    order = np.argsort(stamp)
    px, py, stamp = np.round(px[order], 1), np.round(py[order], 1), stamp[order]
    ok = np.concatenate([[True], np.diff(stamp) > 1e-6])
    raw = RawLap(car_t=car_t, speed_ms=speed, pos_t=stamp[ok], x=px[ok], y=py[ok],
                 z=np.zeros(ok.sum()),
                 anchors=TimingAnchors(*(round(float(np.interp(s, sig, t)), 3)
                                         for s in (0.0, s1, s2, L))),
                 meta={"synthetic": True, "seed": seed})
    return raw, truth
