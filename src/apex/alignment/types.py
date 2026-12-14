"""Containers that keep raw observations separate from reconstructed quantities.

Units: seconds (a common session clock), metres, metres per second.
RawLap holds only measured samples, as read-only copies. Anything interpolated, fitted
or projected lives in a separate result type (e.g. StationTrack in method_e).
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace

import numpy as np


@dataclass(frozen=True)
class TimingAnchors:
    """Official timing events on the session clock (s). NaN marks a withheld event."""

    t_start: float
    t_s1: float
    t_s2: float
    t_end: float

    def withhold(self, which: str) -> "TimingAnchors":
        if which not in ("s1", "s2"):
            raise ValueError("Only intermediate anchors 's1' or 's2' may be withheld")
        return replace(self, **{f"t_{which}": float("nan")})


def _frozen(a) -> np.ndarray:
    arr = np.array(a, dtype=float, copy=True)
    arr.setflags(write=False)
    return arr


@dataclass(frozen=True)
class RawLap:
    """Measured samples for one lap plus padding, never modified after construction.

    car_t, speed_ms : car-feed timestamps (s) and Speed channel converted to m/s
    pos_t, x, y, z  : position-feed timestamps (s) and coordinates (m)
    allow_missing_position : an opt-in for speed-only consumers with no position feed
    """

    car_t: np.ndarray
    speed_ms: np.ndarray
    pos_t: np.ndarray
    x: np.ndarray
    y: np.ndarray
    z: np.ndarray
    anchors: TimingAnchors
    meta: dict = field(default_factory=dict)
    allow_missing_position: bool = field(default=False, kw_only=True, repr=False)

    def __post_init__(self):
        for name in ("car_t", "speed_ms", "pos_t", "x", "y", "z"):
            object.__setattr__(self, name, _frozen(getattr(self, name)))
        if len(self.car_t) != len(self.speed_ms):
            raise ValueError("car_t and speed_ms lengths differ")
        if not (len(self.pos_t) == len(self.x) == len(self.y) == len(self.z)):
            raise ValueError("position arrays lengths differ")
        for name in ("car_t", "pos_t"):
            t = getattr(self, name)
            if name == "pos_t" and self.allow_missing_position and not len(t):
                continue
            if len(t) < 2 or np.any(np.diff(t) <= 0):
                raise ValueError(f"{name} must be strictly increasing with >= 2 samples")
        if not np.all(np.isfinite(np.concatenate(
                [self.car_t, self.speed_ms, self.pos_t, self.x, self.y, self.z]))):
            raise ValueError("Raw samples must be finite")
