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

from apex.corners.gaps import (
    GapPolicy,
    interp_supported,
    known_sequence,
    removed_between,
    speed_support,
)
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
                thr: EventThresholds = EventThresholds(), accel=None,
                gaps: GapPolicy | None = None) -> dict:
    """Descriptors of one lap in one zone. stations: registered station per car sample.

    gaps: None reproduces the published M04 rules exactly. A GapPolicy switches on the
    gap-aware rules of the M05 correction (26 Nov 2026), see _zone_events_gap_aware."""
    if gaps is not None:
        return _zone_events_gap_aware(tel, stations, zone, thr, accel, gaps)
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
    if not np.isfinite(v[i0:i1 + 1]).any():      # F7 (M05 correction): no measured speed
        out.update(status="no valid speed", n_samples=int(idx.size))
        return out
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


# ------------------------------------------------------------ gap-aware rules (M05, 26 Nov)
EVENT_SUPPORT = ("observed", "widened", "left-censored", "truncated", "ambiguous", "absent")


def _last_pair(K, hid, A, B, lo, X):
    """Last transition A -> B whose B sample is at or before index X (search from index lo),
    on the known-state sequence K with unobserved intervals hid.

    An observed pair (K[i] in A, K[i+1] in B) proves a transition inside it, so the true last
    one is not earlier than K[i]. Any unobserved interval after that pair and before X may
    hide a later A -> B, so the bracket's hi extends to the known sample after the last such
    interval. With no observed pair the event is 'ambiguous' if an unobserved interval lies in
    the window (a whole transition may be hidden) and 'absent' otherwise.
    Returns (support, lo_index, hi_index)."""
    n = len(K)
    pairs = [i for i in range(n - 1) if K[i] >= lo and K[i + 1] <= X and A[K[i]] and B[K[i + 1]]]
    unobs = [i for i in range(n - 1) if hid[i] and K[i + 1] > lo and K[i] < X]
    if not pairs:
        return ("ambiguous" if unobs else "absent"), None, None
    i = pairs[-1]
    lo_i, hi_i = int(K[i]), int(K[i + 1])
    widened = bool(hid[i])
    later = [j for j in unobs if j > i]
    if later:
        # a later transition can only lie before the reference X: clip to it
        hi_i = min(max(hi_i, int(K[later[-1] + 1])), int(X))
        widened = True
    return ("widened" if widened else "observed"), lo_i, hi_i


def _first_after(K, hid, B, start, end):
    """First known sample in state B after known sample `start` (index), up to index end.
    Bracket (previous known sample, that sample); its lo moves back to the start of the first
    unobserved interval after `start`, where an earlier B may be hidden.
    Returns (support, lo_index, hi_index)."""
    p0 = int(np.searchsorted(K, start))
    if p0 >= len(K) or K[p0] != start:
        return "ambiguous", None, None
    for i in range(p0 + 1, len(K)):
        if K[i] > end:
            break
        if B[K[i]]:
            unobs = [j for j in range(p0, i) if hid[j]]
            lo_i = int(K[unobs[0]]) if unobs else int(K[i - 1])
            return ("widened" if unobs else "observed"), lo_i, int(K[i])
    unobs = [j for j in range(p0, len(K) - 1) if hid[j] and K[j] < end]
    return ("ambiguous" if unobs else "absent"), None, None


def _feasible_start(ta, tb, notfull_t, sustain):
    """Is there a time tau in (ta, tb) whose sustain window [tau, tau + sustain] contains no
    KNOWN not-full sample? (Then a qualifying full-throttle run could start unobserved.)"""
    forb = sorted((q - sustain, q) for q in notfull_t if q >= ta - 1e-12 and q - sustain < tb)
    cur = ta
    for a, b in forb:
        if a > cur + 1e-9:
            return True
        cur = max(cur, b)
        if cur >= tb:
            return False
    return cur < tb - 1e-9


