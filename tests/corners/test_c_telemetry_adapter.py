"""Telemetry container, FastF1 frame conversion (no network) and derived acceleration."""

import numpy as np
import pandas as pd
import pytest
from csynth import hand_lap

from apex.corners.fastf1_adapter import find_lap, lap_telemetry_from_frames
from apex.corners.telemetry import (
    LapTelemetry,
    longitudinal_acceleration,
    sampling_summary,
    suspect_samples,
)


def frames():
    st = pd.Series(pd.to_timedelta(100.0 + np.arange(0, 3.0, 0.25), unit="s"))
    n = len(st)
    car = pd.DataFrame({"SessionTime": st, "Speed": np.full(n, 180.0),
                        "RPM": np.full(n, 11000.0), "Throttle": np.full(n, 100.0),
                        "Brake": np.zeros(n, bool), "nGear": np.full(n, 7)})
    car.loc[2, "Brake"] = True
    car.loc[3, ["Speed", "RPM"]] = 0.0          # API zero-fill row
    car.loc[3, "Throttle"] = 0.0
    car.loc[5, "Throttle"] = 104.0              # out-of-range provider value
    pst = pd.Series(pd.to_timedelta(100.1 + np.arange(0, 3.0, 0.25), unit="s"))
    pos = pd.DataFrame({"SessionTime": pst, "X": np.arange(len(pst)) * 125.0,
                        "Y": np.zeros(len(pst)), "Z": np.full(len(pst), 50.0)})
    return car, pos


INFO = dict(t_start=100.2, t_s1=101.0, t_s2=101.8, t_end=102.6)


def test_units_and_zero_rows_are_consistent_across_channels():
    car, pos = frames()
    tel = lap_telemetry_from_frames(car, pos, **INFO, meta={"driver": "TST", "lap_number": 7})
    n = len(car) - 1
    assert len(tel.car_t) == len(tel.throttle_pct) == len(tel.brake) == len(tel.gear) == n
    assert tel.speed_kmh[0] == 180.0 and tel.raw.speed_ms[0] == pytest.approx(50.0)
    assert tel.raw.x[1] == pytest.approx(12.5)                  # 1/10 m -> m
    assert tel.brake.dtype == bool and tel.brake[2]             # row 2 kept, row 3 dropped
    assert not tel.brake[3]
    assert tel.gear.dtype.kind == "i" and tel.gear[0] == 7
    assert tel.throttle_valid.sum() == n - 1                    # 104 % flagged, kept raw
    assert tel.label == "TST lap 7"


def test_arrays_are_read_only_and_lengths_validated():
    tel, _ = hand_lap([0, 1, 2], [100, 100, 100], [100, 100, 100], [False] * 3)
    with pytest.raises(ValueError):
        tel.throttle_pct[0] = 1.0
    with pytest.raises(ValueError, match="length"):
        LapTelemetry(raw=tel.raw, throttle_pct=[1, 2], brake=[False] * 3, gear=[1] * 3,
                     rpm=[1.0] * 3)
    with pytest.raises(ValueError, match="integral"):
        LapTelemetry(raw=tel.raw, throttle_pct=[1, 2, 3], brake=[False] * 3,
                     gear=[1, 2.5, 3], rpm=[1.0] * 3)
    with pytest.raises(ValueError, match="boolean"):
        LapTelemetry(raw=tel.raw, throttle_pct=[1, 2, 3], brake=[0, 2, 1], gear=[1] * 3,
                     rpm=[1.0] * 3)


def test_sampling_summary_reports_gaps_inside_the_lap():
    t = [0.0, 0.25, 0.5, 1.6, 1.85, 2.1]
    tel, _ = hand_lap(t, [100] * 6, [100] * 6, [False] * 6)
    s = sampling_summary(tel)
    assert s["car_samples"] == 6
    assert s["car_max_gap_s"] == pytest.approx(1.1)
    assert s["car_median_dt_s"] == pytest.approx(0.25)


def test_longitudinal_acceleration_is_exact_for_linear_speed_with_irregular_sampling():
    rng = np.random.default_rng(3)
    t = np.cumsum(rng.uniform(0.16, 0.45, 60))
    v = 20.0 + 3.5 * t
    a = longitudinal_acceleration(t, v, half_window=0.5)
    assert np.nanmax(np.abs(a - 3.5)) < 1e-9
    sparse = longitudinal_acceleration(np.array([0.0, 2.0, 4.0]), np.array([1.0, 2.0, 3.0]))
    assert np.all(np.isnan(sparse))                             # < 3 samples per window
    with pytest.raises(ValueError):
        longitudinal_acceleration(t, v[:-1])


def test_suspect_samples_flags_stale_repeats_and_runs_before_impossible_jumps():
    # the Baku RUS lap 25 pattern: 180 km/h repeated, then +51 km/h in 0.28 s
    t = [59.959, 60.199, 60.439, 60.639, 60.999, 61.279, 61.479]
    v = [176, 180, 180, 180, 180, 231, 236]
    rpm = [10581, 10821, 10821, 10821, 10750, 10376, 10435]
    tel, _ = hand_lap(t, v, [100] * 7, [False] * 7, gear=[3, 4, 4, 4, 4, 4, 6])
    tel = type(tel)(raw=tel.raw, throttle_pct=tel.throttle_pct, brake=tel.brake,
                    gear=tel.gear, rpm=rpm)
    assert suspect_samples(tel).tolist() == [False, False, True, True, True, False, False]
    assert sampling_summary(tel)["suspect_repeated_samples"] == 3
    # rule A alone: exact repeat of speed, rpm and gear over >= 3 samples
    tel2 = type(tel)(raw=tel.raw, throttle_pct=tel.throttle_pct, brake=tel.brake,
                     gear=tel.gear, rpm=rpm)
    assert suspect_samples(tel2, max_accel_g=99)[2:4].all()
    # genuine steady speed with changing rpm, and two-sample repeats, are not flagged
    ok, _ = hand_lap([0, .25, .5, .75], [300, 300, 300, 301], [100] * 4, [False] * 4)
    ok = type(ok)(raw=ok.raw, throttle_pct=ok.throttle_pct, brake=ok.brake, gear=ok.gear,
                  rpm=[11000, 11010, 11020, 11030])
    assert not suspect_samples(ok).any()
    stopped, _ = hand_lap([0, .25, .5, .75], [0, 0, 0, 0], [0] * 4, [True] * 4)
    assert not suspect_samples(stopped).any()


class _FakeSession:
    def __init__(self, laps):
        self.laps = laps


def test_find_lap_requires_exact_official_time():
    laps = pd.DataFrame({"Driver": ["RUS", "RUS"], "LapNumber": [24, 25],
                         "LapTime": pd.to_timedelta([110.0, 102.526], unit="s")})
    s = _FakeSession(laps)
    assert find_lap(s, "RUS", 25, expected_lap_ms=102526)["LapNumber"] == 25
    with pytest.raises(ValueError, match="not confirmed"):
        find_lap(s, "RUS", 25, expected_lap_ms=102527)
    with pytest.raises(LookupError):
        find_lap(s, "RUS", 26)
