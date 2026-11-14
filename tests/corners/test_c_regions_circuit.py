"""Corner-region definitions, marker location and the reference profile."""

import numpy as np
import pandas as pd
import pytest

from apex.alignment.geometry import ReferenceLine
from apex.corners.circuit import (
    locate_markers,
    marshal_sector_spans,
    reference_profile,
    rotate_xy,
)
from apex.corners.regions import (
    CornerZone,
    attach_reference_phases,
    define_zones,
    minima_prominence,
    zones_frame,
)


def test_minima_prominence_matches_hand_computation():
    v = np.array([10, 5, 10, 8, 9, 2, 12], dtype=float)
    p = minima_prominence(v)
    assert p[1] == 5 and p[3] == 1 and p[5] == 8
    assert np.isnan(p[[0, 2, 4, 6]]).all()
    plateau = minima_prominence(np.array([9, 4, 4, 4, 7], dtype=float))
    assert plateau[1] == 3 and np.isnan(plateau[2:]).all()


def profile_three_dips(L=3000.0, step=5.0):
    g = np.arange(0.0, L, step)
    v = np.full_like(g, 300.0)
    for c, depth, w in ((600.0, 200.0, 120.0), (1500.0, 8.0, 60.0), (2300.0, 150.0, 100.0)):
        v -= depth * np.exp(-0.5 * ((g - c) / w) ** 2)
    return g, v, L


def test_define_zones_partitions_the_lap_at_speed_maxima():
    g, v, L = profile_three_dips()
    zones = define_zones(g, v, L, prominence_kmh=15)
    assert len(zones) == 2                      # the 8 km/h dip is below the threshold
    assert zones[0].start_m == 0.0 and zones[-1].end_m == L
    assert zones[0].end_m == zones[1].start_m
    between = (g > zones[0].apex_ref_m) & (g < zones[1].apex_ref_m)
    assert zones[0].end_m == g[between][np.argmax(v[between])]
    assert abs(zones[0].apex_ref_m - 600) <= 5 and abs(zones[1].apex_ref_m - 2300) <= 5
    assert len(define_zones(g, v, L, prominence_kmh=5)) == 3
    with pytest.raises(ValueError, match="prominence"):
        define_zones(g, v, L, prominence_kmh=500)
    with pytest.raises(ValueError):
        define_zones(g[::-1], v, L)
    with pytest.raises(ValueError):
        define_zones(g, np.where(g > 100, v, np.nan), L)


def test_reference_phases_names_and_kinks():
    g, v, L = profile_three_dips()
    zones = define_zones(g, v, L, prominence_kmh=15)
    corners = pd.DataFrame({"label": ["T1", "T2", "T3", "T4"],
                            "station_m": [590.0, 1500.0, 2290.0, 2850.0]})
    ev = pd.DataFrame({"zone_id": [1, 1, 1, 2, 2], "decel_onset_m": [420, 440, 430, 2150, 2170],
                       "full_throttle_m": [700, 720, np.nan, np.nan, np.nan],
                       "braked": [True, True, False, True, True]})
    z = attach_reference_phases(zones, ev, corners)
    assert z[0].entry_ref_m == 430 and z[0].exit_ref_m == 710
    assert z[0].brake_fraction == pytest.approx(2 / 3)
    # T2 (the sub-threshold dip at 1500 m) lies before the zone boundary (speed maximum at
    # 1780 m), on zone 1's straight: a kink, not a name
    assert z[0].end_m == 1780.0
    assert z[0].name == "T1" and z[0].kinks == ("T2",)
    # no full-throttle exit in zone 2: markers from entry to the zone end name it
    assert np.isnan(z[1].exit_ref_m) and z[1].name == "T3–T4" and z[1].kinks == ()
    ph = z[0].phases
    assert ph["approach"] == (0.0, 430) and ph["straight"] == (710, z[0].end_m)
    df = zones_frame(z)
    assert list(df.zone_id) == [1, 2] and (df.length_m > 0).all()


def test_zone_contains():
    z = CornerZone(1, 100.0, 200.0, 150.0, 80, 200, 200, 50)
    assert z.contains([99.9, 100.0, 200.0, 200.1]).tolist() == [False, True, True, False]


def square(L=400.0):
    s = L / 4
    pts = [(0, 0), (s, 0), (s, s), (0, s)]
    xy = []
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        for f in np.arange(0, 1, 0.1):
            xy.append((x0 + f * (x1 - x0), y0 + f * (y1 - y0)))
    return ReferenceLine(np.array(xy, dtype=float))


def test_locate_markers_and_marshal_spans():
    ref = square()
    m = pd.DataFrame({"label": ["T2", "T1"], "number": [2, 1], "x_m": [100.0, 50.0],
                      "y_m": [60.0, -8.0]})
    out = locate_markers(ref, m)
    assert list(out.label) == ["T1", "T2"]                  # sorted by station
    assert out.station_m.tolist() == pytest.approx([50.0, 160.0])
    assert out.offset_m.tolist() == pytest.approx([-8.0, 0.0])
    with pytest.raises(ValueError, match="too far"):
        locate_markers(ref, m.assign(x_m=[1000.0, 50.0]))
    ms = pd.DataFrame({"label": ["MS1", "MS2", "MS3"], "number": [1, 2, 3],
                       "station_m": [10.0, 150.0, 300.0]})
    w = marshal_sector_spans(ms, 400.0)
    assert w.loc[0, ["start_m", "end_m"]].tolist() == [-100.0, 150.0]
    assert w.loc[2, ["start_m", "end_m"]].tolist() == [150.0, 410.0]
    n = marshal_sector_spans(ms, 400.0, widen=False)
    assert n.loc[1, ["start_m", "end_m"]].tolist() == [150.0, 300.0]


def test_reference_profile_median_and_gap_exclusion():
    g = np.arange(0.0, 100.0, 10.0)
    s1 = np.arange(0.0, 100.0, 5.0)
    laps = [(s1, np.full(len(s1), 100.0)), (s1, np.full(len(s1), 110.0)),
            (s1, np.full(len(s1), 130.0)),
            (np.array([0.0, 5.0, 95.0]), np.array([500.0, 500.0, 500.0]))]  # 90 m gap
    med, n = reference_profile([a for a, _ in laps], [b for _, b in laps], g, min_laps=3,
                               max_gap_m=60.0)
    assert n[0] == 4 and n[5] == 3
    assert med[5] == 110.0 and med[0] == pytest.approx(120.0)
    with pytest.raises(ValueError):
        reference_profile([], [], g)


def test_rotate_xy_is_display_only_rotation():
    p = rotate_xy(np.array([[1.0, 0.0]]), 90.0)
    assert p[0] == pytest.approx([0.0, 1.0])
