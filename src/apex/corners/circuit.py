"""Shared circuit representation: reference line, markers on stations, reference profile.

Coordinates
  x, y      metres in the FastF1 position-data frame (provider units 1/10 m, divided by 10).
            FastF1 positions appear to follow a common model path (M02a), so the reference
            line is a shared TRACK REFERENCE, not a measured racing line of any car.
  sigma     station, metres of arc length along the reference line, finish line = 0
            (apex.alignment.session.build_session_reference, calibration laps only).
  display   x, y rotated by the provider's map rotation for plotting only.

Corner markers (T1, T2, ...) and marshal-sector markers are projected onto the reference.
The reference speed profile is the median, over calibration laps, of each lap's measured
speed interpolated onto a station grid (a derived summary used only to define regions).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from apex.alignment.geometry import ReferenceLine
from apex.alignment.method_e import LineStations


@dataclass(frozen=True)
class CircuitModel:
    ref: ReferenceLine
    lines: LineStations
    corners: pd.DataFrame            # label, number, letter, x_m, y_m, station_m, offset_m
    marshal_sectors: pd.DataFrame    # label, number, station_m, offset_m
    grid: np.ndarray                 # station grid of the reference profile (m)
    profile_kmh: np.ndarray          # median calibration speed on the grid (km/h)
    profile_n: np.ndarray            # number of laps contributing at each grid point
    rotation_deg: float = 0.0
    info: dict = field(default_factory=dict)

    @property
    def length(self) -> float:
        return self.ref.length

    def xy(self, sigma) -> np.ndarray:
        return self.ref.point_at(np.atleast_1d(sigma))

    def display_xy(self, sigma=None) -> np.ndarray:
        pts = self.ref.xy if sigma is None else self.xy(sigma)
        return rotate_xy(pts, self.rotation_deg)


def rotate_xy(xy, angle_deg: float) -> np.ndarray:
    """Rotate points counter-clockwise by angle_deg about the origin (display only)."""
    a = np.deg2rad(angle_deg)
    R = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
    return np.asarray(xy, dtype=float) @ R.T


def locate_markers(ref: ReferenceLine, markers: pd.DataFrame,
                   max_offset_m: float = 150.0) -> pd.DataFrame:
    """Add station_m and offset_m (signed distance from the reference) to a marker table.

    Markers are provider points, not surveyed corner geometry (at Baku 2026 they lie within
    1.7 m of the reference). A marker further than max_offset_m from the reference is an
    error (wrong circuit or coordinate frame).
    """
    out = markers.copy()
    if out.empty:
        out["station_m"], out["offset_m"] = [], []
        return out
    s, n = ref.project_window(out["x_m"].to_numpy(float), out["y_m"].to_numpy(float))
    out["station_m"], out["offset_m"] = s, n
    bad = np.abs(n) > max_offset_m
    if bad.any():
        raise ValueError(f"markers too far from the reference: {list(out.loc[bad, 'label'])}")
    return out.sort_values("station_m", kind="stable").reset_index(drop=True)


def reference_profile(stations_list, speeds_list, grid, *, min_laps: int = 3,
                      max_gap_m: float = 60.0, removed_list=None):
    """Median speed (km/h) on the grid over laps, with the per-point lap count.

    stations_list[i], speeds_list[i]: registered car-sample stations (m) and measured speeds
    (km/h) of calibration lap i. Each lap is linearly interpolated onto the grid; points in
    a sampling gap longer than max_gap_m are excluded for that lap.
    removed_list (opt-in, M07): per lap, apex.corners.gaps.removed_between flags; grid points
    across removed samples are then excluded for that lap (never bridged).
    """
    from apex.corners.registration import resample_on_stations

    if len(stations_list) == 0:
        raise ValueError("no calibration laps for the reference profile")
    removed_list = removed_list or [None] * len(stations_list)
    M = np.vstack([resample_on_stations(s, v, grid, max_gap_m=max_gap_m, removed_after=ra)
                   for s, v, ra in zip(stations_list, speeds_list, removed_list)])
    n = np.sum(np.isfinite(M), axis=0)
    with np.errstate(all="ignore"):
        med = np.nanmedian(np.where(n[None, :] > 0, M, 0.0), axis=0)
    med[n < min_laps] = np.nan
    if np.isnan(med).any():
        good = np.isfinite(med)
        if good.sum() < 2:
            raise ValueError("reference profile has too few supported grid points")
        med = np.interp(grid, grid[good], med[good])
    return med, n


def marshal_sector_spans(ms: pd.DataFrame, length: float, *, widen: bool = True) -> pd.DataFrame:
    """Station span of each marshal sector from its marker and the next one.

    The provider does not document whether a marker is a sector's start or a label point,
    so with widen=True a sector spans from the PREVIOUS marker to the NEXT marker (a
    conservative envelope). Spans may wrap past the finish line (end > length).
    """
    ms = ms.sort_values("station_m", kind="stable").reset_index(drop=True)
    s = ms["station_m"].to_numpy(float)
    k = len(s)
    rows = []
    for i in range(k):
        start = s[i - 1] - (length if i == 0 else 0.0) if widen else s[i]
        end = s[(i + 1) % k] + (length if i + 1 >= k else 0.0)
        rows.append(dict(label=ms.loc[i, "label"], number=int(ms.loc[i, "number"]),
                         start_m=float(start), end_m=float(end)))
    return pd.DataFrame(rows)
