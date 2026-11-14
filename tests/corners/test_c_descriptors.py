"""Bracketed corner descriptors: braking, minimum speed, throttle recovery, sampling."""

import numpy as np
import pytest
from csynth import channel_state, circuit, hand_lap, synthetic_tel

from apex.corners.descriptors import EventThresholds, compare_station_event, zone_events
from apex.corners.regions import CornerZone, define_zones
from apex.corners.telemetry import longitudinal_acceleration

T = np.arange(15) * 0.25
V = [300, 300, 280, 240, 200, 160, 130, 120, 122, 130, 145, 160, 175, 190, 205]
THR = [100, 100, 0, 0, 0, 0, 10, 15, 30, 60, 100, 100, 100, 100, 100]
BRK = [False, False, True, True, True, True] + [False] * 9


def zone_for(x, **kw):
    return CornerZone(zone_id=1, start_m=float(x[0]), end_m=float(x[-1]),
                      apex_ref_m=float(x[7]), v_min_ref_kmh=120, v_start_ref_kmh=300,
                      v_end_ref_kmh=205, prominence_kmh=100, name="T1",
                      exit_ref_m=float(x[11]), **kw)


def events(v=V, thr=THR, brk=BRK, t=T, **kw):
    tel, x = hand_lap(t, v, thr, brk)
    acc = longitudinal_acceleration(tel.car_t, tel.raw.speed_ms)
    return zone_events(tel, x, zone_for(x), EventThresholds(**kw), accel=acc), x


def test_braking_minimum_and_throttle_events_are_bracketed_by_samples():
    e, x = events()
    assert e["status"] == "ok" and e["n_samples"] == 15
    assert (e["lift_lo_m"], e["lift_hi_m"]) == (x[1], x[2])
    assert (e["brake_on_lo_m"], e["brake_on_hi_m"]) == (x[1], x[2])
    assert e["decel_kind"] == "lift"          # same interval: reported as the lift
    assert (e["brake_off_lo_m"], e["brake_off_hi_m"]) == (x[5], x[6])
    assert e["brake_samples"] == 4
    assert e["brake_duration_lo_s"] == pytest.approx(0.75)
    assert e["brake_duration_hi_s"] == pytest.approx(1.25)
    assert e["min_speed_kmh"] == 120 and e["min_speed_t"] == T[7]
    assert e["min_speed_lo_m"] == pytest.approx(0.5 * (x[6] + x[7]))
    assert e["min_speed_parabola_kmh"] < 120  # derived between-sample estimate
    assert (e["pickup_lo_m"], e["pickup_hi_m"]) == (x[7], x[8])
    assert (e["full_throttle_lo_m"], e["full_throttle_hi_m"]) == (x[9], x[10])
    assert e["entry_speed_max_kmh"] == 300
    assert e["exit_ref_speed_kmh"] == pytest.approx(160)   # sample exactly at exit_ref
    # derived: (v(t_min + 1 s) - v_min) / 1 s = (160 - 120) / 3.6
    assert e["exit_accel_ms2"] == pytest.approx(40 / 3.6)
    assert e["peak_decel_ms2"] < -30           # ~ -44 m/s^2 over the 1 s window
    assert 0 < e["brake_share"] < 0.5


def test_brake_before_lift_is_reported_as_brake_onset():
    brk = [False, True, True, True, True, True] + [False] * 9   # left-foot overlap
    thr = [100, 100, 100, 0, 0, 0, 10, 15, 30, 60, 100, 100, 100, 100, 100]
    e, x = events(thr=thr, brk=brk)
    assert e["decel_kind"] == "brake_on"
    assert (e["decel_onset_lo_m"], e["decel_onset_hi_m"]) == (x[0], x[1])
    assert (e["lift_lo_m"], e["lift_hi_m"]) == (x[2], x[3])


