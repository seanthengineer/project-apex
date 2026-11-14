"""Operational corner regions ("zones") on the station axis.

Definitions (all stations in metres on the shared reference, finish line = 0):

1. Speed events. Local minima of the reference speed profile v_ref(sigma) (median of
   calibration laps, km/h) whose topographic prominence is at least `prominence_kmh`.
   Prominence of a minimum = min(highest point between it and the nearest lower point to
   the left, same to the right) - its value; lap ends count as boundaries.
2. Zone boundaries. Between consecutive speed events, the station of the maximum of v_ref.
   The finish line is a forced boundary: the first zone starts at 0 and the last ends at L,
   because one timed lap provides no telemetry across the line into the next lap.
3. Reference apex station = station of the minimum of v_ref in the zone. This is the
   minimum-SPEED location of the median calibration lap, NOT a surveyed geometric apex.
4. Reference entry / exit stations (attach_reference_phases) = medians over calibration
   laps of the observed deceleration onset (final lift or brake) and full-throttle
   station. They split each zone into common phases shared by both compared laps:
      approach [start, entry) | entry [entry, apex) | exit [apex, exit) | straight [exit, end]
5. Names. Corner markers whose station lies in [entry - 30 m, exit + 30 m] name the zone
   (e.g. "T8-T12"); other markers inside the zone are listed as kinks on its straight.

These are operational, data-defined regions for comparison, not official corner limits.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class CornerZone:
    zone_id: int
    start_m: float
    end_m: float
    apex_ref_m: float          # station of minimum reference speed (not a geometric apex)
    v_min_ref_kmh: float
    v_start_ref_kmh: float
    v_end_ref_kmh: float
    prominence_kmh: float
    entry_ref_m: float = np.nan   # median deceleration onset (calibration laps)
    exit_ref_m: float = np.nan    # median full-throttle station (calibration laps)
    brake_fraction: float = np.nan  # share of calibration laps that brake in the zone
    name: str = ""
    corners: tuple = ()        # markers naming the zone
    kinks: tuple = ()          # other markers inside the zone

    @property
    def phases(self) -> dict:
        e = self.entry_ref_m if np.isfinite(self.entry_ref_m) else self.start_m
        x = self.exit_ref_m if np.isfinite(self.exit_ref_m) else self.apex_ref_m
        return {"approach": (self.start_m, e), "entry": (e, self.apex_ref_m),
                "exit": (self.apex_ref_m, x), "straight": (x, self.end_m)}

    def contains(self, sigma) -> np.ndarray:
        s = np.asarray(sigma, dtype=float)
        return (s >= self.start_m) & (s <= self.end_m)


def minima_prominence(v) -> np.ndarray:
    """Topographic prominence of every strict-or-plateau local minimum of v (NaN elsewhere).

    Endpoints are never minima. For plateaus the first index of the plateau is reported.
    """
    v = np.asarray(v, dtype=float)
    n = len(v)
    prom = np.full(n, np.nan)
    i = 1
    while i < n - 1:
        j = i
        while j + 1 < n - 1 and v[j + 1] == v[i]:
            j += 1
        if v[i - 1] > v[i] and v[j + 1] > v[i]:
            left = v[:i]
            lower = np.flatnonzero(left < v[i])
            lmax = left[lower[-1] + 1:].max() if lower.size else left.max()
            right = v[j + 1:]
            lower = np.flatnonzero(right < v[i])
            rmax = right[:lower[0]].max() if lower.size else right.max()
            prom[i] = min(lmax, rmax) - v[i]
        i = j + 1
    return prom


def define_zones(grid, v_ref, length: float, *, prominence_kmh: float = 15.0) -> list:
    grid = np.asarray(grid, dtype=float)
    v = np.asarray(v_ref, dtype=float)
    if grid.shape != v.shape or len(grid) < 3:
        raise ValueError("grid and v_ref must be equal-length arrays (>= 3 points)")
    if not np.all(np.diff(grid) > 0):
        raise ValueError("grid must be strictly increasing")
    if not np.all(np.isfinite(v)):
        raise ValueError("v_ref must be finite")
    prom = minima_prominence(v)
    mins = np.flatnonzero(np.nan_to_num(prom, nan=-1.0) >= prominence_kmh)
    if mins.size == 0:
        raise ValueError("no speed minimum reaches the prominence threshold")
    bounds = [0.0]
    for a, b in zip(mins[:-1], mins[1:]):
        k = a + int(np.argmax(v[a:b + 1]))
        bounds.append(float(grid[k]))
    bounds.append(float(length))
    zones = []
    for z, i in enumerate(mins):
        s0, s1 = bounds[z], bounds[z + 1]
        zones.append(CornerZone(
            zone_id=z + 1, start_m=s0, end_m=s1, apex_ref_m=float(grid[i]),
            v_min_ref_kmh=float(v[i]), v_start_ref_kmh=float(np.interp(s0, grid, v)),
            v_end_ref_kmh=float(np.interp(s1, grid, v)), prominence_kmh=float(prom[i])))
    return zones


def attach_reference_phases(zones: list, calib_events: pd.DataFrame, corners: pd.DataFrame,
                            *, name_margin_m: float = 30.0) -> list:
    """Add median entry/exit stations, brake fraction and names to zones.

    calib_events: one row per (calibration lap, zone) with columns zone_id, decel_onset_m,
    full_throttle_m, braked (bool) -- see descriptors.zone_events.
    corners: marker table with label and station_m.
    """
    out = []
    for z in zones:
        ev = calib_events[calib_events["zone_id"] == z.zone_id]
        entry = float(np.nanmedian(ev["decel_onset_m"])) if ev["decel_onset_m"].notna().any() \
            else np.nan
        exit_ = float(np.nanmedian(ev["full_throttle_m"])) if ev["full_throttle_m"].notna().any() \
            else np.nan
        frac = float(ev["braked"].mean()) if len(ev) else np.nan
        lo = (entry if np.isfinite(entry) else z.apex_ref_m) - name_margin_m
        # no full-throttle exit inside the zone: the whole remainder is corner
        hi = exit_ + name_margin_m if np.isfinite(exit_) else z.end_m
        inside = corners[(corners["station_m"] >= z.start_m) & (corners["station_m"] <= z.end_m)]
        naming = inside[(inside["station_m"] >= lo) & (inside["station_m"] <= hi)]
        if naming.empty and not inside.empty:
            naming = inside.iloc[[int(np.argmin(np.abs(inside["station_m"] - z.apex_ref_m)))]]
        names = tuple(naming["label"])
        kinks = tuple(lbl for lbl in inside["label"] if lbl not in names)
        name = (names[0] if len(names) == 1 else f"{names[0]}–{names[-1]}") if names \
            else f"Z{z.zone_id}"
        out.append(replace(z, entry_ref_m=entry, exit_ref_m=exit_, brake_fraction=frac,
                           name=name, corners=names, kinks=kinks))
    return out


def zones_frame(zones: list) -> pd.DataFrame:
    rows = []
    for z in zones:
        rows.append(dict(zone_id=z.zone_id, name=z.name, corners=" ".join(z.corners),
                         kinks=" ".join(z.kinks), start_m=z.start_m, entry_ref_m=z.entry_ref_m,
                         apex_ref_m=z.apex_ref_m, exit_ref_m=z.exit_ref_m, end_m=z.end_m,
                         length_m=z.end_m - z.start_m, v_start_ref_kmh=z.v_start_ref_kmh,
                         v_min_ref_kmh=z.v_min_ref_kmh, v_end_ref_kmh=z.v_end_ref_kmh,
                         prominence_kmh=z.prominence_kmh, brake_fraction=z.brake_fraction))
    return pd.DataFrame(rows)


def zone_of(zones: list, sigma: float):
    for z in zones:
        if z.start_m <= sigma <= z.end_m:
            return z
    return None
