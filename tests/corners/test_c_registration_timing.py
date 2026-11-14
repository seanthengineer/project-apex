"""Comparison coordinate (registration), official vs model time deltas, flag exposure."""

from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from csynth import circuit, lines_for, synthetic_tel

from apex.corners.flags import exposure_table, sector_flag_intervals
from apex.corners.regions import CornerZone
from apex.corners.registration import (
    METHODS,
    car_stations,
    register,
    register_all,
    resample_on_stations,
    station_spread,
    stations_at,
    step_on_stations,
)
from apex.corners.timing import (
    checkpoint_table,
    largest_window_change,
    official_sector_deltas,
    zone_deltas,
)


@pytest.fixture(scope="module")
def synthetic_pair():
    ref, _, _ = circuit()
    a, ta, sa = synthetic_tel(5, driver="AAA", lap=3, speed_offset=0.0)
    b, tb, sb = synthetic_tel(6, driver="BBB", lap=4, speed_offset=-1.0)
    lines = lines_for(ta)
    tracks = {r: register_all(t, ref, lines) for r, t in (("A", a), ("B", b))}
    return SimpleNamespace(ref=ref, lines=lines, a=a, b=b, ta=ta, tb=tb, sa=sa, sb=sb,
                           tracks=tracks)


def test_registration_recovers_true_car_stations(synthetic_pair):
    p = synthetic_pair
    a0, a1 = p.a.raw.anchors.t_start, p.a.raw.anchors.t_end
    inlap = (p.a.car_t >= a0) & (p.a.car_t <= a1)
    for m in METHODS:
        s = car_stations(p.tracks["A"][m], p.a)
        err = np.abs(s[inlap] - p.sa[inlap])
        assert np.all(np.isfinite(err))
        limit = 15.0 if m == "B" else 6.0       # B: integrated distance, no positions
        assert np.median(err) < limit, (m, np.median(err))
    spread = station_spread(p.tracks["A"], p.a)
    assert spread.shape == p.a.car_t.shape and np.nanmax(spread[inlap]) < 60


def test_unknown_method_and_coverage_handling(synthetic_pair):
    p = synthetic_pair
    with pytest.raises(ValueError, match="unknown registration method"):
        register(p.a, p.ref, p.lines, "Z")
    tr = p.tracks["A"]["D"]
    s = stations_at(tr, np.array([tr.t[0] - 1.0, tr.t[0], tr.t[-1] + 1.0]))
    assert np.isnan(s[0]) and np.isfinite(s[1]) and np.isnan(s[2])


def test_resampling_marks_gaps_and_holds_discrete_channels():
    st = np.array([0.0, 10.0, 20.0, 100.0, np.nan])
    v = np.array([100.0, 110.0, 120.0, 200.0, 999.0])
    g = np.array([-5.0, 5.0, 15.0, 50.0, 100.0, 105.0])
    r = resample_on_stations(st, v, g, max_gap_m=30.0)
    assert np.isnan(r[0]) and r[1] == 105.0 and r[2] == 115.0
    assert np.isnan(r[3]) and r[4] == 200.0 and np.isnan(r[5])
    h = step_on_stations(st, np.array([0, 1, 1, 0, 1]), np.array([5.0, 10.0, 99.0]))
    assert h.tolist() == [0.0, 1.0, 1.0]


def test_official_sector_deltas_are_exact_integers():
    a = dict(sector1_ms=36009, sector2_ms=41659, sector3_ms=24858, lap_time_ms=102526)
    b = dict(sector1_ms=36079, sector2_ms=42073, sector3_ms=25211, lap_time_ms=103363)
    o = official_sector_deltas(a, b)
    assert o.delta_ms.tolist() == [-70, -414, -353, -837]
    assert o.cumulative_delta_ms.tolist() == [-70, -484, -837, -837]
    with pytest.raises(ValueError, match="sum"):
        official_sector_deltas({**a, "lap_time_ms": 102527}, b)
    with pytest.raises(ValueError, match="missing"):
        official_sector_deltas({**a, "sector2_ms": None}, b)


def test_anchored_methods_reproduce_official_checkpoints(synthetic_pair):
    p = synthetic_pair
    off = official_sector_deltas(p.a.meta, p.b.meta)
    ck = checkpoint_table(p.tracks["A"], p.tracks["B"], p.lines, off)
    d = ck[ck.method == "D"]
    assert np.all(np.abs(d.error_ms) < 2.0)
    fin = ck[(ck.checkpoint == "finish") & (ck.method == "B")]
    assert abs(float(fin.error_ms.iloc[0])) < 2.0      # B is anchored at start and finish


