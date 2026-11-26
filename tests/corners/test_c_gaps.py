"""Gap-aware descriptors (M05 correction, 26 Nov 2026; audit findings F3, F4, F7).

Every test builds a hand lap, removes samples with drop_samples (which records their times)
and checks that the retained samples are not treated as neighbours across the removed data.
The default (M04) path must stay exactly as published, so several tests compare both paths.
"""

from dataclasses import replace

import numpy as np
import pytest
from csynth import hand_lap

from apex.corners.descriptors import EventThresholds, lap_zone_table, zone_events
from apex.corners.gaps import (
    GapPolicy,
    bridge_distance_bound,
    bridged_lap,
    interp_supported,
    known_sequence,
    removed_between,
    removed_intervals,
    speed_support,
)
from apex.corners.regions import CornerZone
from apex.corners.telemetry import LapTelemetry, drop_samples

GP = GapPolicy(max_dt_s=0.6)


def zone(x, *, exit_i=None, entry_i=1, apex_i=None):
    n = len(x)
    return CornerZone(zone_id=1, start_m=float(x[0]), end_m=float(x[-1]),
                      apex_ref_m=float(x[apex_i if apex_i is not None else n // 2]),
                      v_min_ref_kmh=100, v_start_ref_kmh=300, v_end_ref_kmh=200,
                      prominence_kmh=100, name="TX", entry_ref_m=float(x[entry_i]),
                      exit_ref_m=float(x[exit_i if exit_i is not None else n - 2]))


def lap(v, thr, brk, dt=0.25, t=None):
    t = np.arange(len(v)) * dt if t is None else np.asarray(t, float)
    tel, x = hand_lap(t, v, np.asarray(thr, float), np.asarray(brk, bool))
    return tel, x


def drop(tel, x, idx):
    m = np.zeros(len(x), bool)
    m[list(idx)] = True
    return drop_samples(tel, m), x[~m]


# ------------------------------------------------------------------ bookkeeping
def test_drop_samples_records_removed_times_and_merges_them():
    tel, x = lap([300, 290, 280, 270, 260, 250], [100] * 6, [False] * 6)
    a, xa = drop(tel, x, [1])
    assert a.meta["removed_car_t"] == (0.25,)
    b = drop_samples(a, np.array([False, False, True, False, False]))   # removes t = 0.75
    assert b.meta["removed_car_t"] == (0.25, 0.75)
    assert removed_between(b).tolist() == [True, True, False]
    assert removed_between(tel).tolist() == [False] * 5


def test_known_sequence_marks_unknown_removed_and_long_intervals():
    t = np.array([0.0, 0.25, 0.5, 0.75, 1.75, 2.0])
    known = np.array([True, False, True, True, True, True])
    removed_after = np.array([False, False, True, False, False])
    K, hid = known_sequence(t, known, removed_after, max_dt_s=0.6)
    assert K.tolist() == [0, 2, 3, 4, 5]
    assert hid.tolist() == [True, True, True, False]   # unknown, removed, 1.0 s > 0.6 s


def test_supported_interpolation_never_bridges_removed_or_nan_samples():
    v = np.array([100.0, 110.0, np.nan, 130.0, 140.0])
    ra = np.array([False, False, False, True])
    F, ok = speed_support(v, ra)
    assert F.tolist() == [0, 1, 3, 4] and ok.tolist() == [True, False, False]
    x = np.array([0.0, 10.0, 30.0, 40.0])
    y, gap = interp_supported(x, v[F], ok, [5.0, 20.0, 35.0, 30.0, -1.0])
    assert y[0] == pytest.approx(105.0)
    assert np.isnan(y[1]) and gap[1] == 20.0           # across the NaN sample
    assert np.isnan(y[2]) and gap[2] == 10.0           # across a removed sample
    assert y[3] == 130.0 and gap[3] == 0.0             # exact hit is a measurement
    assert np.isnan(y[4])


# ------------------------------------------------------------------ F4 brake events
def test_hidden_brake_reapplication_widens_the_last_brake_on_bracket():
    # OFF -> ON -> [removed] -> ON at the minimum: a later OFF -> ON may be hidden
    v = [300, 290, 250, 210, 180, 150, 130, 120, 125, 140]
    brk = [False, False, True, True, False, False, True, True, False, False]
    thr = [100, 100, 0, 0, 0, 0, 0, 0, 50, 100]
    tel, x = lap(v, thr, brk)
    c, xc = drop(tel, x, [4, 5])                         # the release and re-application
    e = zone_events(c, xc, zone(xc), gaps=GP)
    assert (e["brake_on_lo_m"], e["brake_on_hi_m"]) == (x[1], x[6])
    assert e["brake_on_support"] == "widened"
    m04 = zone_events(c, xc, zone(xc))                   # published path: unchanged rule
    assert (m04["brake_on_lo_m"], m04["brake_on_hi_m"]) == (x[1], x[2])


def test_whole_brake_application_hidden_in_a_gap_is_ambiguous_not_absent():
    v = [300, 290, 250, 210, 180, 150, 130, 120, 125, 140]
    brk = [False, False, True, True, True, True, False, False, False, False]
    thr = [100, 100, 0, 0, 0, 0, 0, 0, 50, 100]
    tel, x = lap(v, thr, brk)
    c, xc = drop(tel, x, [2, 3, 4, 5])                   # OFF -> [gap] -> OFF at the minimum
    e = zone_events(c, xc, zone(xc), gaps=GP)
    assert np.isnan(e["brake_on_m"]) and e["brake_on_support"] == "ambiguous"
    e2 = zone_events(tel, x, zone(x), gaps=GP)
    assert e2["brake_on_support"] == "observed"
    tel3, x3 = lap(v, thr, [False] * 10)
    assert zone_events(tel3, x3, zone(x3), gaps=GP)["brake_on_support"] == "absent"


def test_gap_before_brake_on_is_irrelevant_to_brake_off_and_hidden_release_widens_it():
    # braking continues past the minimum (sample 8); release between samples 10 and 11
    v = [300, 300, 290, 250, 210, 180, 150, 130, 120, 125, 140, 160]
    brk = [False, False, False] + [True] * 8 + [False]
    thr = [100, 100, 100, 0, 0, 0, 0, 0, 0, 0, 50, 100]
    tel, x = lap(v, thr, brk)
    c, xc = drop(tel, x, [1])                            # gap on the straight, before braking
    e = zone_events(c, xc, zone(xc), gaps=GP)
    assert (e["brake_off_lo_m"], e["brake_off_hi_m"]) == (x[10], x[11])
    assert e["brake_off_support"] == "observed"
    # ON at the minimum -> [gap] -> ON -> OFF: the first release may be hidden in the gap
    c2, xc2 = drop(tel, x, [9])
    e2 = zone_events(c2, xc2, zone(xc2), gaps=GP)
    assert (e2["brake_off_lo_m"], e2["brake_off_hi_m"]) == (x[8], x[11])
    assert e2["brake_off_support"] == "widened"
    assert e2["brake_on_support"] == "observed"          # the gap is after the minimum
    # ON -> [gap] -> OFF: the release lies inside the bracket that spans the gap
    c3, xc3 = drop(tel, x, [10])
    e3 = zone_events(c3, xc3, zone(xc3), gaps=GP)
    assert (e3["brake_off_lo_m"], e3["brake_off_hi_m"]) == (x[9], x[11])
    # a hidden re-application BEFORE the minimum cannot move the release earlier: the
    # release must follow the last onset, which is at or before the widened brake-on hi
    c4, xc4 = drop(tel, x, [5])
    e4 = zone_events(c4, xc4, zone(xc4), gaps=GP)
    assert e4["brake_on_support"] == "widened"
    assert (e4["brake_off_lo_m"], e4["brake_off_hi_m"]) == (x[10], x[11])


def test_release_is_never_bracketed_between_two_off_samples():
    # Codex cycle 2: ON at 1-3, ON sample 4 removed, OFF from 5; the brake-on bracket is
    # widened to sample 5 (a later onset could hide in the gap) - the release search must
    # not start at that OFF sample. The release lies between the last known ON and the
    # first known OFF.
    v = [300, 290, 250, 210, 180, 150, 130, 120, 125, 140]
    brk = [False, True, True, True, True, False, False, False, False, False]
    thr = [100, 0, 0, 0, 0, 0, 0, 0, 50, 100]
    tel, x = lap(v, thr, brk)
    c, xc = drop(tel, x, [4])
    e = zone_events(c, xc, zone(xc), gaps=GP)
    assert e["brake_on_support"] == "widened" and e["brake_on_hi_m"] == x[5]
    assert (e["brake_off_lo_m"], e["brake_off_hi_m"]) == (x[3], x[5])
    assert e["brake_duration_lo_s"] >= 0.0


def test_release_bracket_covers_a_hidden_later_pulse():
    # Codex cycle 3: ON 1-2, OFF 3-4, a hidden ON pulse (sample 5 removed), OFF 6-8 (min at
    # 8). The final onset may be the hidden pulse, so the final release may lie in (5, 6):
    # the release bracket must reach the first known OFF after the widened onset.
    v = [300, 290, 250, 210, 180, 150, 130, 120, 110, 125, 140, 160]
    brk = [False, True, True, False, False, True, False, False, False, False, False, False]
    thr = [100, 0, 0, 0, 0, 0, 0, 0, 0, 50, 100, 100]
    tel, x = lap(v, thr, brk)
    c, xc = drop(tel, x, [5])
    e = zone_events(c, xc, zone(xc, apex_i=8), gaps=GP)
    assert e["brake_on_hi_m"] == x[6]
    assert (e["brake_off_lo_m"], e["brake_off_hi_m"]) == (x[2], x[6])
    assert e["brake_off_support"] == "widened"


def test_full_throttle_hidden_in_a_gap_across_the_zone_end_is_ambiguous():
    # Codex cycle 3: the only full-throttle samples are removed, and the gap they leave
    # straddles the zone end: a (truncated) qualifying start may be hidden -> ambiguous
    v = [300, 250, 200, 150, 120, 130, 145, 160, 175, 190]
    thr = [100, 0, 0, 0, 0, 30, 60, 100, 100, 100]
    brk = [False, True, True, True] + [False] * 6
    tel, x = lap(v, thr, brk)
    c, xc = drop(tel, x, [7, 8])
    z = replace(zone(xc), end_m=float(0.5 * (x[7] + x[8])))
    e = zone_events(c, xc, z, gaps=GP)
    assert e["full_throttle_support"] == "ambiguous"


def test_unchanged_release_bracket_keeps_its_observed_label():
    # Codex verification: OFF -> ON -> [gap] -> ON at the minimum -> OFF; the contiguous final
    # ON -> OFF release is observed and must not be relabelled "widened"
    v = [300, 290, 250, 210, 180, 150, 140, 150, 170, 190]
    brk = [False, True, True, True, True, True, True, False, False, False]
    thr = [100, 0, 0, 0, 0, 0, 0, 50, 100, 100]
    tel, x = lap(v, thr, brk)
    c, xc = drop(tel, x, [4])
    e = zone_events(c, xc, zone(xc, apex_i=6), gaps=GP)
    assert (e["brake_off_lo_m"], e["brake_off_hi_m"]) == (x[6], x[7])
    assert e["brake_off_support"] == "observed"


def test_full_throttle_gap_from_before_the_minimum_across_the_zone_end_is_ambiguous():
    # Codex verification: 0 %, unknown at the minimum, unknown, 0 %; the zone ends between
    # the last two samples, so a truncated qualifying run could be hidden
    v = [300, 250, 200, 150, 140, 145, 160]
    thr = [100, 0, 0, 0, 104, 104, 0]
    brk = [False, True, True, True, False, False, False]
    tel, x = lap(v, thr, brk)
    z = replace(zone(x, apex_i=4), end_m=float(0.5 * (x[5] + x[6])))
    assert zone_events(tel, x, z, gaps=GP)["full_throttle_support"] == "ambiguous"


def test_gap_too_short_for_a_run_is_not_ambiguous_without_a_zone_end_crossing():
    # Codex verification: no zone-end crossing registered; a 0 % -> unknown -> 0 % gap of
    # exactly 0.5 s beyond the search cutoff cannot hold a 0.5 s run
    from apex.corners.descriptors import _sustained_full
    t = np.array([0.0, 0.25, 0.5, 0.75, 1.0])
    K = np.array([0, 1, 2, 4])
    hid = np.array([False, False, True])
    full = np.zeros(5, bool)
    assert _sustained_full(t, K, hid, full, 1, 2, 0.5, np.inf)[0] == "absent"


def test_last_event_bracket_never_extends_past_its_reference():
    # pickup searched up to the full-throttle sample; unknown throttle straddling it must
    # not push the bracket past that sample
    thr = np.array(ST, float)
    thr[7] = 104.0
    tel, x = lap(SV, thr, SB)
    e = zone_events(tel, x, zone(x), gaps=GP)
    assert e["pickup_hi_m"] <= e["full_throttle_hi_m"]


# ------------------------------------------------------------------ F4 sustained throttle
SV = [300, 280, 240, 200, 160, 130, 120, 125, 135, 150, 165, 180, 195, 210, 225]
ST = [100, 0, 0, 0, 0, 0, 0, 30, 100, 100, 100, 100, 100, 100, 100]
SB = [False, True, True, True, True, True, False] + [False] * 8


def test_sustain_across_removed_samples_is_not_confirmed():
    # audit counterexample: the first full sample's only retained neighbour in the 0.5 s
    # window is 0.75 s later, across removed samples. The published rule accepts it.
    thr = np.array(ST, float)
    thr[9] = 30.0                    # in reality the removed samples were not all full
    tel, x = lap(SV, thr, SB)
    c, xc = drop(tel, x, [9, 10])
    m04 = zone_events(c, xc, zone(xc))
    assert m04["full_throttle_hi_m"] == x[8]              # published behaviour (the defect)
    e = zone_events(c, xc, zone(xc), gaps=GP)
    assert e["full_throttle_hi_m"] == x[11]               # first verifiable sustained start
    assert e["full_throttle_lo_m"] == x[7]                # earliest feasible start: x[8]
    assert e["full_throttle_support"] == "widened"


def test_sustain_deadline_equality_and_short_gap_between_known_low_samples():
    tel, x = lap(SV, ST, SB)
    e = zone_events(tel, x, zone(x), gaps=GP)
    # 0.5 s after sample 8 is exactly sample 10: covered, no gap -> observed
    assert (e["full_throttle_lo_m"], e["full_throttle_hi_m"]) == (x[7], x[8])
    assert e["full_throttle_support"] == "observed"
    # removing sample 4 (braking phase, between known low samples 0.5 s apart) cannot hide
    # a qualifying 0.5 s full-throttle run before the minimum: the result is unchanged
    c, xc = drop(tel, x, [4])
    e2 = zone_events(c, xc, zone(xc), gaps=GP)
    assert (e2["full_throttle_lo_m"], e2["full_throttle_hi_m"]) == (x[7], x[8])
    assert e2["full_throttle_support"] == "observed"


def test_long_natural_sampling_gap_does_not_verify_sustain():
    t = np.r_[np.arange(10) * 0.25, 2.25 + 0.8, 2.25 + 1.05, 2.25 + 1.3]
    v = [300, 280, 240, 200, 160, 130, 120, 125, 135, 150, 190, 200, 210]
    thr = [100, 0, 0, 0, 0, 0, 0, 30, 30, 100, 100, 100, 100]
    brk = [False, True, True, True, True, True] + [False] * 7
    tel, x = lap(v, thr, brk, t=t)
    e = zone_events(tel, x, zone(x), gaps=GP)
    # 0.8 s between samples 9 and 10 exceeds the 0.6 s cadence limit: sample 9 cannot be
    # verified, sample 10 can; the onset lies between sample 8 (known 30 %) and sample 10
    assert e["full_throttle_hi_m"] == x[10] and e["full_throttle_lo_m"] == x[8]
    assert e["full_throttle_support"] == "widened"


def test_full_throttle_at_the_minimum_is_left_censored_and_zone_end_truncation_reported():
    v = [300, 250, 200, 150, 120, 130, 145]
    thr = [100, 0, 0, 0, 100, 100, 100]
    brk = [False, True, True, True, False, False, False]
    tel, x = lap(v, thr, brk)
    e = zone_events(tel, x, zone(x), gaps=GP)
    assert e["full_throttle_support"] == "left-censored"   # sample 6 is exactly the deadline
    tel2, x2 = lap(v[:6], thr[:6], brk[:6])
    e2 = zone_events(tel2, x2, zone(x2), gaps=GP)
    assert e2["full_throttle_support"] == "left-censored+truncated"   # zone ends first


def test_unknown_throttle_tail_is_not_verified_or_called_truncated():
    # Codex cycle 2: 0.25 s of known full throttle, then unknown (out-of-range) samples past
    # the sustain deadline while the zone continues: the start cannot be verified
    v = [300, 250, 200, 150, 120, 130, 145, 160, 175, 190, 205, 220]
    thr = [100, 0, 0, 0, 100, 100, 104, 104, 104, 30, 30, 30]
    brk = [False, True, True, True] + [False] * 8
    tel, x = lap(v, thr, brk)
    e = zone_events(tel, x, zone(x), gaps=GP)
    assert "truncated" not in str(e["full_throttle_support"])
    assert np.isnan(e["full_throttle_hi_m"])


def test_full_throttle_start_beyond_the_zone_end_is_not_reported():
    # the zone ends at sample 7; full throttle starts at sample 8 (outside the zone)
    v = [300, 250, 200, 150, 120, 130, 145, 160, 175, 190, 205]
    thr = [100, 0, 0, 0, 0, 20, 40, 60, 100, 100, 100]
    brk = [False, True, True, True] + [False] * 7
    tel, x = lap(v, thr, brk)
    z = replace(zone(x), end_m=float(x[7]))
    e = zone_events(tel, x, z, gaps=GP)
    assert np.isnan(e["full_throttle_hi_m"]) or e["full_throttle_hi_m"] <= z.end_m


def test_out_of_range_throttle_is_unknown_not_zero_or_not_full():
    thr = np.array(ST, float)
    thr[7] = 104.0                                         # invalid reading
    tel, x = lap(SV, thr, SB)
    m04 = zone_events(tel, x, zone(x))
    assert m04["pickup_lo_m"] == x[7]                      # published: invalid read as 0 %
    e = zone_events(tel, x, zone(x), gaps=GP)
    assert (e["pickup_lo_m"], e["pickup_hi_m"]) == (x[6], x[8])
    assert e["pickup_support"] == "widened"


# ------------------------------------------------------------------ F3/F4 speeds
def test_exit_reference_and_acceleration_are_not_read_across_removed_samples():
    tel, x = lap(SV, ST, SB)
    c, xc = drop(tel, x, [11])
    e = zone_events(c, xc, zone(xc, exit_i=10), gaps=GP)
    assert e["exit_ref_speed_kmh"] == 165                  # exact sample hit (x[10])
    zb = replace(zone(xc), exit_ref_m=0.5 * (x[10] + x[12]))
    e2 = zone_events(c, xc, zb, gaps=GP)
    assert np.isnan(e2["exit_ref_speed_kmh"]) and e2["exit_ref_support"] == "bridged"
    assert np.isfinite(zone_events(c, xc, zb)["exit_ref_speed_kmh"])   # published: silent
    # 1 s after the minimum (sample 6 at 1.5 s) is 2.5 s = sample 10: exact hit, supported
    assert e["exit_accel_ms2"] == pytest.approx((165 - 120) / 3.6)
    c3, xc3 = drop(tel, x, [10])
    e3 = zone_events(c3, xc3, zone(xc3), gaps=GP)
    assert np.isnan(e3["exit_accel_ms2"]) and e3["exit_accel_support"] == "bridged"


def test_peak_deceleration_is_computed_per_contiguous_block():
    tel, x = lap(SV, ST, SB)
    c, xc = drop(tel, x, [3])
    d = lap_zone_table(c, xc, [zone(xc)], gaps=GP).iloc[0]
    d0 = lap_zone_table(c, xc, [zone(xc)]).iloc[0]
    assert np.isfinite(d.peak_decel_ms2) and d.peak_decel_ms2 != d0.peak_decel_ms2


def test_min_speed_next_to_a_gap_widens_its_location_and_is_flagged():
    tel, x = lap(SV, ST, SB)
    c, xc = drop(tel, x, [5])
    e = zone_events(c, xc, zone(xc), gaps=GP)
    assert e["min_speed_kmh"] == 120 and e["min_gap_adjacent"]
    assert e["min_speed_lo_m"] == x[4]                     # full neighbour, not half-way
    assert e["min_speed_parabola_kmh"] == 120              # no 3-point fit across a gap


# ------------------------------------------------------------------ F7 failure paths
def test_zone_without_valid_speed_has_an_explicit_status_on_both_paths():
    tel, x = lap(SV, ST, SB)
    v = np.array(tel.speed_kmh)
    v[3:9] = 150.0                       # a 6-sample freeze: the M04 rule flags 4..8
    raw = replace(tel.raw, speed_ms=v / 3.6)
    t2 = LapTelemetry(raw=raw, throttle_pct=tel.throttle_pct, brake=tel.brake,
                      gear=tel.gear, rpm=np.full(len(v), 10000.0))
    z = replace(zone(x), start_m=float(x[4]), end_m=float(x[8]))
    for kw in ({}, {"gaps": GP}):
        assert zone_events(t2, x, z, **kw)["status"] == "no valid speed"


def test_gap_aware_table_has_a_fixed_schema_even_when_no_zone_is_usable():
    tel, x = lap(SV, ST, SB)
    far = replace(zone(x), start_m=1e6, end_m=1e6 + 10)
    d = lap_zone_table(tel, x, [far], gaps=GP)
    ok = lap_zone_table(tel, x, [zone(x)], gaps=GP)
    assert d.status.iloc[0] == "insufficient samples"
    assert list(d.columns) == list(ok.columns)
    assert {"entry_speed_max_kmh", "min_speed_kmh", "full_throttle_support"} <= set(d.columns)


def test_gap_aware_path_matches_the_published_path_on_clean_regular_data():
    tel, x = lap(SV, ST, SB)
    a = zone_events(tel, x, zone(x))
    b = zone_events(tel, x, zone(x), gaps=GP)
    for k, va in a.items():
        vb = b[k]
        assert (va == vb) or (isinstance(va, float) and np.isnan(va) and np.isnan(vb)), k


# ------------------------------------------------------------------ F1 bridge stress tests
def test_bridge_bounds_and_stress_profiles():
    # accelerating 170 -> 226 km/h over 1.44 s: hold bound |dv| T / 2, kinematic bound smaller
    v0, v1, T = 170 / 3.6, 226 / 3.6, 1.44
    assert bridge_distance_bound(v0, v1, T, np.inf, np.inf) == pytest.approx((v1 - v0) * T / 2)
    b = bridge_distance_bound(v0, v1, T)
    assert 0 < b < (v1 - v0) * T / 2
    assert bridge_distance_bound(v0, v1, 0.1) == 0.0     # not joinable within the limit
    t = np.array([0.0, 0.25, 0.5, 0.75, 2.19, 2.44])
    v = np.array([160, 165, 170, 170, 226, 230], float)
    tel, x = lap(v, [100] * 6, [False] * 6, t=t)
    gaps = [dict(t_prev=0.75, t_next=2.19, v_prev_kmh=170.0, v_next_kmh=226.0)]
    dist = {}
    for mode in (None, "early", "late"):
        bl = bridged_lap(tel, gaps, [mode])
        dist[mode] = np.trapezoid(bl.raw.speed_ms, bl.car_t)
    assert dist["late"] < dist[None] < dist["early"]
    assert dist["early"] - dist[None] == pytest.approx((v1 - v0) * T / 2, rel=0.05)


def test_removed_intervals_reports_neighbours_and_lap_edges():
    tel, x = lap([300, 300, 290, 280, 270, 260], [100] * 6, [False] * 6)
    m = np.array([True, False, False, True, True, False])
    g = removed_intervals(tel, m)
    assert g[0]["i_prev"] is None and g[0]["i_next"] == 1
    assert (g[1]["i_prev"], g[1]["i_next"], g[1]["n_removed"]) == (2, 5, 2)
    assert g[1]["t_next"] - g[1]["t_prev"] == pytest.approx(0.75)


def test_event_thresholds_unchanged():
    assert EventThresholds() == EventThresholds(98.0, 20.0, 0.5, 1.0)
