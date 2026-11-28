"""Official versus model-dependent time differences between two laps.

Sign convention (docs/methodology.md): DeltaT = T_A - T_B; positive = lap A slower.

Official (exact, integer milliseconds): lap and sector times from the timing feed. They fix
the cumulative gap at three points per lap (S1, S2, finish) and nowhere else.

Model-dependent: DeltaT(sigma) = [t_A(sigma) - t_A(0)] - [t_B(sigma) - t_B(0)] from the
registration StationTracks. Between timing lines this is an ESTIMATE with no real-data
ground truth. The indicative per-zone uncertainty used here is

    sd_zone = 2 * sigma_eps

i.e. four passing times (two per lap, at the zone ends), each with the M02b Suzuka
empirical single-lap error sigma_eps at WITHHELD timing lines (D 33.5 ms, E-path 39.7 ms;
default 40 ms), assumed independent. This is not validated between timing lines: errors
along a lap may be correlated (smaller section error) or larger in slow corners (M02b
found 100-200 ms steps). A zone difference is labelled "indicative" only if every method
agrees in sign and the smallest magnitude exceeds 2 * sd_zone; otherwise "unresolved".
"""

from __future__ import annotations

import numpy as np
import pandas as pd

SIGMA_EPS_S = 0.040


def time_at(track, sigma, partial: bool = False) -> np.ndarray:
    """Model time at stations. partial=False (default, M04): raise outside the reconstructed
    coverage. partial=True (opt-in, M07): NaN at stations the track does not cover, so a lap
    whose reliable telemetry ends before the line keeps its covered part; nothing is
    extrapolated."""
    sigma = np.atleast_1d(np.asarray(sigma, dtype=float))
    if not partial:
        return track.time_at(sigma)
    ok = np.array([track.covers(x) for x in sigma], dtype=bool)
    out = np.full(sigma.shape, np.nan)
    if ok.any():
        out[ok] = track.time_at(sigma[ok])
    return out


def elapsed(track, grid, partial: bool = False) -> np.ndarray:
    grid = np.asarray(grid, dtype=float)
    return time_at(track, grid, partial) - time_at(track, np.array([0.0]), partial)[0]


def delta_curves(tracks_a: dict, tracks_b: dict, grid, partial: bool = False) -> dict:
    """DeltaT(sigma) in seconds for every method present in both dicts."""
    return {m: elapsed(tracks_a[m], grid, partial) - elapsed(tracks_b[m], grid, partial)
            for m in tracks_a if m in tracks_b}


def official_sector_deltas(meta_a: dict, meta_b: dict) -> pd.DataFrame:
    """Exact sector and lap differences (ms) from integer official times."""
    rows, cum = [], 0
    for i, key in enumerate(("sector1_ms", "sector2_ms", "sector3_ms"), start=1):
        a, b = meta_a.get(key), meta_b.get(key)
        if a is None or b is None:
            raise ValueError(f"missing official {key}")
        d = int(a) - int(b)
        cum += d
        rows.append(dict(segment=f"S{i}", time_a_ms=int(a), time_b_ms=int(b), delta_ms=d,
                         cumulative_delta_ms=cum))
    la, lb = meta_a.get("lap_time_ms"), meta_b.get("lap_time_ms")
    if la is not None and lb is not None:
        if sum(int(meta_a[k]) for k in ("sector1_ms", "sector2_ms", "sector3_ms")) != int(la) \
                or sum(int(meta_b[k]) for k in ("sector1_ms", "sector2_ms", "sector3_ms")) \
                != int(lb):
            raise ValueError("sector times do not sum to the lap time")
        rows.append(dict(segment="lap", time_a_ms=int(la), time_b_ms=int(lb),
                         delta_ms=int(la) - int(lb), cumulative_delta_ms=int(la) - int(lb)))
    return pd.DataFrame(rows)


def checkpoint_table(tracks_a: dict, tracks_b: dict, lines, official: pd.DataFrame,
                     partial: bool = False) -> pd.DataFrame:
    """Model DeltaT at the S1, S2 and finish stations versus the official cumulative gap."""
    off = official.set_index("segment")["cumulative_delta_ms"]
    rows = []
    for name, st, seg in (("S1", lines.s1, "S1"), ("S2", lines.s2, "S2"),
                          ("finish", lines.length, "S3")):
        for m, d in delta_curves(tracks_a, tracks_b, np.array([st]), partial).items():
            rows.append(dict(checkpoint=name, station_m=float(st), method=m,
                             model_delta_ms=1e3 * float(d[0]),
                             official_delta_ms=int(off[seg]),
                             error_ms=1e3 * float(d[0]) - int(off[seg])))
    return pd.DataFrame(rows)


def zone_deltas(tracks_a: dict, tracks_b: dict, zones, *, primary: str = "D",
                sigma_eps_s: float = SIGMA_EPS_S, partial: bool = False
                ) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(long table zone x method, summary per zone) of section DeltaT in ms."""
    rows = []
    for z in zones:
        for m in tracks_a:
            if m not in tracks_b:
                continue
            ta, tb = tracks_a[m], tracks_b[m]
            da = float(np.diff(time_at(ta, np.array([z.start_m, z.end_m]), partial))[0])
            db = float(np.diff(time_at(tb, np.array([z.start_m, z.end_m]), partial))[0])
            rows.append(dict(zone_id=z.zone_id, zone=z.name, method=m, time_a_s=da,
                             time_b_s=db, delta_ms=1e3 * (da - db)))
    long = pd.DataFrame(rows)
    sd = 2.0 * sigma_eps_s * 1e3
    summ = []
    for zid, g in long.groupby("zone_id", sort=True):
        d = g.set_index("method")["delta_ms"]
        same_sign = bool((d > 0).all() or (d < 0).all())
        status = "indicative" if same_sign and d.abs().min() > 2 * sd else "unresolved"
        summ.append(dict(zone_id=zid, zone=g["zone"].iloc[0],
                         primary_delta_ms=float(d.get(primary, np.nan)),
                         min_delta_ms=float(d.min()), max_delta_ms=float(d.max()),
                         method_spread_ms=float(d.max() - d.min()),
                         indicative_sd_ms=sd, same_sign=same_sign, status=status))
    return long, pd.DataFrame(summ)


def largest_window_change(curve, grid, window_m: float = 60.0):
    """Largest |DeltaT(sigma + w) - DeltaT(sigma)| (s) and its start station (step indicator)."""
    grid = np.asarray(grid, dtype=float)
    k = int(round(window_m / float(np.median(np.diff(grid)))))
    if k < 1 or k >= len(grid):
        raise ValueError("window must span at least one grid step and fit in the grid")
    jumps = np.abs(np.asarray(curve)[k:] - np.asarray(curve)[:-k])
    i = int(np.nanargmax(jumps))
    return float(jumps[i]), float(grid[i])