def test_zone_deltas_partition_the_lap_and_status_rule(synthetic_pair):
    p = synthetic_pair
    L = p.lines.length
    cuts = [0.0, 1500.0, 3200.0, L]
    zones = [CornerZone(i + 1, cuts[i], cuts[i + 1], 0.5 * (cuts[i] + cuts[i + 1]), 1, 1, 1, 1,
                        name=f"Z{i + 1}") for i in range(3)]
    long, summ = zone_deltas(p.tracks["A"], p.tracks["B"], zones)
    for m, g in long.groupby("method"):
        total = 1e3 * ((p.tracks["A"][m].time_at(np.array([L]))[0]
                        - p.tracks["A"][m].time_at(np.array([0.0]))[0])
                       - (p.tracks["B"][m].time_at(np.array([L]))[0]
                          - p.tracks["B"][m].time_at(np.array([0.0]))[0]))
        assert g.delta_ms.sum() == pytest.approx(total, abs=1e-6)
    assert set(summ.status) <= {"indicative", "unresolved"}
    # B is 1 m/s slower everywhere: every zone loses time for B, so A - B < 0
    assert (summ.max_delta_ms < 0).all()
    big = summ[summ.min_delta_ms.abs() > 160]
    assert (big.status == "indicative").all()


def test_status_rule_with_controlled_tracks():
    class Lin:
        def __init__(self, v, extra=0.0, at=1e9):
            self.v, self.extra, self.at = v, extra, at

        def time_at(self, s):
            s = np.asarray(s, dtype=float)
            return s / self.v + np.where(s > self.at, self.extra, 0.0)

    z = [CornerZone(1, 0.0, 100.0, 50.0, 1, 1, 1, 1, name="Z1")]
    big = {"D": Lin(50, 0.5, 50), "B": Lin(50, 0.4, 50)}
    _, s = zone_deltas(big, {"D": Lin(50), "B": Lin(50)}, z, sigma_eps_s=0.040)
    assert s.status.iloc[0] == "indicative" and s.primary_delta_ms.iloc[0] == pytest.approx(500)
    mixed = {"D": Lin(50, 0.5, 50), "B": Lin(50, -0.4, 50)}
    _, s = zone_deltas(mixed, {"D": Lin(50), "B": Lin(50)}, z)
    assert s.status.iloc[0] == "unresolved" and not s.same_sign.iloc[0]
    small = {"D": Lin(50, 0.1, 50), "B": Lin(50, 0.12, 50)}
    _, s = zone_deltas(small, {"D": Lin(50), "B": Lin(50)}, z)
    assert s.status.iloc[0] == "unresolved"


def test_largest_window_change_finds_a_step():
    g = np.arange(0.0, 1000.0, 5.0)
    c = np.where(g >= 500, 0.2, 0.0)
    j, at = largest_window_change(c, g, 60.0)
    assert j == pytest.approx(0.2) and 440 <= at <= 500
    with pytest.raises(ValueError):
        largest_window_change(c, g, 1.0)


def test_sector_flag_intervals_and_exposure():
    rc = pd.DataFrame({"session_time_s": [10.0, 11.0, 12.0, 20.0, 20.0, 30.0],
                       "flag": ["YELLOW", "YELLOW", "DOUBLE YELLOW", "CLEAR", "CLEAR", "YELLOW"],
                       "scope": ["Sector"] * 6, "sector": [5, 4, 5, 5, 4, 7]})
    iv = sector_flag_intervals(rc, session_end_s=99.0)
    r5 = iv[iv.sector == 5].iloc[0]
    assert (r5.flag, r5.on_s, r5.off_s) == ("DOUBLE YELLOW", 10.0, 20.0)
    assert iv[iv.sector == 7].off_s.iloc[0] == 99.0

    class Lin:  # car at 50 m/s from t = 0 at station 0
        _sig_mono = np.array([-100.0, 10000.0])

        def time_at(self, s):
            return np.asarray(s, dtype=float) / 50.0

    spans = pd.DataFrame({"number": [5, 4], "start_m": [100.0, 600.0],
                          "end_m": [200.0, 700.0]})
    ex = exposure_table(Lin(), spans, iv[iv.sector.isin([4, 5])], 5000.0, margin_s=1.0)
    s5, s4 = ex.set_index("sector").loc[5], ex.set_index("sector").loc[4]
    assert not s5.exposed and s5.clearance_s == pytest.approx(5.0)   # in span 2-4 s
    assert s4.exposed and s4.overlap_s == pytest.approx(2.0)         # in span 12-14 s
