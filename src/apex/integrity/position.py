"""Position-sample integrity screens for circuit-reference construction (M08).

Problem (M07, Hockenheim 2019): the pooled reference grew from a 4,568 m seed lap to 5,069 m
(published 4,574 m). M08 diagnosis: on many laps the position feed is AHEAD of the car by up
to about 500 m along the circuit at the official lap start and then stalls for several
seconds until the car catches up. The samples lie ON the circuit; the M02 builder predicts
each sample's station from the integrated speed and projects within +/- 100 m of it, so
these samples are projected far to the side (the "265-340 m" offsets M07 reported) and pull
the refit outward. Nothing in M02-M07 screens position samples before the fit.

Four general screens, none of which knows a circuit, driver, lap number or circuit length:

  anchor      position at the official timing events. Every car crosses the same timing line,
              so a lap's interpolated position at its official start and finish must lie near
              the cross-lap consensus point (coordinate-wise median) of those positions; a lap
              more than `anchor_dev_m` away has a position stream displaced in time at the
              line, exactly where the reference builder seeds its projection.
  kinematic   speed-position consistency. Over every window of `window_s` seconds the length
              of the position path must agree with the distance the car travelled (integrated
              car speed) to within `drift_abs_m`. A time-displaced or stalled position stream
              and an off-track excursion (out and back) both break it. Windows containing a
              car-feed gap longer than `max_car_gap_s` (for example removed frozen frames) are
              unknown, never judged: the integrated speed would bridge removed samples.
  consensus   local displacement against the other laps. The other laps' consistent paths are
              rasterised on a grid; a sample's support is the fraction of the other laps whose
              path passes through its neighbourhood. A sample on the circuit is supported by
              almost every lap; a spike by almost none.
  trim        robust reference estimation: `robust_session_reference`, the M02 procedure of
              alignment.session.build_session_reference with one change: on every
              refinement, pooled samples farther than max_lateral_m from the current
              reference are left out of the refit (sample removal inside the fit). It is a
              separate function so that alignment/session.py keeps the code identity frozen
              in M06's F2 amendment (SHA-256 f1a15ce8...).

Units: metres and seconds. Inputs are apex.alignment.types.RawLap (read-only); a screen
never edits a lap, it returns flags, and `drop_position_samples` builds a NEW RawLap.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from apex.alignment.geometry import build_reference
from apex.alignment.method_e import LineStations, MethodEConfig, integrate_speed, project_lap
from apex.alignment.session import _initial_reference, _wrap, event_station
from apex.alignment.types import RawLap


@dataclass(frozen=True)
class ScreenConfig:
    """Thresholds of the position screens (fixed in the M08 protocol before prospective use)."""

    lag: float = 0.09               # car-to-position clock lag (s), corners.registration
    dt: float = 0.01                # speed-integration grid (s)
    jump_ratio: float = 1.25        # a chord longer than 1.25 x travelled + 15 m is not
    jump_abs_m: float = 15.0        # path evidence for the consensus raster
    window_s: float = 4.0           # kinematic window
    drift_abs_m: float = 100.0      # |position path - travelled| allowed per window (= the
                                    # builder's projection window, MethodEConfig.window)
    max_car_gap_s: float = 1.0      # windows spanning a longer car gap are not judged
    anchor_dev_m: float = 50.0      # position at start/finish vs cross-lap consensus point
    cell_m: float = 10.0            # consensus grid cell; support radius 1-2 cells
    densify_m: float = 2.0          # spacing of the rasterised consistent path
    min_support: float = 0.5        # fraction of other laps that must pass nearby
    min_laps: int = 5               # consensus needs at least this many laps


def used_samples(raw: RawLap, cfg: ScreenConfig = ScreenConfig()) -> np.ndarray:
    """Position samples the reference builder consumes: those inside the car-feed coverage
    on the lag-corrected clock (alignment.method_e.project_lap)."""
    tc = raw.car_t + cfg.lag
    return (raw.pos_t >= tc[0]) & (raw.pos_t <= tc[-1])


def travelled(raw: RawLap, cfg: ScreenConfig = ScreenConfig()) -> np.ndarray:
    """Speed-integrated distance (m) between consecutive position samples; NaN where a sample
    lies outside the car-feed coverage."""
    tg, u, _ = integrate_speed(raw, cfg.lag, cfg.dt)
    up = np.interp(raw.pos_t, tg, u, left=np.nan, right=np.nan)
    return np.diff(up)


def chords(raw: RawLap) -> np.ndarray:
    return np.hypot(np.diff(raw.x), np.diff(raw.y))


def kinematic_jumps(raw: RawLap, cfg: ScreenConfig = ScreenConfig()) -> np.ndarray:
    """Boolean per consecutive position pair: the chord exceeds what the car can have
    travelled (jump_ratio * travelled + jump_abs_m). NaN travel (outside coverage) is not a
    jump."""
    d = travelled(raw, cfg)
    c = chords(raw)
    with np.errstate(invalid="ignore"):
        return np.nan_to_num(c > cfg.jump_ratio * d + cfg.jump_abs_m, nan=0).astype(bool)


def window_drift(raw: RawLap, cfg: ScreenConfig = ScreenConfig()) -> np.ndarray:
    """Per position sample: |position path length - travelled distance| (m) over the window
    of cfg.window_s seconds ending at the sample. NaN for samples outside the car coverage
    or whose window is shorter than 0.75 * window_s (the first seconds of the padded lap)."""
    out = np.full(len(raw.pos_t), np.nan)
    use = used_samples(raw, cfg)
    if use.sum() < 3:
        return out
    tg, u, _ = integrate_speed(raw, cfg.lag, cfg.dt)
    idx = np.flatnonzero(use)
    t = raw.pos_t[idx]
    C = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(raw.x[idx]), np.diff(raw.y[idx])))])
    U = np.interp(t, tg, u)
    j = np.searchsorted(t, t - cfg.window_s)
    ok = (t - t[j]) >= 0.75 * cfg.window_s
    ct = raw.car_t + cfg.lag
    big = np.flatnonzero(np.diff(ct) > cfg.max_car_gap_s)
    for g in big:                       # window overlaps a car gap: unknown, not judged
        ok &= ~((t[j] < ct[g + 1]) & (t > ct[g]))
    dev = np.abs((C - C[j]) - (U - U[j]))
    out[idx[ok]] = dev[ok]
    return out


def anchor_deviation(raws: list[RawLap], cfg: ScreenConfig = ScreenConfig()) -> np.ndarray:
    """Per lap: the larger of the distances (m) between its interpolated position at the
    official start and finish and the cross-lap consensus (median) point of that event. NaN
    for a lap whose event lies outside its position samples, or with fewer than min_laps."""
    n = len(raws)
    out = np.full(n, np.nan)
    if n < cfg.min_laps:
        return out
    dev = []
    for ev in ("t_start", "t_end"):
        p = np.full((n, 2), np.nan)
        for i, r in enumerate(raws):
            t = getattr(r.anchors, ev)
            if np.isfinite(t) and r.pos_t[0] <= t <= r.pos_t[-1]:
                p[i] = np.interp(t, r.pos_t, r.x), np.interp(t, r.pos_t, r.y)
        med = np.nanmedian(p, axis=0)
        dev.append(np.hypot(*(p - med).T))
    with np.errstate(invalid="ignore"):
        d = np.fmax(dev[0], dev[1])
    out[:] = d
    return out


def kinematic_samples(raw: RawLap, cfg: ScreenConfig = ScreenConfig()) -> np.ndarray:
    """Samples whose window breaks speed-position consistency (window_drift > drift_abs_m)."""
    d = window_drift(raw, cfg)
    with np.errstate(invalid="ignore"):
        return np.nan_to_num(d > cfg.drift_abs_m, nan=0).astype(bool)


def _consistent_path(raw: RawLap, cfg: ScreenConfig) -> np.ndarray:
    """Points along the lap's position path, densified only across kinematically consistent
    segments (a spike chord is not evidence of where the circuit is)."""
    ok = ~kinematic_jumps(raw, cfg)
    pts = [np.column_stack([raw.x, raw.y])]
    c = chords(raw)
    for i in np.flatnonzero(ok & (c > cfg.densify_m)):
        n = int(np.ceil(c[i] / cfg.densify_m))
        f = np.linspace(0, 1, n + 1)[1:-1, None]
        p0 = np.array([raw.x[i], raw.y[i]])
        p1 = np.array([raw.x[i + 1], raw.y[i + 1]])
        pts.append(p0 + f * (p1 - p0))
    return np.vstack(pts)


def consensus_support(raws: list[RawLap], cfg: ScreenConfig = ScreenConfig()) -> list[np.ndarray]:
    """Per lap, per position sample: the fraction of the OTHER laps whose consistent path
    passes within the sample's 3 x 3 cell neighbourhood (cell_m grid). NaN when fewer than
    cfg.min_laps laps are given."""
    n = len(raws)
    if n < cfg.min_laps:
        return [np.full(len(r.pos_t), np.nan) for r in raws]
    allxy = np.vstack([np.column_stack([r.x, r.y]) for r in raws])
    x0, y0 = allxy.min(0) - 2 * cfg.cell_m
    nx = int((allxy[:, 0].max() - x0) // cfg.cell_m) + 3
    ny = int((allxy[:, 1].max() - y0) // cfg.cell_m) + 3

    def cells(xy):
        return (((xy[:, 0] - x0) // cfg.cell_m).astype(np.int64),
                ((xy[:, 1] - y0) // cfg.cell_m).astype(np.int64))

    count = np.zeros((nx, ny), np.int32)
    offs = [(dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)]
    for r in raws:
        ix, iy = cells(_consistent_path(r, cfg))
        cov = np.unique(np.concatenate([(ix + dx) * ny + (iy + dy) for dx, dy in offs]))
        np.add.at(count.reshape(-1), cov, 1)
    out = []
    for r in raws:
        ix, iy = cells(np.column_stack([r.x, r.y]))
        out.append((count[ix, iy] - 1) / (n - 1))      # the lap itself always covers its cell
    return out


@dataclass(frozen=True)
class LapScreen:
    """Screen verdict for one lap (only samples the reference builder consumes count)."""

    kinematic_samples: int
    unsupported_samples: int
    min_support: float
    max_drift_m: float              # largest window_drift (m)
    anchor_dev_m: float             # anchor_deviation (m)
    flagged_kinematic: bool
    flagged_consensus: bool
    flagged_anchor: bool

    @property
    def flagged(self) -> bool:
        return self.flagged_kinematic or self.flagged_consensus or self.flagged_anchor


def screen_laps(raws: list[RawLap], cfg: ScreenConfig = ScreenConfig()) -> list[LapScreen]:
    sup = consensus_support(raws, cfg)
    adev = anchor_deviation(raws, cfg)
    out = []
    for r, s, ad in zip(raws, sup, adev):
        use = used_samples(r, cfg)
        d = window_drift(r, cfg)
        with np.errstate(invalid="ignore"):
            k = (d > cfg.drift_abs_m) & use
            bad = (s < cfg.min_support) & use
        fin_s = s[use][np.isfinite(s[use])]
        fin_d = d[np.isfinite(d)]
        out.append(LapScreen(kinematic_samples=int(k.sum()), unsupported_samples=int(bad.sum()),
                             min_support=float(fin_s.min()) if len(fin_s) else float("nan"),
                             max_drift_m=float(fin_d.max()) if len(fin_d) else float("nan"),
                             anchor_dev_m=float(ad),
                             flagged_kinematic=bool(k.any()),
                             flagged_consensus=bool(bad.any()),
                             flagged_anchor=bool(np.isfinite(ad) and ad > cfg.anchor_dev_m)))
    return out


SCREENS = ("none", "anchor", "kinematic", "consensus", "combined", "consensus-samples", "trim")


def apply_screen(raws: list[RawLap], screen: str, cfg: ScreenConfig = ScreenConfig()):
    """(laps for the reference builder, kept index list, per-lap LapScreen or None).

    none               every lap unchanged (M02-M07 behaviour)
    anchor             laps whose start/finish position departs from the consensus excluded
    kinematic          laps with a speed-position inconsistency excluded
    consensus          laps with an unsupported (off-circuit) sample excluded
    combined           laps flagged by any of the three excluded (M08 primary; protocol 5.1)
    consensus-samples  unsupported samples removed, laps kept (sample-removal variant)
    trim               laps unchanged here; the caller fits robust_session_reference
    """
    if screen not in SCREENS:
        raise ValueError(f"unknown screen {screen!r}")
    if screen in ("none", "trim"):
        return list(raws), list(range(len(raws))), None
    res = screen_laps(raws, cfg)
    if screen == "consensus-samples":
        sup = consensus_support(raws, cfg)
        out = []
        for r, s in zip(raws, sup):
            with np.errstate(invalid="ignore"):
                bad = (s < cfg.min_support) & used_samples(r, cfg)
            out.append(drop_position_samples(r, bad) if bad.any() else r)
        return out, list(range(len(raws))), res
    key = {"kinematic": lambda x: x.flagged_kinematic,
           "consensus": lambda x: x.flagged_consensus,
           "anchor": lambda x: x.flagged_anchor,
           "combined": lambda x: x.flagged}[screen]
    kept = [i for i, x in enumerate(res) if not key(x)]
    return [raws[i] for i in kept], kept, res


def robust_session_reference(raws: list[RawLap], cfg: MethodEConfig, *,
                             max_lateral_m: float = 25.0, n_iter: int = 2, step: float = 2.5,
                             lam: float = 200.0):
    """build_session_reference with lateral trimming (screen 'trim'); identical otherwise.
    Returns (ReferenceLine, LineStations, trimmed sample count)."""
    if len(raws) < 2:
        raise ValueError("At least two calibration laps are required")
    ref = _initial_reference(raws[0])
    trimmed = 0
    for _ in range(n_iter):
        S, X, Y = [], [], []
        trimmed = 0
        for raw in raws:
            tg, u, _ = integrate_speed(raw, cfg.lag, cfg.dt)
            _, sp, lat = project_lap(raw, ref, tg, u, cfg.window)
            m = (raw.pos_t >= tg[0]) & (raw.pos_t <= tg[-1])
            keep = np.abs(lat) <= max_lateral_m
            trimmed += int((~keep).sum())
            S.append(sp[keep])
            X.append(raw.x[m][keep])
            Y.append(raw.y[m][keep])
        ref = build_reference(np.concatenate(S), np.concatenate(X), np.concatenate(Y),
                              period=ref.length, step=step, lam=lam)
        fl = []
        for raw in raws:
            fl.append(_wrap(event_station(raw, ref, cfg, raw.anchors.t_start), ref.length))
            fl.append(_wrap(event_station(raw, ref, cfg, raw.anchors.t_end), ref.length))
        ref = ref.rotate(float(np.median(fl)))
    s1 = [np.mod(event_station(r, ref, cfg, r.anchors.t_s1), ref.length) for r in raws
          if np.isfinite(r.anchors.t_s1)]
    s2 = [np.mod(event_station(r, ref, cfg, r.anchors.t_s2), ref.length) for r in raws
          if np.isfinite(r.anchors.t_s2)]
    return ref, LineStations(s1=float(np.median(s1)), s2=float(np.median(s2)),
                             length=ref.length), trimmed


def drop_position_samples(raw: RawLap, mask: np.ndarray) -> RawLap:
    """New RawLap without the masked position samples (car samples unchanged)."""
    keep = ~np.asarray(mask, bool)
    return replace(raw, pos_t=raw.pos_t[keep], x=raw.x[keep], y=raw.y[keep], z=raw.z[keep])


# ------------------------------------------------------------------ synthetic contamination
FAULTS = ("spike", "run", "drift", "timewarp")


def plant_fault(raw: RawLap, rng: np.random.Generator, kind: str, offset_m: float,
                *, run: int = 3, drift: int = 10) -> tuple[RawLap, np.ndarray]:
    """A copy of `raw` with one planted position fault, and the boolean truth mask of
    displaced samples.

    spike     one sample displaced by offset_m, perpendicular to the path (off the circuit)
    run       `run` consecutive samples displaced by offset_m, perpendicular
    drift     `drift` consecutive samples displaced by a triangle ramp peaking at offset_m
    timewarp  the observed Hockenheim 2019 pattern: ON the circuit but ahead in time. From one
              second before the official start the position stream leads the car by
              lead0 = offset_m / (speed at the start); the lead then shrinks linearly to zero
              over 2 * lead0 seconds (the stream stalls while the car catches up)."""
    if kind not in FAULTS:
        raise ValueError(kind)
    if kind == "timewarp":
        a = raw.anchors
        v0 = float(np.interp(a.t_start, raw.car_t, raw.speed_ms))
        lead0 = offset_m / max(v0, 1.0)
        t = raw.pos_t
        lead = np.where(t <= a.t_start, lead0,
                        np.clip(lead0 * (1 - (t - a.t_start) / (2 * lead0)), 0, None))
        lead[t < a.t_start - 1.0] = 0.0
        tt = np.minimum(t + lead, t[-1])
        x, y = np.interp(tt, t, raw.x), np.interp(tt, t, raw.y)
        return replace(raw, x=x, y=y), lead > 0
    inside = np.flatnonzero((raw.pos_t > raw.anchors.t_start + 2.0)
                            & (raw.pos_t < raw.anchors.t_end - 2.0))
    width = 1 if kind == "spike" else run if kind == "run" else drift
    i0 = int(rng.choice(inside[: max(1, len(inside) - width)]))
    idx = np.arange(i0, i0 + width)
    x, y = raw.x.copy(), raw.y.copy()
    a, b = max(i0 - 1, 0), min(i0 + width, len(x) - 1)
    tx, ty = x[b] - x[a], y[b] - y[a]
    nrm = np.hypot(tx, ty) or 1.0
    nx, ny = -ty / nrm, tx / nrm
    side = rng.choice([-1.0, 1.0])
    if kind == "drift":
        amp = offset_m * (1 - np.abs(np.linspace(-1, 1, width)))
    else:
        amp = np.full(width, offset_m)
    x[idx] += side * amp * nx
    y[idx] += side * amp * ny
    truth = np.zeros(len(x), bool)
    truth[idx] = amp > 0
    return replace(raw, x=x, y=y), truth
