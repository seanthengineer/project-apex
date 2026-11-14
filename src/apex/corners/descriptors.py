"""Corner descriptors from measured channels, with explicit sampling brackets.

Every transition (lift, brake on/off, throttle pickup, full throttle) happens at an unknown
moment BETWEEN two car samples (~0.24 s apart, up to ~1 s). It is therefore reported as a
bracket [lo, hi] of registered stations (m): lo = last sample before the transition,
hi = first sample after it; mid = (lo + hi) / 2 is a convenience value only.

Definitions per zone (car samples whose registered station lies in [start, end]):
  minimum speed       lowest SAMPLED speed (km/h, 1 km/h quantisation). A parabola through
                      the minimum and its two neighbours (in time) gives a DERIVED estimate
                      of the between-sample minimum; the difference is a sampling indicator.
                      Its location is the reference for "corner" analysis, not a physical apex.
  deceleration onset  the earlier of
                        final lift  - last sample with throttle >= full_throttle_pct before
                                      the minimum, and the next sample;
                        brake on    - last off->on brake transition before the minimum
                                      (braking already active at the zone start: no onset).
  brake off           first brake=False sample after brake on.
  full throttle       first sample at/after the minimum with throttle >= full_throttle_pct
                      that stays there for sustain_s (or to the zone end).
  throttle pickup     last sample below pickup_pct between deceleration onset and full
                      throttle, and the next sample (start of the final throttle rise; it
                      may precede the minimum-speed sample).
  exit speed          speed INTERPOLATED (linearly in station) at the zone's common exit
                      reference station, and at the zone end (next braking region).
  exit acceleration   DERIVED: (v(t_min + accel_window_s) - v_min) / accel_window_s, m/s^2,
                      speed interpolated in time from measured samples.
  peak deceleration   DERIVED: most negative local-regression acceleration between
                      deceleration onset and the minimum (telemetry.longitudinal_acceleration).
Brake is a binary status: nothing here measures brake pressure, force or pedal travel.
Throttle is the throttle channel, not wheel torque. Out-of-range throttle values (>100 %)
are treated as missing.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from apex.corners.regions import CornerZone
from apex.corners.telemetry import LapTelemetry, longitudinal_acceleration, suspect_samples

STATION_EVENTS = ("decel_onset", "lift", "brake_on", "brake_off", "min_speed",
                  "pickup", "full_throttle")


@dataclass(frozen=True)
class EventThresholds:
    full_throttle_pct: float = 98.0
    pickup_pct: float = 20.0
    sustain_s: float = 0.5
    accel_window_s: float = 1.0


def _nan_bracket(prefix):
    return {f"{prefix}_lo_m": np.nan, f"{prefix}_hi_m": np.nan, f"{prefix}_m": np.nan,
            f"{prefix}_t_lo": np.nan, f"{prefix}_t_hi": np.nan}


def _bracket(prefix, s, t, i_lo, i_hi):
    lo, hi = float(s[i_lo]), float(s[i_hi])
    return {f"{prefix}_lo_m": lo, f"{prefix}_hi_m": hi, f"{prefix}_m": 0.5 * (lo + hi),
            f"{prefix}_t_lo": float(t[i_lo]), f"{prefix}_t_hi": float(t[i_hi])}


def _parabola_min(t3, v3):
    """Vertex value of the parabola through three points if it is a minimum inside them."""
    t3, v3 = np.asarray(t3, float), np.asarray(v3, float)
    A = np.column_stack([t3**2, t3, np.ones(3)])
    try:
        a, b, c = np.linalg.solve(A, v3)
    except np.linalg.LinAlgError:
        return float(v3[1])
    if a <= 0:
        return float(v3[1])
    tv = -b / (2 * a)
    if not (t3[0] <= tv <= t3[2]):
        return float(v3[1])
    return float(min(c - b * b / (4 * a), v3[1]))


def _time_share(t, mask, i0, i1):
    """Time-weighted share of [t[i0], t[i1]] where mask holds (zero-order hold)."""
    if i1 <= i0:
        return np.nan
    dt = np.diff(t[i0:i1 + 1])
    return float(np.sum(dt * mask[i0:i1])) / float(np.sum(dt))


def zone_events(tel: LapTelemetry, stations, zone: CornerZone,
                thr: EventThresholds = EventThresholds(), accel=None) -> dict:
    """Descriptors of one lap in one zone. stations: registered station per car sample."""
    s = np.asarray(stations, dtype=float)
    t = tel.car_t
    n = len(t)
    if len(s) != n:
        raise ValueError("stations must have one value per car sample")
    out = {"zone_id": zone.zone_id, "zone": zone.name}
    idx = np.flatnonzero(np.isfinite(s) & (s >= zone.start_m) & (s <= zone.end_m))
    if idx.size < 3:
        out.update(status="insufficient samples", n_samples=int(idx.size))
        return out
    i0, i1 = int(idx[0]), int(idx[-1])
    if idx.size != i1 - i0 + 1:
        out.update(status="non-contiguous registration", n_samples=int(idx.size))
        return out
    lo_i, hi_i = max(i0 - 1, 0), min(i1 + 1, n - 1)
    if not (np.isfinite(s[lo_i]) and np.isfinite(s[hi_i])):
        lo_i, hi_i = i0, i1
    sus = suspect_samples(tel)
    v = np.where(sus, np.nan, tel.speed_kmh)     # stale repeats are not measurements
    th = np.where(tel.throttle_valid, tel.throttle_pct, np.nan)
    full = np.nan_to_num(th, nan=-1.0) >= thr.full_throttle_pct
    br = tel.brake
    out.update(status="ok", n_samples=int(idx.size),
               max_gap_s=float(np.max(np.diff(t[lo_i:hi_i + 1]))))

    # minimum speed (sampled) and its location bracket (half-way to the neighbours)
    seg = v[i0:i1 + 1]
    out["suspect_samples"] = int(sus[i0:i1 + 1].sum())
    vmin = float(np.nanmin(seg))
    tied = i0 + np.flatnonzero(seg == vmin)
    im, il = int(tied[0]), int(tied[-1])
    out["min_speed_kmh"] = vmin
    out["min_speed_tied_samples"] = int(tied.size)
    out["min_speed_parabola_kmh"] = (_parabola_min(t[im - 1:im + 2], v[im - 1:im + 2])
                                     if 0 < im < n - 1 and tied.size == 1 else vmin)
    lo_m = 0.5 * (s[im - 1] + s[im]) if im > 0 and np.isfinite(s[im - 1]) else s[im]
    hi_m = 0.5 * (s[il] + s[il + 1]) if il < n - 1 and np.isfinite(s[il + 1]) else s[il]
    out.update(min_speed_lo_m=float(lo_m), min_speed_hi_m=float(hi_m),
               min_speed_m=float(0.5 * (s[im] + s[il])), min_speed_t=float(t[im]),
               gear_at_min=int(tel.gear[im]), min_gear=int(tel.gear[i0:i1 + 1].min()))

    # deceleration onset: final lift and brake on (before the minimum)
    pre_full = [k for k in range(lo_i, im + 1) if full[k]]
    if pre_full and pre_full[-1] < im:
        j = pre_full[-1]
        out.update(_bracket("lift", s, t, j, j + 1))
        search0 = j
    else:
        out.update(_nan_bracket("lift"))
        search0 = lo_i
    # final brake application: last off->on transition before the minimum (any earlier
    # dab is ignored; braking already active at the zone start has no observable onset)
    ons = [k for k in range(lo_i + 1, im + 1) if br[k] and not br[k - 1]]
    k_on = ons[-1] if ons else None
    out["braked"] = bool(np.any(br[lo_i:im + 1]))
    if k_on is not None:
        out.update(_bracket("brake_on", s, t, k_on - 1, k_on))
        k_off = next((k for k in range(k_on + 1, hi_i + 1) if not br[k]), None)
        if k_off is not None:
            out.update(_bracket("brake_off", s, t, k_off - 1, k_off))
            out["brake_samples"] = int(np.sum(br[k_on:k_off]))
            out["brake_duration_lo_s"] = float(t[k_off - 1] - t[k_on])
            out["brake_duration_hi_s"] = float(t[k_off] - t[k_on - 1])
        else:
            out.update(_nan_bracket("brake_off"))
    else:
        out.update(_nan_bracket("brake_on"))
        out.update(_nan_bracket("brake_off"))
    onset_idx = {"lift": search0 if pre_full and pre_full[-1] < im else None,
                 "brake_on": k_on - 1 if k_on is not None else None}
    # earliest transition wins; a tie in the same sample interval is reported as the lift
    cands = [(onset_idx[p], rank, p) for rank, p in enumerate(("lift", "brake_on"))
             if onset_idx[p] is not None]
    if cands:
        i_dec, _, kind = min(cands)
        for suf in ("lo_m", "hi_m", "m", "t_lo", "t_hi"):
            out[f"decel_onset_{suf}"] = out[f"{kind}_{suf}"]
        out["decel_kind"] = kind
    else:
        i_dec = im
        out.update(_nan_bracket("decel_onset"))
        out["decel_kind"] = "none"

    # full throttle and pickup (after the minimum)
    f_idx = None
    for f in range(im, hi_i + 1):
        if not full[f]:
            continue
        win = (t >= t[f]) & (t <= t[f] + thr.sustain_s)
        win[hi_i + 1:] = False
        if np.all(full[win]):
            f_idx = f
            break
    if f_idx is not None and f_idx > 0:
        out.update(_bracket("full_throttle", s, t, f_idx - 1, f_idx))
        below = [p for p in range(min(i_dec, im), f_idx)
                 if np.nan_to_num(th[p], nan=0.0) < thr.pickup_pct]
        if below:
            out.update(_bracket("pickup", s, t, below[-1], below[-1] + 1))
        else:
            out.update(_nan_bracket("pickup"))
    else:
        out.update(_nan_bracket("full_throttle"))
        out.update(_nan_bracket("pickup"))

    # speeds
    out["entry_speed_max_kmh"] = float(np.nanmax(v[lo_i:max(i_dec, lo_i) + 1]))
    out["straight_speed_max_kmh"] = float(np.nanmax(v[im:i1 + 1]))
    okv = np.isfinite(v[lo_i:hi_i + 1])
    order = np.argsort(s[lo_i:hi_i + 1][okv])
    ss, vv = s[lo_i:hi_i + 1][okv][order], v[lo_i:hi_i + 1][okv][order]

    def v_at(sig):
        return float(np.interp(sig, ss, vv)) if np.isfinite(sig) and ss[0] <= sig <= ss[-1] \
            else np.nan

    out["exit_ref_speed_kmh"] = v_at(zone.exit_ref_m)
    out["end_speed_kmh"] = v_at(zone.end_m)
    t_w = t[im] + thr.accel_window_s
    fin = np.isfinite(v)
    out["exit_accel_ms2"] = (float((np.interp(t_w, t[fin], v[fin]) - vmin) / 3.6
                                   / thr.accel_window_s)
                             if t_w <= t[hi_i] else np.nan)
    if accel is not None and out["decel_kind"] != "none":
        a = np.asarray(accel)[i_dec:im + 1]
        out["peak_decel_ms2"] = float(np.nanmin(a)) if np.isfinite(a).any() else np.nan
    else:
        out["peak_decel_ms2"] = np.nan
    out["full_throttle_share"] = _time_share(t, full, i0, i1)
    out["brake_share"] = _time_share(t, br, i0, i1)
    return out


def lap_zone_table(tel: LapTelemetry, stations, zones, thr: EventThresholds = EventThresholds()
                   ) -> pd.DataFrame:
    ok = ~suspect_samples(tel)
    accel = np.full(len(tel.car_t), np.nan)
    accel[ok] = longitudinal_acceleration(tel.car_t[ok], tel.raw.speed_ms[ok])
    rows = [zone_events(tel, stations, z, thr, accel=accel) for z in zones]
    df = pd.DataFrame(rows)
    df.insert(0, "lap_number", tel.meta.get("lap_number"))
    df.insert(0, "driver", tel.meta.get("driver"))
    return df


# ------------------------------------------------------------------- pair comparison
def compare_station_event(a: pd.DataFrame, b: pd.DataFrame, event: str) -> pd.DataFrame:
    """Compare one bracketed station event between laps A and B across methods.

    a, b: per-method descriptor tables with columns method, zone_id, <event>_lo_m/_hi_m/_m.
    diff_m = mid_A - mid_B (positive: A's event is further along the track, i.e. later).
    separated = the A and B brackets are disjoint under EVERY registration method, which
    is the only condition under which the order of the two events is reported as observed.
    """
    cols = ["method", "zone_id", f"{event}_lo_m", f"{event}_hi_m", f"{event}_m"]
    m = a[cols].merge(b[cols], on=["method", "zone_id"], suffixes=("_a", "_b"))
    m["diff_m"] = m[f"{event}_m_a"] - m[f"{event}_m_b"]
    m["disjoint"] = ((m[f"{event}_hi_m_a"] < m[f"{event}_lo_m_b"])
                     | (m[f"{event}_hi_m_b"] < m[f"{event}_lo_m_a"]))
    g = m.groupby("zone_id")
    res = pd.DataFrame({
        "diff_m_min": g["diff_m"].min(), "diff_m_max": g["diff_m"].max(),
        "all_methods_disjoint": g["disjoint"].all(),
        "n_methods": g["diff_m"].count(),
    }).reset_index()
    res["event"] = event
    return res