def _sustained_full(t, K, hid, full, im, hi_i, sustain, t_end=np.inf):
    """First VERIFIED sustained full-throttle start at or after the minimum (index im) and
    no later than the zone-end crossing time t_end.

    The required end is T = min(t_f + sustain, t_end); the start is 'truncated' when the zone
    ends first (as in M04, 'or to the zone end'). Verified: every known sample in [t_f, T]
    is full, the first known sample at or after T exists and is full (or lies exactly at T),
    and no unobserved interval lies between f and that sample (support = contiguous known
    samples within the cadence limit). A candidate that is not refuted (no known not-full
    sample in its window) but cannot be verified, and any unobserved interval after the
    minimum in which a qualifying run could start, are FEASIBLE earlier starts: the bracket's
    lo moves back to the known sample before the earliest of them.
    Returns (support, lo_index, hi_index)."""
    notfull_t = t[K][~full[K]]
    earliest = None
    for p in range(len(K)):
        f = int(K[p])
        if f < im:
            continue
        beyond = f > hi_i or t[f] > t_end
        # an unobserved interval ending at f (it may start before the minimum; only its part
        # after the minimum counts) can hide a qualifying start (Codex cycle 3 / verification)
        if p > 0 and hid[p - 1] and earliest is None and t[f] > t[im]:
            a = max(t[K[p - 1]], t[im])
            if np.isfinite(t_end) and t[f] > t_end:
                # straddles the zone end: a truncated run needs no known sample inside it
                feasible = a < t_end
            else:
                b = min(t[f], t[hi_i]) if beyond else t[f]
                feasible = a < b and _feasible_start(a, b, notfull_t, sustain)
            if feasible:
                earliest = int(K[p - 1])
        if beyond:
            break
        if not full[f]:
            continue
        T = min(t[f] + sustain, t_end)
        truncated = t[f] + sustain > t_end
        win = [q for q in range(p, len(K)) if t[K[q]] <= T]
        if any(not full[K[q]] for q in win):
            continue                                 # refuted, as in M04
        e = next((q for q in range(p, len(K)) if t[K[q]] >= T), None)
        verified = (e is not None and not any(hid[q] for q in range(p, e))
                    and (bool(full[K[e]]) or t[K[e]] == T))
        if not verified:
            if earliest is None:
                earliest = int(K[p - 1]) if p > 0 else f
            continue
        if p == 0:
            return "absent", None, None
        lo = earliest if earliest is not None else int(K[p - 1])
        tags = []
        if f == im:
            tags.append("left-censored")
        if truncated:
            tags.append("truncated")
        if not tags:
            tags.append("widened" if (earliest is not None or hid[p - 1]) else "observed")
        return "+".join(tags), lo, f
    return ("ambiguous" if earliest is not None else "absent"), None, None


