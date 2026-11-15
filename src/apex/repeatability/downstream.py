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


def speed_at(stations, speed_kmh, targets, *, max_dist_m: float = 60.0):
    """(speed km/h, distance to nearest sample m) at each target station.

    stations, speed_kmh: one value per car sample (NaN allowed; dropped). Targets outside
    the sampled range or farther than max_dist_m from any sample give NaN speed.
    """
    s = np.asarray(stations, float)
    v = np.asarray(speed_kmh, float)
    ok = np.isfinite(s) & np.isfinite(v)
    s, v = s[ok], v[ok]
    targets = np.atleast_1d(np.asarray(targets, float))
    if s.size < 2:
        return np.full(targets.shape, np.nan), np.full(targets.shape, np.nan)
    o = np.argsort(s)
    s, v = s[o], v[o]
    near = np.array([np.min(np.abs(s - t)) for t in targets])
    val = np.interp(targets, s, v)
    bad = (targets < s[0]) | (targets > s[-1]) | (near > max_dist_m)
    val[bad] = np.nan
    return val, near


def classify_profile(seps, *, supported=None) -> str:
    """Classify separations along increasing distance after exit (index 0 = the exit).

    seps: +1 / -1 / 0 per station (NaN = unsupported, ignored).
      reverses   separated in one direction at some station and in the other at another
      persists   separated at the exit and, in the same direction, at every supported station
      persists-intermittent  separated at the exit and the furthest station, not in between
      fades      separated at the exit, not separated at the furthest supported station
      emerges    not separated at the exit, separated (one direction) at some later station
      unresolved never separated
    """
    s = np.asarray(seps, float)
    if supported is not None:
        s = np.where(np.asarray(supported, bool), s, np.nan)
    fin = np.flatnonzero(np.isfinite(s))
    if fin.size == 0:
        return "unsupported"
    s = s[fin]
    first = s[0]
    if np.any(s == 1) and np.any(s == -1):
        return "reverses"
    if first != 0:
        if np.all(s == first):
            return "persists"
        return "fades" if s[-1] == 0 else "persists-intermittent"
    return "emerges" if np.any(s != 0) else "unresolved"
