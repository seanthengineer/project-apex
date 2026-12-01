"""M08 R0 counterfactual streams, lap pairing and absorption statistics (apex.integrity.timing)."""

import copy

import numpy as np
import pandas as pd
import pytest

from apex.alignment.method_e import MethodEConfig
from apex.alignment.session import build_session_reference
from apex.alignment.synthetic import SimOptions, figure_eight_circuit, simulate_lap
from apex.integrity import timing as it


def stream():
    """Two cars; car 1 sends S1 and S2 in separate messages, car 44 in one message, car 1 then
    an S1 without a following S2."""
    L = lambda d: {"Lines": d}  # noqa: E731
    return [
        ["00:10:00.000", L({"1": {"NumberOfLaps": 1}})],
        ["00:10:30.100", L({"1": {"Sectors": {"0": {"Value": "30.000", "Segments": {}}}}})],
        ["00:10:31.000", L({"44": {"Sectors": {"0": {"Value": "30.500"}, "1": {"Value": "40.250"}}}})],
        ["00:11:10.300", L({"1": {"Sectors": {"1": {"Value": "40.000"}}}})],
        ["00:11:30.000", L({"1": {"Sectors": {"2": {"Value": "20.000"}},
                                  "LastLapTime": {"Value": "1:30.000"}}})],
        ["00:12:00.400", L({"1": {"Sectors": {"0": {"Value": "1:00.500"}}}})],
        ["00:12:01.000", {"SessionStatus": "x"}],
    ]


def test_sector_pairs_follow_the_stream_order():
    p = it.sector_pairs(stream())
    full = [x for x in p if x.s2_ts is not None]
    assert [(x.driver, x.s1_value, x.s2_value) for x in full] == [
        ("44", "30.500", "40.250"), ("1", "30.000", "40.000")]
    assert [(x.driver, x.s1_value) for x in p if x.s2_ts is None] == [("1", "1:00.500")]


def test_consistent_error_moves_values_only_and_never_touches_the_input():
    s = stream()
    before = copy.deepcopy(s)
    err = it.draw_errors(it.sector_pairs(s), seed=1, values_ms=(50,))
    out = it.counterfactual_stream(s, "consistent", err)
    assert s == before
    assert [e[0] for e in out] == [e[0] for e in s]               # receipt times fixed
    assert out[1][1]["Lines"]["1"]["Sectors"]["0"] == {"Value": "29.950", "Segments": {}}
    assert out[3][1]["Lines"]["1"]["Sectors"]["1"]["Value"] == "40.050"
    assert out[2][1]["Lines"]["44"]["Sectors"] == {"0": {"Value": "30.450"},
                                                   "1": {"Value": "40.300"}}
    assert out[4] == s[4] and out[5] == s[5] and out[6] == s[6]   # S3, lap time, open pair


def test_s2only_and_identity_modes():
    s = stream()
    err = it.draw_errors(it.sector_pairs(s), seed=1, values_ms=(-20,))
    o = it.counterfactual_stream(s, "s2only", err)
    assert o[1][1]["Lines"]["1"]["Sectors"]["0"]["Value"] == "30.000"
    assert o[3][1]["Lines"]["1"]["Sectors"]["1"]["Value"] == "39.980"
    assert it.counterfactual_stream(s, "identity", err) == s
    with pytest.raises(ValueError):
        it.counterfactual_stream(s, "nonsense", err)


def test_physical_shift_moves_the_s1_message_later_and_keeps_the_stream_sorted():
    s = stream()
    err = it.draw_errors(it.sector_pairs(s), seed=1, values_ms=(150,))
    o = it.counterfactual_stream(s, "physical", err)
    ts = [it.clock_s(e[0]) for e in o]
    assert ts == sorted(ts)
    moved = [e for e in o if e[0] == "00:10:30.250"]
    assert moved and moved[0][1]["Lines"]["1"]["Sectors"]["0"]["Value"] == "30.150"
    assert "0" not in o[1][1]["Lines"]["1"]["Sectors"]
    s2 = [e for e in o if e[0] == "00:11:10.300"][0]
    assert s2[1]["Lines"]["1"]["Sectors"]["1"]["Value"] == "39.850"


def test_errors_are_per_pair_and_reproducible():
    p = it.sector_pairs(stream())
    a, b = it.draw_errors(p, seed=7), it.draw_errors(p, seed=7)
    assert a == b and set(a.values()) <= {x / 1000 for x in it.ERRORS_MS}
    assert it.value_str(61.25, "1:00.000") == "1:01.250" and it.value_s("1:01.250") == 61.25


def test_pair_laps_attaches_each_pair_to_the_lap_with_those_values():
    s = stream()
    p = it.sector_pairs(s)
    err = it.draw_errors(p, seed=3)
    td = pd.to_timedelta
    laps = pd.DataFrame(dict(DriverNumber=["1", "1", "44"], Driver=["VER", "VER", "HAM"],
                             LapNumber=[2, 3, 2], Sector1Time=td([30.0, 31.0, 30.5], unit="s"),
                             Sector2Time=td([40.0, 41.0, 40.25], unit="s"),
                             LapStartTime=td([600.0, 690.0, 600.5], unit="s"),
                             Time=td([690.0, 780.0, 691.0], unit="s")))
    m = it.pair_laps(p, laps, err)
    got = {(r.driver, r.lap_number): r.e_s for r in m.itertuples() if r.pair_status == "paired"}
    assert got == {("VER", 2): err[("1", "00:10:30.100")],
                   ("HAM", 2): err[("44", "00:10:31.000")]}


def test_absorption_recovers_a_known_slope_with_group_bootstrap():
    rng = np.random.default_rng(0)
    e = rng.choice([-150, -50, -20, 20, 50, 150], 400).astype(float)
    g = np.repeat(np.arange(10), 40)
    r0 = it.absorption(rng.normal(0, 5, 400), e, g, n_boot=500)
    r1 = it.absorption(0.3 * e + rng.normal(0, 5, 400), e, g, n_boot=500)
    assert abs(r0["beta"]) < 0.02 and r0["lo"] < 0.01 and r0["hi"] > -0.01
    assert r1["beta"] == pytest.approx(0.3, abs=0.02) and r1["lo"] > 0.25
    assert np.isnan(it.absorption([1, 2], [1, 1], [0, 0])["beta"])


def test_d_all_passes_through_the_official_anchors_and_k0_ignores_them():
    ref, kappa = figure_eight_circuit()
    laps = [simulate_lap(ref, kappa, SimOptions(lag=0.09, t0=1000.0 + 200 * s), seed=s)[0]
            for s in range(4)]
    cfg = MethodEConfig()
    sref, lines = build_session_reference(laps[1:], cfg)
    raw = laps[0]
    a = raw.anchors
    p = it.predict_crossings(raw, sref, lines, cfg, all_anchors=(a.t_s1, a.t_s2))
    assert p["D-all"][0] == pytest.approx(a.t_s1, abs=1e-4)
    assert p["D-all"][1] == pytest.approx(a.t_s2, abs=1e-4)
    q = it.predict_crossings(raw, sref, lines, cfg, all_anchors=(a.t_s1 + 0.1, a.t_s2 - 0.1))
    assert q["K0"] == p["K0"] and q["D"] == p["D"]
    assert q["D-all"][1] - q["D-all"][0] == pytest.approx(a.t_s2 - a.t_s1 - 0.2, abs=2e-4)
