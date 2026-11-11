"""Lap-level alignment eligibility and per-section telemetry quality.

Alignment eligibility deliberately has no lap-time (pace) criterion; pace belongs to the
later comparison-eligibility tier (docs/m02-validation-protocol.md section 4).
Section thresholds are provisional development values, derived in M02b from synthetic gap
sensitivity tests and to be frozen with the protocol.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from apex.alignment.method_e import StationTrack
from apex.alignment.types import RawLap


def alignment_eligibility(flags: dict, raw: RawLap, anchor_tol: float = 0.75):
    """Return (eligible, reasons). flags: is_accurate, deleted, track_status, pit_in, pit_out."""
    reasons = []
    if not flags.get("is_accurate", False):
        reasons.append("not IsAccurate")
    if flags.get("deleted", False):
        reasons.append("deleted")
    if str(flags.get("track_status", "")) != "1":
        reasons.append("track status not green throughout")
    if flags.get("pit_in", False) or flags.get("pit_out", False):
        reasons.append("pit in/out lap")
    a = raw.anchors
    events = [a.t_start, a.t_s1, a.t_s2, a.t_end]
    if not all(np.isfinite(events)):
        reasons.append("missing official timing event")
    else:
        near = [np.min(np.abs(raw.pos_t - t)) <= anchor_tol for t in events]
        if not all(near):
            reasons.append(f"no position sample within {anchor_tol} s of a timing event")
    if raw.meta.get("pos_zero_rows_in_lap", 0) or raw.meta.get("car_zero_rows_in_lap", 0):
        reasons.append("zero-filled samples inside lap")
    return (len(reasons) == 0), reasons


@dataclass(frozen=True)
class SectionThresholds:
    """Provisional. Gap rules are in seconds: in the M02b synthetic study the section-time
    error scaled with unsampled duration (~0.05 s/s^2 * D^2), not with unsampled metres."""

    margin_m: float = 50.0
    gap_warn_s: float = 0.6
    gap_fail_s: float = 1.5
    k_gap: float = 0.05          # s per s^2: empirical gap-error coefficient (synthetic)
    min_pos_samples: int = 2
    resid_ratio_fail: float = 3.0


def _largest_gap(stations, a, b):
    inside = np.sort(stations[(stations > a) & (stations < b)])
    return float(np.max(np.diff(np.concatenate([[a], inside, [b]]))))


def _largest_time_gap(times, t_a, t_b):
    """Largest interval without a sample that overlaps [t_a, t_b] (s)."""
    times = np.sort(times)
    i0 = max(np.searchsorted(times, t_a) - 1, 0)
    i1 = min(np.searchsorted(times, t_b) + 1, len(times))
    seg = times[i0:i1]
    if len(seg) < 2:
        return float(t_b - t_a)
    return float(np.max(np.diff(seg)))


def section_quality(raw: RawLap, track: StationTrack, s1: float, s2: float,
                    th: SectionThresholds = SectionThresholds()) -> dict:
    """Quality of one lap over the section [s1, s2] (reference stations, m)."""
    a, b = s1 - th.margin_m, s2 + th.margin_m
    car_s = track.station_at(raw.car_t)
    pos_s = track.station_at(raw.pos_t)
    out = {"car_gap_m": _largest_gap(car_s, a, b), "pos_gap_m": _largest_gap(pos_s, a, b),
           "n_pos": int(np.sum((pos_s >= s1) & (pos_s <= s2)))}
    t_a, t_b = (np.interp(x, track._sig_mono, track.t) for x in (a, b))
    out["car_gap_s"] = _largest_time_gap(raw.car_t, t_a, t_b)
    out["pos_gap_s"] = _largest_time_gap(raw.pos_t, t_a, t_b)
    out["gap_s"] = _largest_time_gap(np.concatenate([raw.car_t, raw.pos_t]), t_a, t_b)
    out["gap_sd_s"] = th.k_gap * out["gap_s"] ** 2
    if track.covers([s1, s2]):
        out["model_sd_s"] = track.section_time(s1, s2)[1] if track.cov is not None else np.nan
    else:
        out["model_sd_s"] = np.nan
    out["section_sd_s"] = float(np.hypot(out["model_sd_s"], out["gap_sd_s"]))
    r = track.residuals
    if r:
        m = (r["sigma_obs"] >= a) & (r["sigma_obs"] <= b)
        ratio = r["resid"][m] / r["s_eff"][m]
        out["resid_ratio_rms"] = float(np.sqrt(np.mean(ratio**2))) if m.any() else np.nan
    else:
        out["resid_ratio_rms"] = np.nan
    seg = (track.sigma >= a) & (track.sigma <= b)
    out["monotone"] = bool(np.all(np.diff(track.sigma[seg]) > 0)) if seg.sum() > 1 else False

    failed, warned = [], []
    for key in ("gap", "car_gap", "pos_gap"):
        g = out[f"{key}_s"]
        if g > th.gap_fail_s:
            failed.append(key)
        elif g > th.gap_warn_s:
            warned.append(key)
    if out["n_pos"] < 1:
        failed.append("pos_support")
    elif out["n_pos"] < th.min_pos_samples:
        warned.append("pos_support")
    if np.isfinite(out["resid_ratio_rms"]) and out["resid_ratio_rms"] > th.resid_ratio_fail:
        failed.append("residual")
    if not out["monotone"]:
        failed.append("monotone")
    out["failed"], out["warned"] = failed, warned
    out["status"] = "fail" if failed else ("warn" if warned else "pass")
    return out