def test_lift_only_corner_and_brake_already_on():
    e, _ = events(brk=[False] * 15)
    assert not e["braked"] and e["decel_kind"] == "lift"
    assert np.isnan(e["brake_on_m"]) and np.isnan(e["brake_off_m"])
    e2, _ = events(brk=[True] * 6 + [False] * 9, thr=[0] * 6 + THR[6:])
    assert e2["braked"]                         # braking observed, but its start is not
    assert np.isnan(e2["brake_on_m"]) and e2["decel_kind"] == "none"


def test_full_throttle_requires_sustain_and_ignores_out_of_range_values():
    thr = [100, 100, 0, 0, 0, 0, 10, 15, 100, 30, 104, 100, 100, 100, 100]
    e, x = events(thr=thr)
    # sample 8 is a 0.25 s spike; sample 10 is invalid (104 %) -> first sustained is 11
    assert (e["full_throttle_lo_m"], e["full_throttle_hi_m"]) == (x[10], x[11])
    e_short, x = events(thr=thr, sustain_s=0.0)
    assert e_short["full_throttle_hi_m"] == x[8]


def test_insufficient_samples_and_bad_input():
    tel, x = hand_lap(T, V, THR, BRK)
    z = CornerZone(1, x[3] + 0.1, x[4] + 0.1, x[4], 1, 1, 1, 1)
    assert zone_events(tel, x, z)["status"] == "insufficient samples"
    with pytest.raises(ValueError):
        zone_events(tel, x[:-1], zone_for(x))
    s = x.copy()
    s[:5] = np.nan                               # unregistered samples are skipped
    assert zone_events(tel, s, zone_for(x))["n_samples"] == 10


def test_synthetic_true_transitions_lie_inside_brackets_with_irregular_sampling():
    ref, _, profile = circuit()
    sig, v = profile
    zones = define_zones(sig, v * 3.6, ref.length, prominence_kmh=15)
    fine = np.arange(0.0, ref.length, 0.05)
    brake, thr = channel_state(fine, profile)
    on = fine[1:][brake[1:] & ~brake[:-1]]
    full = fine[1:][(thr[1:] == 100) & (thr[:-1] < 100)]
    for seed, opts in ((1, {}), (2, {"outages": ((30.0, 31.2),)})):
        tel, truth, car_sigma = synthetic_tel(seed, **opts)
        checked = 0
        for z in zones:
            e = zone_events(tel, car_sigma, z)
            assert e["status"] == "ok"
            assert e["min_speed_kmh"] >= 3.6 * v.min() - 1.0   # sampled >= true minimum
            if np.isfinite(e["brake_on_m"]):
                inside = on[(on >= e["brake_on_lo_m"]) & (on <= e["brake_on_hi_m"])]
                assert inside.size >= 1
                checked += 1
            if np.isfinite(e["full_throttle_m"]):
                inside = full[(full >= e["full_throttle_lo_m"] - 1e-6)
                              & (full <= e["full_throttle_hi_m"] + 1e-6)]
                assert inside.size >= 1
        assert checked >= 3


def test_compare_station_event_requires_disjoint_brackets_for_every_method():
    import pandas as pd
    a = pd.DataFrame({"method": ["B", "D"], "zone_id": [1, 1], "x_lo_m": [100.0, 102.0],
                      "x_hi_m": [110.0, 112.0], "x_m": [105.0, 107.0]})
    b = a.copy()
    b[["x_lo_m", "x_hi_m", "x_m"]] += np.array([[20.0] * 3, [5.0] * 3])
    r = compare_station_event(a, b, "x").iloc[0]
    assert r.diff_m_min == -20.0 and r.diff_m_max == -5.0
    assert not r.all_methods_disjoint           # D brackets overlap
    b.loc[1, ["x_lo_m", "x_hi_m", "x_m"]] = [130.0, 140.0, 135.0]
    assert compare_station_event(a, b, "x").iloc[0].all_methods_disjoint
