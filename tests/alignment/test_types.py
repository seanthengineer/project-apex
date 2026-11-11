"""Raw-observation containers: validation and immutability."""

import numpy as np
import pytest

from apex.alignment.types import RawLap, TimingAnchors


def _lap(**over):
    kw = dict(
        car_t=np.array([0.0, 0.25, 0.5]),
        speed_ms=np.array([50.0, 51.0, 52.0]),
        pos_t=np.array([0.1, 0.35]),
        x=np.array([0.0, 10.0]),
        y=np.array([0.0, 1.0]),
        z=np.array([0.0, 0.0]),
        anchors=TimingAnchors(t_start=0.0, t_s1=0.2, t_s2=0.3, t_end=0.45),
    )
    kw.update(over)
    return RawLap(**kw)


def test_raw_arrays_are_read_only_copies():
    speed = np.array([50.0, 51.0, 52.0])
    lap = _lap(speed_ms=speed)
    speed[0] = -1.0
    assert lap.speed_ms[0] == 50.0
    with pytest.raises(ValueError):
        lap.speed_ms[0] = 0.0


def test_rejects_non_increasing_time():
    with pytest.raises(ValueError):
        _lap(car_t=np.array([0.0, 0.0, 0.5]))


def test_rejects_length_mismatch():
    with pytest.raises(ValueError):
        _lap(x=np.array([0.0]))


def test_anchor_withholding_marks_nan():
    a = TimingAnchors(t_start=0.0, t_s1=30.0, t_s2=70.0, t_end=90.0)
    held = a.withhold("s1")
    assert np.isnan(held.t_s1) and held.t_s2 == 70.0
    assert a.t_s1 == 30.0  # original unchanged
