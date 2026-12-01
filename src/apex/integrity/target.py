"""Target-lap position-integrity diagnostics (M08A). Non-destructive: nothing here excludes a
lap, changes eligibility or edits a sample. Every function returns measurements and flags.

Why a separate module. M08's screen (apex.integrity.position, frozen) judges CALIBRATION laps
before they build a circuit reference. A scored TARGET lap can carry the same feed fault, and
repairing the reference does not repair the target lap (COTA 2018). This module measures the
target lap's own position integrity, separately from reference construction, with:

  label-free diagnostics (usable before scoring, since they read no interior timing label)
    anchor_dev_m      position at the official START and FINISH against the median point of
                      the OTHER laps at those events (leave-one-out; the M08 anchor statistic
                      included the lap itself in the median)
    max_drift_m       M08 kinematic window drift (frozen function, unchanged)
    min_support       M08 consensus support against the other laps (frozen function)
    feed_lag_s        time displacement of the position stream against the car feed: the
                      shift tau maximising the correlation between the position-implied speed
                      and the car speed, minus the nominal car-to-position lag (0.09 s).
                      Positive: the position stream runs AHEAD of the car
  evaluation-only truth (reads the official S1/S2 times; NEVER used to exclude a lap, because
  using an interior label to decide eligibility would itself be a label pathway, M06 R0)
    interior_dev_m    position at the official S1 and S2 times against the median point of
                      the other laps at the same events (the car is physically on that line)
    interior_along_m  signed along-track part of that displacement (positive = ahead)

Units: metres, seconds, m/s. Inputs are apex.alignment.types.RawLap (read-only).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from apex.alignment.types import RawLap
from apex.integrity.position import ScreenConfig, consensus_support, used_samples, window_drift


@dataclass(frozen=True)
class TargetConfig:
    """Diagnostic settings. The flag thresholds are frozen in the M08A prospective
    specification (docs/research/m08a/protocol-v2.md) before any reserve session is opened."""

    nominal_lag_s: float = 0.09      # car-to-position clock lag (corners.registration)
    lag_search_s: float = 3.0        # tau searched in [-lag_search_s, +lag_search_s]
    lag_step_s: float = 0.02
    window_s: float = 1.0            # mean-speed window (rounded to whole position steps)
    min_speed_ms: float = 15.0       # windows judged only above this mean speed
    min_pairs: int = 50              # fewer usable sample pairs: lag not estimated (NaN)
    anchor_flag_m: float = 50.0      # same value as the frozen M08 anchor screen
    drift_flag_m: float = 100.0      # same value as the frozen M08 kinematic screen
    support_flag: float = 0.5        # same value as the frozen M08 consensus screen
    lag_flag_s: float = 0.5          # |feed_lag_s| above this: time-displaced feed
    truth_flag_m: float = 50.0       # evaluation truth: interior displacement above this


def _point_at(raw: RawLap, t: float):
    if not np.isfinite(t) or not (raw.pos_t[0] <= t <= raw.pos_t[-1]):
        return np.array([np.nan, np.nan])
    return np.array([np.interp(t, raw.pos_t, raw.x), np.interp(t, raw.pos_t, raw.y)])


def _heading_at(raw: RawLap, t: float, h: float = 0.5):
    """Unit direction of travel of the position path around time t (finite difference)."""
    a, b = _point_at(raw, t - h), _point_at(raw, t + h)
    d = b - a
    n = float(np.hypot(*d)) if np.all(np.isfinite(d)) else 0.0
    return d / n if n > 0 else np.array([np.nan, np.nan])


def event_displacement(raws: list[RawLap], event: str, min_laps: int = 5):
    """Per lap, for one timing event ('t_start', 't_s1', 't_s2', 't_end'): (distance (m),
    signed along-track component (m)) of the lap's interpolated position at that event from
    the median point of the OTHER laps (leave-one-out). The along-track direction is the
    median heading of the other laps. NaN where the event is missing or outside the samples,
    or with fewer than min_laps other laps."""
    n = len(raws)
    p = np.array([_point_at(r, getattr(r.anchors, event)) for r in raws]).reshape(n, 2)
    hd = np.array([_heading_at(r, getattr(r.anchors, event)) for r in raws]).reshape(n, 2)
    dist, along = np.full(n, np.nan), np.full(n, np.nan)
    ok = np.all(np.isfinite(p), axis=1)
    for i in range(n):
        if not ok[i]:
            continue
        others = ok.copy()
        others[i] = False
        if others.sum() < min_laps:
            continue
        med = np.median(p[others], axis=0)
        hv = np.nanmedian(hd[others], axis=0)
        nh = float(np.hypot(*hv))
        v = p[i] - med
        dist[i] = float(np.hypot(*v))
        along[i] = float(v @ (hv / nh)) if nh > 0 else np.nan
    return dist, along


def feed_lag(raw: RawLap, cfg: TargetConfig = TargetConfig()) -> tuple[float, float]:
    """(feed_lag_s, peak correlation). Over windows of about cfg.window_s seconds (whole
    position-sample steps), the mean speed implied by the position path (path length / time)
    is compared with the mean car speed over the same window shifted by tau (from the
    integrated car speed), over a grid of tau; the maximising tau, corrected for the nominal
    lag, is the excess displacement of the position clock. Positive means the position stream
    is ahead of the car. Windows near a car-feed gap over 1 s, or with mean speeds below
    min_speed_ms, are not used."""
    if len(raw.pos_t) < 3 or len(raw.car_t) < 3:
        return float("nan"), float("nan")
    k = max(1, int(round(cfg.window_s / float(np.median(np.diff(raw.pos_t))))))
    if len(raw.pos_t) <= k + 1:
        return float("nan"), float("nan")
    ds = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(raw.x), np.diff(raw.y)))])
    t0, t1 = raw.pos_t[:-k], raw.pos_t[k:]
    dt = t1 - t0
    with np.errstate(invalid="ignore", divide="ignore"):
        vp = (ds[k:] - ds[:-k]) / dt
    ct = raw.car_t
    U = np.concatenate([[0.0], np.cumsum(0.5 * (raw.speed_ms[1:] + raw.speed_ms[:-1])
                                          * np.diff(ct))])
    gaps = np.flatnonzero(np.diff(ct) > 1.0)
    good = np.isfinite(vp) & (dt > 0)
    for g in gaps:
        good &= ~((t1 > ct[g] - cfg.lag_search_s) & (t0 < ct[g + 1] + cfg.lag_search_s))
    taus = np.arange(-cfg.lag_search_s, cfg.lag_search_s + 1e-9, cfg.lag_step_s)
    best, best_r = float("nan"), -np.inf
    for tau in taus:
        inside = good & (t0 + tau >= ct[0]) & (t1 + tau <= ct[-1])
        vc = (np.interp(t1[inside] + tau, ct, U) - np.interp(t0[inside] + tau, ct, U)) \
            / dt[inside]
        vv = vp[inside]
        keep = (vc > cfg.min_speed_ms) & (vv > cfg.min_speed_ms)
        if keep.sum() < cfg.min_pairs:
            continue
        a, b = vv[keep] - vv[keep].mean(), vc[keep] - vc[keep].mean()
        den = float(np.sqrt((a @ a) * (b @ b)))
        r = float(a @ b / den) if den > 0 else -np.inf
        if r > best_r:
            best, best_r = float(tau), r
    if not np.isfinite(best):
        return float("nan"), float("nan")
    # Car speed at car time c appears in the position feed at c + nominal_lag when the feed is
    # on time, so v_pos(t) ~ v_car(t - nominal_lag): tau = -nominal_lag. A stream AHEAD of the
    # car by delta shows the car's speed delta seconds early: tau = delta - nominal_lag.
    return best + cfg.nominal_lag_s, best_r


@dataclass(frozen=True)
class TargetLapIntegrity:
    """Integrity record of one target lap. Label-free fields may inform a future frozen
    policy; the interior_* fields are evaluation truth only."""

    anchor_dev_m: float
    max_drift_m: float
    min_support: float
    feed_lag_s: float
    lag_corr: float
    interior_dev_m: float
    interior_along_m: float          # signed along-track displacement at the worse of S1, S2
    flag_anchor: bool
    flag_kinematic: bool
    flag_consensus: bool
    flag_lag: bool
    truth_displaced: bool
    assessed: bool = False          # all four label-free statistics are defined
    truth_complete: bool = False    # the evaluation truth is defined at BOTH interior lines

    @property
    def flagged(self) -> bool:
        """Any label-free diagnostic flag (diagnostic only; never applied as an exclusion).
        A lap that is not `assessed` has no integrity pass, whatever this says."""
        return self.flag_anchor or self.flag_kinematic or self.flag_consensus or self.flag_lag


def target_lap_integrity(raws: list[RawLap], cfg: TargetConfig = TargetConfig(),
                         screen_cfg: ScreenConfig = ScreenConfig()) -> list[TargetLapIntegrity]:
    """Diagnostics for every lap of a session panel (each lap judged against the others)."""
    a_s, _ = event_displacement(raws, "t_start", screen_cfg.min_laps)
    a_e, _ = event_displacement(raws, "t_end", screen_cfg.min_laps)
    i1, al1 = event_displacement(raws, "t_s1", screen_cfg.min_laps)
    i2, al2 = event_displacement(raws, "t_s2", screen_cfg.min_laps)
    sup = consensus_support(raws, screen_cfg)
    out = []
    for k, r in enumerate(raws):
        use = used_samples(r, screen_cfg)
        d = window_drift(r, screen_cfg)
        fin_d = d[np.isfinite(d)]
        s = sup[k][use]
        fin_s = s[np.isfinite(s)]
        lag, rr = feed_lag(r, cfg)
        with np.errstate(invalid="ignore"):
            adev = float(np.fmax(a_s[k], a_e[k]))
            idev = float(np.fmax(i1[k], i2[k]))
        along = al1[k] if (np.isfinite(i1[k]) and (not np.isfinite(i2[k]) or i1[k] >= i2[k])) \
            else al2[k]
        mx = float(fin_d.max()) if len(fin_d) else float("nan")
        ms = float(fin_s.min()) if len(fin_s) else float("nan")
        out.append(TargetLapIntegrity(
            anchor_dev_m=adev, max_drift_m=mx, min_support=ms, feed_lag_s=lag, lag_corr=rr,
            interior_dev_m=idev, interior_along_m=float(along),
            flag_anchor=bool(np.isfinite(adev) and adev > cfg.anchor_flag_m),
            flag_kinematic=bool(np.isfinite(mx) and mx > cfg.drift_flag_m),
            flag_consensus=bool(np.isfinite(ms) and ms < cfg.support_flag),
            flag_lag=bool(np.isfinite(lag) and abs(lag) > cfg.lag_flag_s),
            truth_displaced=bool(np.isfinite(idev) and idev > cfg.truth_flag_m),
            assessed=bool(all(np.isfinite(v) for v in (adev, mx, ms, lag))),
            truth_complete=bool(np.isfinite(i1[k]) and np.isfinite(i2[k]))))
    return out


def wilson_interval(k: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    """Wilson score interval for a binomial proportion k/n (NaN for n = 0). Used for false-flag
    and sensitivity rates; laps share sessions and drivers, so per-session rates are reported
    beside it and this interval is descriptive, not a clustered CI."""
    if n == 0:
        return float("nan"), float("nan")
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return float(max(0.0, c - h)), float(min(1.0, c + h))
