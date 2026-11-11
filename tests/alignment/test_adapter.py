"""FastF1 frame conversion without network or cache access."""

import numpy as np
import pandas as pd
import pytest

from apex.alignment.fastf1_adapter import raw_lap_from_frames


def frames():
    st = pd.Series(pd.to_timedelta(100.0 + np.arange(0, 3.0, 0.25), unit="s"))
    car = pd.DataFrame({"SessionTime": st, "Speed": np.full(len(st), 180.0),
                        "RPM": np.full(len(st), 11000.0)})
    car.loc[3, ["Speed", "RPM"]] = 0.0  # API zero-fill
    pst = pd.Series(pd.to_timedelta(100.1 + np.arange(0, 3.0, 0.25), unit="s"))
    pos = pd.DataFrame({"SessionTime": pst, "X": np.arange(len(pst)) * 125.0,
                        "Y": np.zeros(len(pst)), "Z": np.full(len(pst), 50.0)})
    pos.loc[5, ["X", "Y", "Z"]] = 0.0
    return car, pos


INFO = dict(t_start=100.2, t_s1=101.0, t_s2=101.8, t_end=102.6, meta={"driver": "TST"})


def test_units_are_converted_and_zero_rows_dropped():
    car, pos = frames()
    raw = raw_lap_from_frames(car, pos, **INFO)
    assert raw.speed_ms[0] == pytest.approx(50.0)  # 180 km/h
    assert raw.x[1] == pytest.approx(12.5)          # 1/10 m -> m
    assert len(raw.car_t) == len(car) - 1
    assert len(raw.pos_t) == len(pos) - 1
    assert raw.meta["car_zero_rows"] == 1 and raw.meta["pos_zero_rows"] == 1
    assert raw.meta["pos_zero_rows_in_lap"] == 1
    assert raw.meta["driver"] == "TST"


def test_original_frames_are_not_modified():
    car, pos = frames()
    before = car.copy()
    raw_lap_from_frames(car, pos, **INFO)
    pd.testing.assert_frame_equal(car, before)