def _zone_events_gap_aware(tel: LapTelemetry, stations, zone: CornerZone,
                           thr: EventThresholds, accel, gp: GapPolicy) -> dict:
    """zone_events with the gap-aware rules of the M05 correction (26 Nov 2026).

    Same definitions as zone_events, with these differences, which matter only where car
    samples were removed (drop_samples), a throttle value is out of range, or two known
    samples are further apart than gp.max_dt_s:
      * transitions are found on each channel's known-state sequence; a bracket may span
        unobserved data when its ends have opposite states, and it is WIDENED wherever an
        unobserved interval could hide a superseding transition (_last_pair, _first_after);
        an event that could be wholly hidden is 'ambiguous' (NaN), never 'absent';
      * out-of-range throttle is unknown, never 0 % and never 'not full';
      * sustained full throttle needs verified contiguous support (_sustained_full);
      * speeds read at a station or a time (exit reference, zone end, 1 s acceleration
        endpoint) are NaN when their bracketing samples straddle removed or invalid data;
        exact sample hits are kept;
      * the minimum-speed location extends to the full neighbouring station across a gap,
        and the three-point fit needs contiguous neighbours;
      * deceleration onset is [min lo, min hi] of lift and brake on, and is ambiguous if
        either is; the approach maximum and peak deceleration then are NaN;
      * time shares use only observed intervals.
    Each event carries an '<event>_support' column (EVENT_SUPPORT); diagnostics describe the
    removed data in the zone. Without removed samples, invalid throttle or long intervals the
    result equals zone_events without a policy.
    """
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
    v = np.where(sus, np.nan, tel.speed_kmh)
    if not np.isfinite(v[i0:i1 + 1]).any():
        out.update(status="no valid speed", n_samples=int(idx.size))
        return out
    ra = removed_between(tel)
    th_ok = np.asarray(tel.throttle_valid, dtype=bool)
    th = np.where(th_ok, tel.throttle_pct, np.nan)
    full = th_ok & (np.nan_to_num(th, nan=-1.0) >= thr.full_throttle_pct)
    below = th_ok & (np.nan_to_num(th, nan=np.inf) < thr.pickup_pct)
    br = np.asarray(tel.brake, dtype=bool)
    Kb, hb = known_sequence(t, np.ones(n, bool), ra, gp.max_dt_s)
    Kt, ht = known_sequence(t, th_ok, ra, gp.max_dt_s)
    F, okF = speed_support(v, ra)
    out.update(status="ok", n_samples=int(idx.size),
               max_gap_s=float(np.max(np.diff(t[lo_i:hi_i + 1]))))
    out["removed_intervals"] = int(ra[lo_i:hi_i].sum())

    # minimum speed (sampled); location bracket half-way to contiguous neighbours, to the
    # full neighbouring station across removed / invalid data
    seg = v[i0:i1 + 1]
    out["suspect_samples"] = int(sus[i0:i1 + 1].sum())
    vmin = float(np.nanmin(seg))
    tied = i0 + np.flatnonzero(seg == vmin)
    im, il = int(tied[0]), int(tied[-1])
    left_ok = im > 0 and not ra[im - 1] and np.isfinite(v[im - 1])
    right_ok = il < n - 1 and not ra[il] and np.isfinite(v[il + 1])
    out["min_speed_kmh"] = vmin
    out["min_speed_tied_samples"] = int(tied.size)
    out["min_speed_parabola_kmh"] = (_parabola_min(t[im - 1:im + 2], v[im - 1:im + 2])
                                     if 0 < im < n - 1 and tied.size == 1 and left_ok
                                     and right_ok else vmin)
    if im > 0 and np.isfinite(s[im - 1]):
        lo_m = 0.5 * (s[im - 1] + s[im]) if left_ok else s[im - 1]
    else:
        lo_m = s[im]
    if il < n - 1 and np.isfinite(s[il + 1]):
        hi_m = 0.5 * (s[il] + s[il + 1]) if right_ok else s[il + 1]
    else:
        hi_m = s[il]
    out.update(min_speed_lo_m=float(lo_m), min_speed_hi_m=float(hi_m),
               min_speed_m=float(0.5 * (s[im] + s[il])), min_speed_t=float(t[im]),
               gear_at_min=int(tel.gear[im]), min_gear=int(tel.gear[i0:i1 + 1].min()))
    out["min_gap_adjacent"] = bool(not left_ok or not right_ok)

    def put(prefix, support, a, b):
        out[f"{prefix}_support"] = support
        if a is None:
            out.update(_nan_bracket(prefix))
        else:
            out.update(_bracket(prefix, s, t, a, b))

    # deceleration onset: final lift (full -> not full) and final brake on (off -> on)
    lift = _last_pair(Kt, ht, full, th_ok & ~full, lo_i, im)
    put("lift", *lift)
    bon = _last_pair(Kb, hb, ~br, br, lo_i, im)
    put("brake_on", *bon)
    out["braked"] = bool(np.any(br[lo_i:im + 1]))
    if bon[1] is not None:
        # The release after the LAST onset follows the last known ON sample at or before the
        # (possibly widened) onset hi: whether the last onset is the observed one or a hidden
        # later one, the brake is on at that sample, and a release before it would need a
        # later re-application. Searching from an OFF sample (the widened hi can be one)
        # would bracket a release between two OFF samples (Codex cycle 2).
        obs_hi = int(Kb[int(np.searchsorted(Kb, bon[1])) + 1])
        start = max(int(k) for k in Kb if obs_hi <= k <= bon[2] and br[k])
        boff = _first_after(Kb, hb, ~br, start, hi_i)
        # ...and if the onset bracket was widened, the final onset may be a hidden later
        # pulse (OFF -> ON -> OFF in an unobserved interval), whose release can lie as late as
        # the first known OFF at or after the widened onset hi (Codex cycle 3)
        if boff[1] is not None and bon[2] > obs_hi:
            late = next((int(k) for k in Kb if bon[2] <= k <= hi_i and not br[k]), None)
            if late is None:
                boff = ("ambiguous", None, None)
            elif late > boff[2]:                 # relabel only if the bracket really grows
                boff = ("widened", boff[1], late)
        put("brake_off", *boff)
        if boff[1] is not None:
            on_lo, on_hi, off_lo, off_hi = bon[1], bon[2], boff[1], boff[2]
            out["brake_samples"] = int(np.sum(br[on_hi:off_lo + 1]))
            out["brake_duration_lo_s"] = float(max(0.0, t[off_lo] - t[on_hi]))
            out["brake_duration_hi_s"] = float(t[off_hi] - t[on_lo])
    else:
        put("brake_off", "absent" if bon[0] == "absent" else "ambiguous", None, None)
    comp = {"lift": lift, "brake_on": bon}
    if any(c[0] == "ambiguous" for c in comp.values()):
        i_dec, dec_support, kind = None, "ambiguous", "ambiguous"
        out.update(_nan_bracket("decel_onset"))
    else:
        cands = [(c[1], rank, p) for rank, (p, c) in enumerate(comp.items())
                 if c[1] is not None]
        if cands:
            i_dec, _, kind = min(cands)
            his = [c[2] for c in comp.values() if c[1] is not None]
            out.update(_bracket("decel_onset", s, t, i_dec, min(his)))
            dec_support = ("observed" if all(c[0] in ("observed", "absent")
                                             for c in comp.values()) else "widened")
        else:
            i_dec, dec_support, kind = im, "absent", "none"
            out.update(_nan_bracket("decel_onset"))
    out["decel_onset_support"] = dec_support
    out["decel_kind"] = kind

    # full throttle (verified sustain) and the last pickup before it
    fin_s = np.isfinite(s)
    o_s = np.argsort(s[fin_s], kind="stable")
    s_ord, t_ord = s[fin_s][o_s], t[fin_s][o_s]
    t_end = (float(np.interp(zone.end_m, s_ord, t_ord)) if s_ord[0] <= zone.end_m <= s_ord[-1]
             else np.inf)                       # time the car crosses the zone end
    ft = _sustained_full(t, Kt, ht, full, im, hi_i, thr.sustain_s, t_end)
    put("full_throttle", *ft)
    if ft[1] is not None:
        start = min(i_dec, im) if i_dec is not None else im
        put("pickup", *_last_pair(Kt, ht, below, th_ok & ~below, start, ft[2]))
    else:
        put("pickup", ft[0] if ft[0] in ("ambiguous", "absent") else "ambiguous", None, None)

    # speeds
    if i_dec is None:
        out["entry_speed_max_kmh"] = np.nan
        out["entry_window_gaps"] = np.nan
    else:
        w = v[lo_i:max(i_dec, lo_i) + 1]
        out["entry_speed_max_kmh"] = float(np.nanmax(w)) if np.isfinite(w).any() else np.nan
        out["entry_window_gaps"] = int(ra[lo_i:max(i_dec, lo_i)].sum())
    out["straight_speed_max_kmh"] = float(np.nanmax(v[im:i1 + 1]))
    Fw = F[(F >= lo_i) & (F <= hi_i)]
    order = np.argsort(s[Fw], kind="stable")
    Fs = Fw[order]
    csum = np.concatenate([[0], np.cumsum(ra)])
    a_, b_ = np.minimum(Fs[:-1], Fs[1:]), np.maximum(Fs[:-1], Fs[1:])
    ok_s = (b_ - a_ == 1) & (csum[b_] - csum[a_] == 0)

    def v_at(sig):
        val, gap = interp_supported(s[Fs], v[Fs], ok_s, [sig])
        if np.isfinite(val[0]):
            return float(val[0]), "ok"
        return np.nan, ("bridged" if np.isfinite(gap[0]) else "outside")

    out["exit_ref_speed_kmh"], out["exit_ref_support"] = v_at(zone.exit_ref_m)
    out["end_speed_kmh"], out["end_speed_support"] = v_at(zone.end_m)
    t_w = t[im] + thr.accel_window_s
    if t_w <= t[hi_i]:
        val, gap = interp_supported(t[F], v[F], okF, [t_w])
        out["exit_accel_ms2"] = (float((val[0] - vmin) / 3.6 / thr.accel_window_s)
                                 if np.isfinite(val[0]) else np.nan)
        out["exit_accel_support"] = "ok" if np.isfinite(val[0]) else "bridged"
    else:
        out["exit_accel_ms2"], out["exit_accel_support"] = np.nan, "outside"
    if accel is not None and i_dec is not None and kind != "none":
        a = np.asarray(accel)[i_dec:im + 1]
        out["peak_decel_ms2"] = float(np.nanmin(a)) if np.isfinite(a).any() else np.nan
    else:
        out["peak_decel_ms2"] = np.nan

    # time shares over observed intervals only (zero-order hold within an interval)
    dt = np.diff(t[i0:i1 + 1])
    obs = ~ra[i0:i1] & (dt <= gp.max_dt_s)
    obs_t = obs & th_ok[i0:i1]
    out["full_throttle_valid_s"] = float(np.sum(dt * obs_t))
    out["brake_valid_s"] = float(np.sum(dt * obs))
    out["full_throttle_share"] = (float(np.sum(dt * obs_t * full[i0:i1])) /
                                  out["full_throttle_valid_s"]
                                  if out["full_throttle_valid_s"] > 0 else np.nan)
    out["brake_share"] = (float(np.sum(dt * obs * br[i0:i1])) / out["brake_valid_s"]
                          if out["brake_valid_s"] > 0 else np.nan)
    return out


