"""Corner exit to the following straight (protocol section 6).

Zones qualify for downstream analysis from REFERENCE geometry only: the straight phase from
the zone's reference exit (median calibration full-throttle station) to the zone end must
be at least `min_straight_m` long. Downstream stations are exit + d for pre-set offsets d,
keeping only stations at least `margin_m` before the zone end (the next braking region).

Speed at a station is interpolated linearly in station between the two neighbouring
MEASURED samples (stale samples excluded upstream). The distance to the nearest real sample
is returned; a station with no sample within `max_dist_m` is unsupported (NaN).
"""

from __future__ import annotations

import numpy as np

OFFSETS_M = (0.0, 50.0, 100.0, 200.0, 400.0, 800.0)


def downstream_zones(zones, *, min_straight_m: float = 300.0):
    return [z for z in zones if np.isfinite(z.exit_ref_m)
            and (z.end_m - z.exit_ref_m) >= min_straight_m]


def downstream_stations(zone, offsets=OFFSETS_M, *, margin_m: float = 50.0):
    """[(d, station)] for offsets that stay margin_m before the zone end."""
    if not np.isfinite(zone.exit_ref_m):
        return []
    return [(float(d), float(zone.exit_ref_m + d)) for d in offsets
            if zone.exit_ref_m + d <= zone.end_m - margin_m]


def speed_at(stations, speed_kmh, targets, *, max_dist_m: float = 60.0, removed_after=None,
             return_support: bool = False, max_bracket_m: float | None = None):
    """(speed km/h, distance to nearest sample m) at each target station.

    stations, speed_kmh: one value per car sample (NaN allowed; dropped). Targets outside
    the sampled range or farther than max_dist_m from any sample give NaN speed.

    removed_after (M05 correction, 26 Nov 2026; opt-in): one bool per interval between
    consecutive car samples in TIME order (apex.corners.gaps.removed_between). With it, a
    target is supported only if its two bracketing samples are time-adjacent finite samples
    with nothing removed between them (exact sample hits are always supported); otherwise its
    speed is NaN ("bridged"). max_bracket_m optionally also rejects brackets wider than that
    (a sensitivity check on natural sampling gaps; "spacing"). With return_support the result
    is (speed, nearest, bracket spacing m, support label per target).
    """
    s_all = np.asarray(stations, float)
    v_all = np.asarray(speed_kmh, float)
    targets = np.atleast_1d(np.asarray(targets, float))
    ok = np.isfinite(s_all) & np.isfinite(v_all)
    s, v = s_all[ok], v_all[ok]
    if removed_after is None:
        if s.size < 2:
            return np.full(targets.shape, np.nan), np.full(targets.shape, np.nan)
        o = np.argsort(s)
        s, v = s[o], v[o]
        near = np.array([np.min(np.abs(s - t)) for t in targets])
        val = np.interp(targets, s, v)
        bad = (targets < s[0]) | (targets > s[-1]) | (near > max_dist_m)
        val[bad] = np.nan
        return val, near
    from apex.corners.gaps import interp_supported

    nan = np.full(targets.shape, np.nan)
    if s.size == 0:
        sup = np.array(["outside"] * targets.size, dtype=object)
        return (nan, nan.copy(), nan.copy(), sup) if return_support else (nan, nan.copy())
    F = np.flatnonzero(ok)                       # time order of the finite samples
    o = np.argsort(s_all[F], kind="stable")
    Fs = F[o]
    ra = np.asarray(removed_after, bool)
    csum = np.concatenate([[0], np.cumsum(ra)])
    a, b = np.minimum(Fs[:-1], Fs[1:]), np.maximum(Fs[:-1], Fs[1:])
    pair_ok = (b - a == 1) & (csum[b] - csum[a] == 0)
    if max_bracket_m is not None:
        spacing_ok = np.diff(s_all[Fs]) <= max_bracket_m
    else:
        spacing_ok = np.ones(len(pair_ok), bool)
    val, gap = interp_supported(s_all[Fs], v_all[Fs], pair_ok & spacing_ok, targets)
    near = np.array([np.min(np.abs(s_all[Fs] - t)) for t in targets])
    sup = np.empty(targets.size, dtype=object)
    for i, (x, g) in enumerate(zip(val, gap)):
        if not np.isfinite(g):
            sup[i] = "outside"
        elif not np.isfinite(x):
            j = np.searchsorted(s_all[Fs], targets[i]) - 1
            sup[i] = "bridged" if not pair_ok[j] else "spacing"
        else:
            sup[i] = "ok"
    far = near > max_dist_m
    val[far] = np.nan
    sup[far & (sup == "ok")] = "far"
    return (val, near, gap, sup) if return_support else (val, near)


def classify_profile(seps, *, supported=None, require_exit: bool = False) -> str:
    """Classify separations along increasing distance after exit (index 0 = the exit).

    seps: +1 / -1 / 0 per station (NaN = unsupported, ignored).
      reverses   separated in one direction at some station and in the other at another
      persists   separated at the exit and, in the same direction, at every supported station
      persists-intermittent  separated at the exit and the furthest station, not in between
      fades      separated at the exit, not separated at the furthest supported station
      emerges    not separated at the exit, separated (one direction) at some later station
      unresolved never separated

    require_exit (M05 correction, 26 Nov 2026; opt-in): the exit station (index 0) must be
    supported for any exit-relative class; otherwise "exit-unsupported". Without it the first
    supported station is treated as the exit, as published.
    """
    s = np.asarray(seps, float)
    if supported is not None:
        s = np.where(np.asarray(supported, bool), s, np.nan)
    fin = np.flatnonzero(np.isfinite(s))
    if fin.size == 0:
        return "unsupported"
    if require_exit and not np.isfinite(s[0]):
        return "exit-unsupported"
    s = s[fin]
    first = s[0]
    if np.any(s == 1) and np.any(s == -1):
        return "reverses"
    if first != 0:
        if np.all(s == first):
            return "persists"
        return "fades" if s[-1] == 0 else "persists-intermittent"
    return "emerges" if np.any(s != 0) else "unresolved"
