"""Pair pipeline on synthetic known-answer laps, calibration selection, consistency checks."""

import numpy as np
import pandas as pd
import pytest
from csynth import circuit, lines_for, synthetic_tel

from apex.corners.atlas import analyse_pair, consistency_report, select_calibration
from apex.corners.circuit import CircuitModel, locate_markers, reference_profile
from apex.corners.descriptors import STATION_EVENTS, lap_zone_table
from apex.corners.regions import attach_reference_phases, define_zones
from apex.corners.registration import METHODS, car_stations, register


@pytest.fixture(scope="module")
def pair_run():
    ref, _, profile = circuit()
    a, ta, _ = synthetic_tel(11, driver="AAA", lap=7)
    b, _, _ = synthetic_tel(12, driver="BBB", lap=9, speed_offset=-0.8)
    lines = lines_for(ta)
    cal = [synthetic_tel(20 + i, driver=f"C{i}", lap=i)[0] for i in range(3)]
    grid = np.arange(0.0, ref.length, 5.0)
    st = [car_stations(register(t, ref, lines, "D"), t) for t in cal]
    prof, n = reference_profile(st, [t.speed_kmh for t in cal], grid)
    markers = pd.DataFrame({"label": [f"T{i}" for i in range(1, 8)], "number": range(1, 8),
                            "x_m": np.zeros(7), "y_m": np.zeros(7)})
    sig = np.linspace(200, ref.length - 300, 7)
    xy = ref.point_at(sig)
    markers["x_m"], markers["y_m"] = xy[:, 0], xy[:, 1]
    corners = locate_markers(ref, markers)
    model = CircuitModel(ref=ref, lines=lines, corners=corners,
                         marshal_sectors=corners.iloc[:0], grid=grid, profile_kmh=prof,
                         profile_n=n)
    zones = define_zones(grid, prof, ref.length, prominence_kmh=15)
    ev = pd.concat([lap_zone_table(t, s, zones) for t, s in zip(cal, st)], ignore_index=True)
    zones = attach_reference_phases(zones, ev, corners)
    pa = analyse_pair(a, b, model, zones)
    return pa, zones, model, profile


def test_pair_tables_have_expected_shape(pair_run):
    pa, zones, model, _ = pair_run
    nz = len(zones)
    assert nz >= 3
    assert len(pa.descriptors) == 2 * len(METHODS) * nz
    assert set(pa.event_comparison.event) == set(STATION_EVENTS)
    assert len(pa.zone_delta_long) == len(METHODS) * nz
    assert set(pa.curves) == {"grid", *METHODS}
    assert pa.labels == {"A": "AAA lap 7", "B": "BBB lap 9"}
    assert pa.official.delta_ms.iloc[-1] == (pa.tel["A"].meta["lap_time_ms"]
                                            - pa.tel["B"].meta["lap_time_ms"])


def test_consistency_report_passes_and_detects_tampering(pair_run):
    pa, zones, model, _ = pair_run
    rep = consistency_report(pa, zones, model.length)
    assert rep.passed.all(), rep[~rep.passed]
    bad = pa.zone_delta_long.copy()
    bad.loc[0, "delta_ms"] += 5.0
    orig = pa.zone_delta_long
    pa.zone_delta_long = bad
    try:
        rep = consistency_report(pa, zones, model.length)
        assert not rep.passed.all()
    finally:
        pa.zone_delta_long = orig


def test_zone_minimum_locations_match_the_true_profile(pair_run):
    pa, zones, _, profile = pair_run
    sig, v = profile
    d = pa.descriptors[(pa.descriptors.method == "D") & (pa.descriptors.role == "A")]
    for z, (_, row) in zip(zones, d.iterrows()):
        m = (sig >= z.start_m) & (sig <= z.end_m)
        # true minimum: a constant-speed plateau through the arc; the sampled minimum lies
        # on it to within one sample spacing (<= 0.5 s) plus registration error (10 m)
        plateau = sig[m][v[m] <= v[m].min() + 0.3]
        tol = 0.5 * row.min_speed_kmh / 3.6 + 10.0
        assert plateau.min() - tol <= row.min_speed_m <= plateau.max() + tol


def test_select_calibration_excludes_compared_teams_and_applies_pace_filter():
    elig = pd.DataFrame({"driver": ["A", "B", "C", "D", "E"], "lap_number": [1, 2, 3, 4, 5],
                         "team": ["X", "Y", "Z", "Z", "W"],
                         "lap_time_s": [100.0, 101.0, 102.0, 110.0, 100.5],
                         "eligible": [True, True, True, True, False]})
    geom, prof = select_calibration(elig, ["X", "Y"])
    assert geom == [("C", 3), ("D", 4)]
    assert prof == [("C", 3)]                   # 110 s > 1.03 x 102 s
    with pytest.raises(ValueError):
        select_calibration(elig, ["X", "Y", "Z"])