def gap_aware_columns() -> list[str]:
    """Fixed column order of a gap-aware lap_zone_table (F7: same schema whatever the data)."""
    cols = ["driver", "lap_number", "zone_id", "zone", "status", "n_samples", "max_gap_s",
            "removed_intervals", "suspect_samples", "min_speed_kmh", "min_speed_tied_samples",
            "min_speed_parabola_kmh", "min_speed_lo_m", "min_speed_hi_m", "min_speed_m",
            "min_speed_t", "gear_at_min", "min_gear", "min_gap_adjacent"]
    for p in ("lift", "brake_on"):
        cols += [f"{p}_support", f"{p}_lo_m", f"{p}_hi_m", f"{p}_m", f"{p}_t_lo", f"{p}_t_hi"]
    cols += ["braked", "brake_off_support", "brake_off_lo_m", "brake_off_hi_m", "brake_off_m",
             "brake_off_t_lo", "brake_off_t_hi", "brake_samples", "brake_duration_lo_s",
             "brake_duration_hi_s", "decel_onset_lo_m", "decel_onset_hi_m", "decel_onset_m",
             "decel_onset_t_lo", "decel_onset_t_hi", "decel_onset_support", "decel_kind"]
    for p in ("full_throttle", "pickup"):
        cols += [f"{p}_support", f"{p}_lo_m", f"{p}_hi_m", f"{p}_m", f"{p}_t_lo", f"{p}_t_hi"]
    cols += ["entry_speed_max_kmh", "entry_window_gaps", "straight_speed_max_kmh",
             "exit_ref_speed_kmh", "exit_ref_support", "end_speed_kmh", "end_speed_support",
             "exit_accel_ms2", "exit_accel_support", "peak_decel_ms2", "full_throttle_valid_s",
             "brake_valid_s", "full_throttle_share", "brake_share"]
    return cols


