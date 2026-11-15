"""Downstream station definitions, profile classification, zone times and registration
repeatability (synthetic known answers)."""

import numpy as np
import pandas as pd
import pytest

from apex.alignment.method_e import LineStations
from apex.alignment.types import TimingAnchors
from apex.corners.regions import CornerZone
from apex.repeatability.downstream import (
    classify_profile,
    downstream_stations,
    downstream_zones,
    speed_at,
)
from apex.repeatability.timing import (
    line_offsets,
    method_offsets,
    section_threshold_ms,
    zone_times,
)


def zone(zid, start, end, exit_ref):
    return CornerZone(zone_id=zid, start_m=start, end_m=end, apex_ref_m=start + 50,
                      v_min_ref_kmh=100, v_start_ref_kmh=250, v_end_ref_kmh=250,
                      prominence_kmh=100, entry_ref_m=start + 10, exit_ref_m=exit_ref)


def test_downstream_zone_and_station_rules():
    long_ = zone(1, 0, 1000, 300)        # 700 m straight phase
    short = zone(2, 1000, 1400, 1200)    # 200 m
    none_ = zone(3, 1400, 2000, np.nan)  # no full-throttle exit
    assert downstream_zones([long_, short, none_]) == [long_]
    st = downstream_stations(long_)
    assert [d for d, _ in st] == [0, 50, 100, 200, 400]     # 800 m would pass the end
    assert st[-1][1] == 700 and all(s <= 1000 - 50 for _, s in st)
    assert downstream_stations(none_) == []


def test_speed_at_interpolates_between_real_samples_only():
    s = np.array([0.0, 20.0, 40.0, 200.0])
    v = np.array([100.0, 110.0, np.nan, 150.0])
    val, near = speed_at(s, v, [10.0, 30.0, 120.0, -5.0, 250.0])
    assert val[0] == pytest.approx(105.0) and near[0] == pytest.approx(10.0)
    # the NaN (stale) sample is not used: 30 m interpolates between 20 m and 200 m
    assert val[1] == pytest.approx(110.0 + 40.0 * 10 / 180)
    assert np.isnan(val[2])                 # 80 m from the nearest sample > 60 m
    assert np.isnan(val[3]) and np.isnan(val[4])


@pytest.mark.parametrize("seps,expected", [
    ([1, 1, 1], "persists"), ([1, 0, 0], "fades"), ([-1, 0, -1], "persists-intermittent"),
    ([0, 0, 1], "emerges"), ([0, -1, 1], "reverses"), ([1, -1, 0], "reverses"),
    ([0, 0, 0], "unresolved"), ([np.nan, np.nan], "unsupported")])
def test_profile_classification(seps, expected):
    assert classify_profile(seps) == expected


def test_profile_ignores_unsupported_stations():
    assert classify_profile([1, 0, 1], supported=[True, False, True]) == "persists"


class Track:
    """Minimal station history with t(sigma) linear at constant speed."""

    def __init__(self, v_ms, t0=0.0, length=1000.0):
        self.t = np.array([t0, t0 + length / v_ms])
        self.sigma = np.array([0.0, length])

    def time_at(self, s):
        return np.interp(np.asarray(s, float), self.sigma, self.t)


def test_zone_times_and_threshold():
    z = [zone(1, 0, 400, 100), zone(2, 400, 1000, 600)]
    zt = zone_times(Track(50.0), z)
    assert zt == pytest.approx([8.0, 12.0])
    assert section_threshold_ms(8, 7, 56.9) == pytest.approx(
        2 * np.sqrt(np.pi / 2 * 2 * 56.9 ** 2 * (1 / 8 + 1 / 7)))
    assert np.isnan(section_threshold_ms(0, 7, 56.9))


def test_method_offsets_separate_systematic_and_random_parts():
    rows = []
    for lap_, noise in enumerate([0.0, 0.002, -0.002]):
        for drv, bias in (("A", 0.010), ("B", 0.030)):
            rows += [dict(driver=drv, lap_number=lap_, zone_id=1, method="D", time_s=10.0),
                     dict(driver=drv, lap_number=lap_, zone_id=1, method="C",
                          time_s=10.0 + bias + noise)]
    zt = pd.DataFrame(rows)
    m = method_offsets(zt)
    assert m.mean_ms.iloc[0] == pytest.approx(20.0) and m.n.iloc[0] == 6
    by = method_offsets(zt, by_driver=True).set_index("driver")
    assert by.loc["A", "mean_ms"] == pytest.approx(10.0)
    assert by.loc["B", "mean_ms"] == pytest.approx(30.0)
    assert by.loc["A", "sd_ms"] == pytest.approx(2.0)


def test_line_offsets_measure_station_error_at_official_lines():
    tr = Track(50.0)                      # sigma = 50 t
    anchors = TimingAnchors(t_start=0.0, t_s1=4.0, t_s2=12.0, t_end=20.0)
    lines = LineStations(s1=195.0, s2=600.0, length=1000.0)
    lo = line_offsets({("A", 1): {"C": tr}}, {("A", 1): anchors}, lines)
    got = lo.set_index("line").offset_m
    assert got["S1"] == pytest.approx(200.0 - 195.0)
    assert got["S2"] == pytest.approx(600.0 - 600.0)
