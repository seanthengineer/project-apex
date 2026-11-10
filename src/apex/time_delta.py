"""Numerical timing baselines for common, increasing spatial distance grids.

Positive A-minus-B delta means A takes longer. No causal inference is implied.
"""
from bisect import bisect_left
from dataclasses import dataclass
from math import isfinite
from typing import Sequence


@dataclass(frozen=True)
class SegmentComparison:
    entry_m: float
    exit_m: float
    end_m: float
    corner_delta_s: float
    downstream_delta_s: float
    total_delta_s: float


def _validate(distance: Sequence[float], a: Sequence[float], b: Sequence[float]):
    x, va, vb = list(map(float, distance)), list(map(float, a)), list(map(float, b))
    if len(x) < 2 or len(x) != len(va) or len(x) != len(vb):
        raise ValueError("Profiles require at least two samples on the same grid")
    if not all(map(isfinite, x + va + vb)):
        raise ValueError("All samples must be finite")
    if any(y <= z for z, y in zip(x, x[1:])):
        raise ValueError("Distances must increase strictly")
    if any(v <= 0 for v in va + vb):
        raise ValueError("Speeds must be positive")
    return x, va, vb


def cumulative_time_delta(
    distance_m: Sequence[float], speed_a_m_s: Sequence[float], speed_b_m_s: Sequence[float]
) -> list[float]:
    """Trapezoidal integration of (1/v_A - 1/v_B) ds, in seconds."""
    x, a, b = _validate(distance_m, speed_a_m_s, speed_b_m_s)
    delta = [0.0]
    for i in range(1, len(x)):
        left = 1 / a[i - 1] - 1 / b[i - 1]
        right = 1 / a[i] - 1 / b[i]
        delta.append(delta[-1] + (x[i] - x[i - 1]) * (left + right) / 2)
    return delta


def _interpolate(x: list[float], y: list[float], at: float) -> float:
    if not isfinite(at) or not x[0] <= at <= x[-1]:
        raise ValueError("Boundary outside sampled distance")
    i = bisect_left(x, at)
    if i < len(x) and x[i] == at:
        return y[i]
    j = i - 1
    return y[j] + (y[i] - y[j]) * (at - x[j]) / (x[i] - x[j])


def compare_segments(
    distance_m: Sequence[float],
    speed_a_m_s: Sequence[float],
    speed_b_m_s: Sequence[float],
    *,
    entry_m: float,
    exit_m: float,
    end_m: float,
) -> SegmentComparison:
    """Separate corner and downstream descriptive time deltas.

    Off-grid boundaries interpolate integrated deltas. They are not detected corners.
    All laps must be aligned to a defensible common spatial reference.
    """
    x, a, b = _validate(distance_m, speed_a_m_s, speed_b_m_s)
    entry, exit_at, end = float(entry_m), float(exit_m), float(end_m)
    if not x[0] <= entry < exit_at < end <= x[-1]:
        raise ValueError("Require grid start <= entry < exit < end <= grid end")
    c = cumulative_time_delta(x, a, b)
    start_value = _interpolate(x, c, entry)
    exit_value = _interpolate(x, c, exit_at)
    end_value = _interpolate(x, c, end)
    return SegmentComparison(
        entry, exit_at, end,
        exit_value - start_value,
        end_value - exit_value,
        end_value - start_value,
    )


def scan_exit_boundaries(
    distance_m: Sequence[float],
    speed_a_m_s: Sequence[float],
    speed_b_m_s: Sequence[float],
    *,
    entry_m: float,
    exits_m: Sequence[float],
    end_m: float,
) -> list[SegmentComparison]:
    """Recalculate descriptive contributions under alternative exit boundaries."""
    if not exits_m or len(set(exits_m)) != len(exits_m):
        raise ValueError("Exit candidates must be nonempty and unique")
    return [
        compare_segments(
            distance_m, speed_a_m_s, speed_b_m_s,
            entry_m=entry_m, exit_m=exit_at, end_m=end_m,
        )
        for exit_at in exits_m
    ]
