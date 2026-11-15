"""Zone times per lap and registration repeatability (protocol section 7).

zone time   t(zone end) - t(zone start) from a lap's registered station history (s); it is
            MODEL-DEPENDENT: every registration method gives its own value.
offset      (zone time under method m) - (zone time under the primary method), per lap. Across
            laps, its mean is the systematic method disagreement and its SD the random part.
threshold   the minimum |difference of driver medians| for a bounded section-time statement:
            2 * sqrt( (pi/2) * 2 sigma^2 / n_A + (pi/2) * 2 sigma^2 / n_B ),
            i.e. twice the standard error of a difference of medians when each zone time
            carries two independent crossing-time errors of SD sigma. Errors that are
            systematic AND differ between drivers are not covered by this bound.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def zone_times(track, zones) -> np.ndarray:
    """Seconds spent in each zone (NaN where the track does not cover a boundary)."""
    out = []
    for z in zones:
        t = track.time_at(np.array([z.start_m, z.end_m], dtype=float))
        out.append(float(t[1] - t[0]) if np.all(np.isfinite(t)) else np.nan)
    return np.asarray(out)


def section_threshold_ms(n_a: int, n_b: int, sigma_eps_ms: float) -> float:
    if n_a < 1 or n_b < 1:
        return np.nan
    var = np.pi / 2 * 2 * sigma_eps_ms ** 2
    return float(2 * np.sqrt(var / n_a + var / n_b))


def method_offsets(zt: pd.DataFrame, *, primary: str = "D", by_driver: bool = False
                   ) -> pd.DataFrame:
    """zt columns: driver, lap_number, zone_id, method, time_s. Per zone and method != primary
    (and per driver if by_driver): mean, SD and n of the per-lap offset (ms) to the primary
    method. A mean that differs between drivers is a driver-specific systematic disagreement,
    which does NOT cancel in a between-driver difference."""
    p = zt[zt.method == primary][["driver", "lap_number", "zone_id", "time_s"]]
    m = zt[zt.method != primary].merge(p, on=["driver", "lap_number", "zone_id"],
                                        suffixes=("", "_primary"))
    m["offset_ms"] = 1e3 * (m["time_s"] - m["time_s_primary"])
    keys = ["zone_id", "method"] + (["driver"] if by_driver else [])
    return (m.groupby(keys)["offset_ms"]
            .agg(mean_ms="mean", sd_ms="std", n="count").reset_index())


def line_offsets(tracks: dict, anchors: dict, lines) -> pd.DataFrame:
    """Registered station minus the timing-line station at each official S1 / S2 crossing.

    tracks: (driver, lap) -> {method: StationTrack}; anchors: (driver, lap) -> TimingAnchors.
    For methods anchored at the lines (D, E-path) this is ~0 by construction; for the others
    it is the only place where a registration error is directly observable.
    """
    rows = []
    for key, by_m in tracks.items():
        a = anchors[key]
        for m, tr in by_m.items():
            for name, t, s_true in (("S1", a.t_s1, lines.s1), ("S2", a.t_s2, lines.s2)):
                if not np.isfinite(t) or not (tr.t[0] <= t <= tr.t[-1]):
                    continue
                s = float(np.interp(t, tr.t, tr.sigma))
                rows.append(dict(driver=key[0], lap_number=key[1], method=m, line=name,
                                 offset_m=s - s_true))
    return pd.DataFrame(rows)