def contiguous_acceleration(tel: LapTelemetry, ok=None) -> np.ndarray:
    """longitudinal_acceleration computed separately on each block of samples between removed
    intervals (gap-aware path): the local regression never spans removed data."""
    n = len(tel.car_t)
    ok = np.ones(n, bool) if ok is None else np.asarray(ok, bool)
    out = np.full(n, np.nan)
    cut = np.flatnonzero(removed_between(tel)) + 1
    for blk in np.split(np.arange(n), cut):
        b = blk[ok[blk]]
        if b.size:
            out[b] = longitudinal_acceleration(tel.car_t[b], tel.raw.speed_ms[b])
    return out


def lap_zone_table(tel: LapTelemetry, stations, zones, thr: EventThresholds = EventThresholds(),
                   gaps: GapPolicy | None = None) -> pd.DataFrame:
    ok = ~suspect_samples(tel)
    if gaps is None:
        accel = np.full(len(tel.car_t), np.nan)
        accel[ok] = longitudinal_acceleration(tel.car_t[ok], tel.raw.speed_ms[ok])
    else:
        accel = contiguous_acceleration(tel, ok)
    rows = [zone_events(tel, stations, z, thr, accel=accel, gaps=gaps) for z in zones]
    df = pd.DataFrame(rows)
    df.insert(0, "lap_number", tel.meta.get("lap_number"))
    df.insert(0, "driver", tel.meta.get("driver"))
    if gaps is not None:
        df = df.reindex(columns=gap_aware_columns())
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
