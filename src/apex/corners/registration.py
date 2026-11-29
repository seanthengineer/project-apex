"""Comparison coordinate: register each lap's samples to stations on a shared reference.

Station sigma (m) is arc length along the session reference line (finish line = 0), built
by apex.alignment.session from calibration laps. Each registration method returns a
reconstructed StationTrack sigma(t) (an ESTIMATE, not a measurement):

  B       speed-integrated distance rescaled so the official finish lands on the reference
          length (the familiar "distance" axis; anchored at lap start and finish only)
  C       projected position samples smoothed in time (no timing anchors)
  D       C plus a piecewise-linear clock correction through the official S1/S2/finish
          events (best real-data accuracy at withheld timing lines in M02b, Suzuka)
  E-path  Method E with the path term (best on M02b synthetic data; -23 ms S2 bias and
          under-stated uncertainty on Suzuka)

Car samples are placed at sigma(t_car + lag): the car feed is treated as describing the
car `lag` seconds after its timestamp (M02a estimate 0.09 s, as in apex.alignment).
None of these methods is validated between official timing lines; the spread between
methods is reported as a registration-sensitivity indicator, not as an error bound.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np

from apex.alignment.baselines import method_b, method_c, method_d
from apex.alignment.geometry import ReferenceLine
from apex.alignment.method_e import LineStations, MethodEConfig, StationTrack, fit_method_e
from apex.corners.telemetry import LapTelemetry

PRIMARY_METHOD = "D"
METHODS = ("B", "C", "D", "E-path")

# E-path configuration: M02b defaults with the Suzuka cross-validated lam_c = 1e7
# (development selection, M02b report section 6.4). The library default is unchanged.
DEFAULT_CONFIG = MethodEConfig(path_model=True, lam_c=1e7)


def register(tel: LapTelemetry, ref: ReferenceLine, lines: LineStations, method: str,
             cfg: MethodEConfig = DEFAULT_CONFIG) -> StationTrack:
    raw = tel.raw
    if method == "B":
        return method_b(raw, ref, lines, cfg)
    if method == "C":
        return method_c(raw, ref, lines, cfg)
    if method == "D":
        return method_d(raw, ref, lines, cfg)
    if method == "E-path":
        return fit_method_e(raw, ref, lines, replace(cfg, path_model=True, compute_cov=False))
    raise ValueError(f"unknown registration method {method!r}; expected one of {METHODS}")


def register_all(tel: LapTelemetry, ref: ReferenceLine, lines: LineStations,
                 methods=METHODS, cfg: MethodEConfig = DEFAULT_CONFIG) -> dict:
    return {m: register(tel, ref, lines, m, cfg) for m in methods}


def stations_at(track: StationTrack, t) -> np.ndarray:
    """Station at session times t; NaN outside the reconstructed coverage (no clamping)."""
    t = np.asarray(t, dtype=float)
    s = np.interp(t, track.t, track.sigma)
    s[(t < track.t[0]) | (t > track.t[-1])] = np.nan
    return s


def car_stations(track: StationTrack, tel: LapTelemetry,
                 lag: float = DEFAULT_CONFIG.lag) -> np.ndarray:
    """Registered station of every car sample (m)."""
    return stations_at(track, tel.car_t + lag)


def station_spread(tracks: dict, tel: LapTelemetry,
                   lag: float = DEFAULT_CONFIG.lag) -> np.ndarray:
    """Per car sample: max - min registered station across methods (m), NaN if any is NaN."""
    S = np.vstack([car_stations(tr, tel, lag) for tr in tracks.values()])
    return np.ptp(S, axis=0)


def resample_on_stations(stations, values, grid, *, max_gap_m: float | None = None,
                         removed_after=None):
    """INTERPOLATED values of a measured channel on a station grid.

    Linear interpolation between registered samples (sorted by station, NaN stations
    dropped). Grid points outside the sampled range, or inside a gap between consecutive
    samples longer than max_gap_m, are NaN. The output is a display/comparison quantity:
    interpolation creates no new measurements.

    removed_after (opt-in, M07; apex.corners.gaps.removed_between): one bool per interval
    between time-consecutive input samples. Grid points strictly between two time-consecutive
    samples with removed data between them are NaN, so removed samples are never bridged.
    """
    s = np.asarray(stations, dtype=float)
    v = np.asarray(values, dtype=float)
    holes = []
    if removed_after is not None:
        ra = np.asarray(removed_after, dtype=bool)
        if len(ra) != max(len(s) - 1, 0):
            raise ValueError("removed_after needs one flag per interval between samples")
        for k in np.flatnonzero(ra):
            a, b = s[k], s[k + 1]
            if np.isfinite(a) and np.isfinite(b):
                holes.append((min(a, b), max(a, b)))
    ok = np.isfinite(s) & np.isfinite(v)
    s, v = s[ok], v[ok]
    if len(s) < 2:
        return np.full(len(np.atleast_1d(grid)), np.nan)
    o = np.argsort(s, kind="stable")
    s, v = s[o], v[o]
    grid = np.asarray(grid, dtype=float)
    out = np.interp(grid, s, v)
    out[(grid < s[0]) | (grid > s[-1])] = np.nan
    if max_gap_m is not None:
        i = np.clip(np.searchsorted(s, grid, side="right"), 1, len(s) - 1)
        inside = (grid > s[i - 1]) & (grid < s[i])      # strictly between two samples
        out[inside & ((s[i] - s[i - 1]) > max_gap_m)] = np.nan
    for a, b in holes:
        out[(grid > a) & (grid < b)] = np.nan
    return out


def step_on_stations(stations, values, grid) -> np.ndarray:
    """Zero-order hold (previous sample) for discrete channels (brake, gear) on a grid."""
    s = np.asarray(stations, dtype=float)
    v = np.asarray(values, dtype=float)
    ok = np.isfinite(s)
    s, v = s[ok], v[ok]
    o = np.argsort(s, kind="stable")
    s, v = s[o], v[o]
    grid = np.asarray(grid, dtype=float)
    i = np.searchsorted(s, grid, side="right") - 1
    out = np.where(i >= 0, v[np.clip(i, 0, len(v) - 1)], np.nan)
    out[(grid < s[0]) | (grid > s[-1])] = np.nan
    return out
