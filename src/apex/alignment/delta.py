"""Time differences between reconstructed laps on the reference station axis.

Convention (docs/methodology.md): DeltaT(s) = T_A(s) - T_B(s); positive = lap A takes longer.
T(s) is elapsed time since the lap passed station 0 (the finish line).
Uncertainties combine each lap's model-based variance (laps treated as independent).
"""

from __future__ import annotations

import numpy as np

from apex.alignment.method_e import StationTrack
from apex.alignment.quality import section_quality
from apex.alignment.types import RawLap


def delta_curve(a: StationTrack, b: StationTrack, grid: np.ndarray):
    grid = np.asarray(grid, dtype=float)
    zero = np.zeros_like(grid)
    ta = a.time_at(grid) - a.time_at(np.array([0.0]))[0]
    tb = b.time_at(grid) - b.time_at(np.array([0.0]))[0]
    sd = np.sqrt(a.interval_var(zero, grid) + b.interval_var(zero, grid))
    return ta - tb, sd


def section_delta(a: StationTrack, b: StationTrack, s1: float, s2: float, *,
                  raw_a: RawLap | None = None, raw_b: RawLap | None = None):
    """(DeltaT over [s1, s2] in s, 1-sigma). Raises ValueError outside coverage.

    If the raw laps are supplied, each lap's sigma also includes the empirical sampling-gap
    term from quality.section_quality (recommended); otherwise model-based only.
    """
    if not (a.covers([s1, s2]) and b.covers([s1, s2])):
        raise ValueError("Section outside reconstructed coverage of one or both laps")
    da, va = a.section_time(s1, s2)
    db, vb = b.section_time(s1, s2)
    if raw_a is not None and raw_b is not None:
        va = section_quality(raw_a, a, s1, s2)["section_sd_s"]
        vb = section_quality(raw_b, b, s1, s2)["section_sd_s"]
    return da - db, float(np.sqrt(va**2 + vb**2))
