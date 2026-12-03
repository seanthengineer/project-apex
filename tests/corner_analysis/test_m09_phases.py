"""M09.3 per-lap phase extraction and qualification: synthetic known-answer fixtures.

A synthetic lap (0.25 s car samples): 300 km/h until the braking point t_b, brake on for
2.5 s while the speed falls linearly to 100 km/h, then +40 km/h per second; throttle 100 %
until t_b - 0.5 s, 0 % through the corner, 50 % at t_b + 3.0 s and 100 % from t_b + 3.25 s.
Stations are the integrated speed; registration methods are modelled as constant station
offsets. Every number below follows from these definitions; none is an empirical tolerance.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from apex.alignment.types import RawLap, TimingAnchors
from apex.corner_analysis.downstream import (
    cohort_profiles,
    lap_speeds,
    long_table,
    mask_unfit_speeds,
    pair_speeds,
    qualify_lap_speeds,
    stations_for,
)
from apex.corner_analysis.phases import (
    QUANTITIES,
    lap_table,
    pair_comparisons,
    qualify_lap,
)
from apex.corners.regions import CornerZone
from apex.corners.registration import METHODS
from apex.corners.telemetry import LapTelemetry, drop_samples
from apex.integrity.target import TargetLapIntegrity

DT, T_END, T_B = 0.25, 30.0, 10.0
SESSION = "2030_Synthetic_Grand_Prix"
REF = dict(passed=True, length_ratio=1.0, tolerance=0.02,
           phase_support={1: dict(laps=10, entry_laps=10, exit_laps=10)})


def speed_kmh(t, t_b=T_B):
    v = np.where(t < t_b, 300.0, 300.0 - 80.0 * (t - t_b))
    return np.where(t >= t_b + 2.5, np.minimum(300.0, 100.0 + 40.0 * (t - t_b - 2.5)), v)


def make_lap(t_b=T_B, driver="AAA", lap=1):
    t = np.arange(0.0, T_END + 1e-9, DT)
    v = speed_kmh(t, t_b)
    s = np.concatenate([[0.0], np.cumsum(0.5 * (v[1:] + v[:-1]) / 3.6 * DT)])
    thr = np.where(t < t_b - 0.5, 100.0, 0.0)
    thr = np.where(t >= t_b + 3.0, 50.0, thr)
    thr = np.where(t >= t_b + 3.25, 100.0, thr)
    brake = (t >= t_b) & (t < t_b + 2.5)
    gear = np.select([v > 250, v > 180, v > 130], [8, 6, 4], 3)
    rpm = 9000.0 + np.arange(len(t))              # never three identical (speed, rpm, gear)
    raw = RawLap(car_t=t, speed_ms=v / 3.6, pos_t=t, x=s, y=np.zeros_like(s),
                 z=np.zeros_like(s), anchors=TimingAnchors(0.0, 10.0, 20.0, T_END),
                 meta=dict(driver=driver, lap_number=lap))
    tel = LapTelemetry(raw, thr, brake, gear, rpm, meta=dict(driver=driver, lap_number=lap))
    return tel, s


def s_at(s, t):
    return float(np.interp(t, np.arange(0.0, T_END + 1e-9, DT), s))


_, S_REF = make_lap()
ZONE = CornerZone(zone_id=1, start_m=s_at(S_REF, 5.0), end_m=s_at(S_REF, 28.0),
                  apex_ref_m=s_at(S_REF, T_B + 2.5), v_min_ref_kmh=100.0,
                  v_start_ref_kmh=300.0, v_end_ref_kmh=300.0, prominence_kmh=200.0,
                  entry_ref_m=s_at(S_REF, T_B - 1.0), exit_ref_m=s_at(S_REF, T_B + 4.0),
                  name="Z1")


def stations(tel, offsets=None):
    t = tel.car_t
    full_t = np.arange(0.0, T_END + 1e-9, DT)
    v = speed_kmh(full_t, T_B if tel.meta["driver"] == "AAA" else T_B + 0.5)
    full_s = np.concatenate([[0.0], np.cumsum(0.5 * (v[1:] + v[:-1]) / 3.6 * DT)])
    s = np.interp(t, full_t, full_s)
    off = offsets or {}
    return {m: s + off.get(m, 0.0) for m in METHODS}


def tli(**kw):
    base = dict(anchor_dev_m=10.0, max_drift_m=20.0, min_support=0.9, feed_lag_s=0.02,
                lag_corr=0.99, interior_dev_m=float("nan"), interior_along_m=float("nan"),
                flag_anchor=False, flag_kinematic=False, flag_consensus=False, flag_lag=False,
                truth_displaced=False, assessed=True, truth_complete=False)
    return TargetLapIntegrity(**(base | kw))


def phases(tel, offsets=None, target=None, ref=REF):
    t = lap_table(tel, stations(tel, offsets), [ZONE])
    key = (tel.meta["driver"], tel.meta["lap_number"])
    return qualify_lap(t, [ZONE], key, SESSION, target=target, ref_check=ref)


def row(lp, q):
    r = lp.records
    return r[r.quantity == q].iloc[0]


# ------------------------------------------------------------------ extraction
def test_known_answer_events_and_speeds():
    tel, s = make_lap()
    lp = phases(tel, target=tli())
    b = row(lp, "brake_on")                          # last off 9.75 s, first on 10.00 s
    assert (b.low_D, b.high_D) == pytest.approx((s_at(s, 9.75), s_at(s, 10.0)))
    assert b.identity_D == "t=9.750..10.000"
    lift = row(lp, "lift")                           # last 100 % at 9.25 s, next 9.50 s
    assert (lift.low_D, lift.high_D) == pytest.approx((s_at(s, 9.25), s_at(s, 9.5)))
    assert row(lp, "min_speed_kmh").value_D == pytest.approx(100.0)
    assert row(lp, "gear_at_min").value_D == 3
    assert row(lp, "approach_ref_speed_kmh").value_D == pytest.approx(300.0)
    assert row(lp, "exit_ref_speed_kmh").value_D == pytest.approx(160.0)   # 100 + 40 x 1.5
    ft = row(lp, "full_throttle")                    # 50 % at 13.0 s, 100 % from 13.25 s
    assert (ft.low_D, ft.high_D) == pytest.approx((s_at(s, 13.0), s_at(s, 13.25)))
    assert {q.name for q in QUANTITIES} == set(lp.records.quantity)


def test_every_reading_preserved_for_all_four_methods():
    tel, _ = make_lap()
    off = {"B": 1.0, "C": -1.0, "D": 0.0, "E-path": 2.0}
    lp = phases(tel, off, target=tli())
    b = row(lp, "brake_on")
    for m in METHODS:
        assert b[f"value_{m}"] == pytest.approx(b.value_D + off[m])
    assert b.alignment == "agree"                    # offsets well inside the 20.8 m bracket
    assert b.eligibility == "conditional"            # location: target sensitivity flag


def test_disagreement_beyond_the_bracket_is_disclosed():
    tel, _ = make_lap()
    lp = phases(tel, {"E-path": 30.0}, target=tli())   # bracket width 300/3.6 x 0.25 = 20.8 m
    b = row(lp, "brake_on")
    assert b.alignment == "spread_disclosed"
    assert b.support_high - b.support_low == pytest.approx(30.0 + 20.83, abs=0.01)
    assert b.eligibility == "conditional"


def test_removed_samples_are_never_bridged():
    tel, _ = make_lap()
    t = tel.car_t
    gap = (t > 8.9) & (t < 9.6)                      # removes 9.0-9.5 s around the approach read
    lp = phases(drop_samples(tel, gap), target=tli())
    ap = row(lp, "approach_ref_speed_kmh")           # reference entry at 9.0 s
    assert ap.value_D is None or not np.isfinite(ap.value_D)
    assert "car_feed_continuity=fail" in ap.checks or "car_feed_continuity=not_assessed" \
        in ap.checks
    assert ap.eligibility in ("prohibited", "exploratory")
    lift = row(lp, "lift")                           # the lift lies inside the removed span
    assert lift.observation in ("unsupported", "measured")
    if lift.observation == "measured":               # bracket widened across the gap
        assert "flag:event bracket widened" in lift.checks


def test_minimum_search_domain_hole_is_flagged_not_supported():
    """M09-A2 (Codex cycle 1, V3): a removed sample inside the minimum-search domain but not
    next to the sampled minimum (12.5 s) leaves the true minimum possibly unobserved."""
    tel, _ = make_lap()
    intact = phases(tel, target=tli())
    assert row(intact, "min_speed_kmh").eligibility == "supported"
    assert "minimum-search domain" not in row(intact, "min_speed_kmh").checks
    t = tel.car_t
    cut = phases(drop_samples(tel, np.isclose(t, 11.5)), target=tli())
    mn = row(cut, "min_speed_kmh")
    assert mn.value_D == pytest.approx(100.0)
    assert "flag:minimum-search domain partly unobserved" in mn.checks
    assert mn.eligibility == "conditional"
    for q in ("min_speed", "gear_at_min"):
        assert "flag:minimum-search domain partly unobserved" in row(cut, q).checks


@pytest.mark.parametrize("cut_t", [12.75, 13.0])
def test_exit_acceleration_never_read_across_removed_data(cut_t):
    """M09-A2 (V4): 1 s after the minimum (12.5 s) is 13.5 s; a removed sample between them
    leaves the exit acceleration unsupported instead of 11.111 m/s2 across the hole."""
    tel, _ = make_lap()
    full = lap_table(tel, stations(tel), [ZONE])
    assert full[full.method == "D"].exit_accel_ms2.iloc[0] == pytest.approx(40 / 3.6)
    cut = drop_samples(tel, np.isclose(tel.car_t, cut_t))
    d = lap_table(cut, stations(cut), [ZONE])
    r = d[d.method == "D"].iloc[0]
    assert not np.isfinite(r.exit_accel_ms2) and r.exit_accel_support == "bridged"
    m05 = lap_table(cut, stations(cut), [ZONE], reader="m05")   # historical replay unchanged
    assert np.isfinite(m05[m05.method == "D"].exit_accel_ms2.iloc[0])


def test_full_throttle_sustain_to_an_unobserved_zone_end_is_flagged():
    """M09-A2 (V4): a sustain that reaches the zone end inside removed data is flagged; one
    completed well before the zone end is not."""
    tel, s = make_lap()
    z_end = s_at(S_REF, 13.5)                        # full throttle from 13.25 s, sustain 0.5 s
    short = CornerZone(zone_id=1, start_m=ZONE.start_m, end_m=z_end,
                       apex_ref_m=ZONE.apex_ref_m, v_min_ref_kmh=100.0, v_start_ref_kmh=300.0,
                       v_end_ref_kmh=200.0, prominence_kmh=200.0, entry_ref_m=ZONE.entry_ref_m,
                       exit_ref_m=s_at(S_REF, T_B + 2.75), name="Z1")
    t = tel.car_t
    cut = drop_samples(tel, (t > 13.3) & (t < 13.7))
    tab = lap_table(cut, stations(cut), [short])
    lp = qualify_lap(tab, [short], ("AAA", 1), SESSION, target=tli(), ref_check=REF)
    ft = row(lp, "full_throttle")
    # the gap-aware M04 descriptor already withholds a sustain that crosses unobserved data, so
    # the location is never reported as measured here (M09-A4 test correction: no skipped branch)
    assert ft.observation == "unsupported" and ft.eligibility in ("exploratory", "prohibited")
    assert pd.isna(ft.value)
    assert "zone end lies" not in row(phases(tel, target=tli()), "full_throttle").checks


def test_zone_end_guard_flags_only_an_unobserved_end():
    """The M09-A2 guard itself (_domain_support), on a crafted measured row: the flag is set
    when the zone end lies in an unobserved interval reached by the sustain, and not when the
    end is observed (control)."""
    from apex.corner_analysis.phases import _domain_support
    from apex.corners.descriptors import EventThresholds
    from apex.corners.gaps import GapPolicy
    tel, _ = make_lap()
    t = tel.car_t
    cut = drop_samples(tel, (t > 13.3) & (t < 13.7))          # 13.5 s removed
    st = stations(cut)["D"]
    row_ = dict(zone_id=1, status="ok", removed_intervals=0, max_gap_s=0.25,
                full_throttle_t_hi=13.25, min_speed_t=12.5)
    gp, thr = GapPolicy(), EventThresholds()

    def guard(end_t, lap):
        z = CornerZone(zone_id=1, start_m=ZONE.start_m, end_m=s_at(S_REF, end_t),
                       apex_ref_m=ZONE.apex_ref_m, v_min_ref_kmh=100.0,
                       v_start_ref_kmh=300.0, v_end_ref_kmh=200.0, prominence_kmh=200.0,
                       entry_ref_m=ZONE.entry_ref_m, exit_ref_m=s_at(S_REF, T_B + 2.75))
        d = pd.DataFrame([row_])
        _domain_support(d, lap, stations(lap)["D"], [z], thr, gp, mask_accel=True)
        return bool(d.zone_end_gap.iloc[0])

    assert len(st) == len(cut.car_t)
    assert guard(13.5, cut)                  # end inside the removed interval, sustain reaches it
    assert not guard(13.5, tel)              # control: same end, observed
    assert not guard(20.0, cut)              # control: end observed, far after the sustain


@pytest.mark.parametrize("target,loc,spd", [
    (None, "exploratory", "supported"),
    (tli(), "conditional", "supported"),
    (tli(flag_lag=True, feed_lag_s=0.9), "prohibited", "conditional"),
])
def test_target_integrity_integration(target, loc, spd):
    tel, _ = make_lap()
    lp = phases(tel, target=target)
    assert row(lp, "brake_on").eligibility == loc
    assert row(lp, "exit_ref_speed_kmh").eligibility == spd


def test_thin_reference_station_and_derived_quantities():
    tel, _ = make_lap()
    thin = REF | dict(phase_support={1: dict(laps=4, entry_laps=2, exit_laps=4)})
    lp = phases(tel, target=tli(), ref=thin)
    ap = row(lp, "approach_ref_speed_kmh")
    assert "position_reference_integrity=not_assessed" in ap.checks
    assert ap.eligibility == "exploratory"
    assert row(lp, "exit_ref_speed_kmh").eligibility == "supported"
    for q in ("peak_decel_g", "exit_accel_ms2"):
        r = row(lp, q)
        assert r.observation == "derived" and r.eligibility == "exploratory"


def test_absent_event_is_recorded_not_invented():
    tel, _ = make_lap()
    flat = LapTelemetry(tel.raw, tel.throttle_pct, np.zeros(len(tel.car_t), bool), tel.gear,
                        tel.rpm, meta=tel.meta)
    r = row(phases(flat, target=tli()), "brake_on")
    assert r.observation == "absent" and pd.isna(r.value)
    assert r.measurement_status == "not_applicable"


G1_FIELDS = ("session", "driver", "lap", "quantity", "other", "use", "claim_class", "unit",
             "basis", "value", "support_low", "support_high", "support_method",
             "spatial_step_m", "alignment", "comparison", "checks", "measurement_status",
             "eligibility", "binding", "material", "notes", "protocol_version",
             "analysis_version")


def _filled(x) -> bool:
    return isinstance(x, str) and x != "" or isinstance(x, (int, float)) and np.isfinite(x)


def test_every_phase_row_carries_g1_provenance():
    """Protocol F.1 / G.1 (amendment M09-A3): derived and absent rows included."""
    tel, _ = make_lap()
    flat = LapTelemetry(tel.raw, tel.throttle_pct, np.zeros(len(tel.car_t), bool), tel.gear,
                        tel.rpm, meta=tel.meta)
    for lp in (phases(tel, target=tli()), phases(flat, target=tli())):
        r = lp.records
        assert set(G1_FIELDS) <= set(r.columns)
        for c in ("session", "quantity", "unit", "claim_class", "basis", "measurement_status",
                  "protocol_version", "analysis_version"):
            assert all(_filled(x) for x in r[c]), c
        assert all(_filled(x) for x in r[r.observation.isin(("derived", "absent"))].notes)
        measured = r[r.observation == "measured"]
        assert all(_filled(x) for x in measured.checks)
        assert all(_filled(x) for x in measured.eligibility)
        stepped = measured[measured.quantity != "entry_speed_max_kmh"]   # window maximum
        assert stepped.spatial_step_m.notna().all()
    absent = row(phases(flat, target=tli()), "brake_on")
    assert absent.claim_class == "derived_descriptor"
    assert row(phases(tel, target=tli()), "peak_decel_g").claim_class == "derived_descriptor"


def test_not_compared_pair_rows_carry_identity_and_versions():
    """Amendment M09-A4: a comparison withheld because a side is not measured (derived
    quantity, absent event) still carries its identity, applicability and versions."""
    a, _ = make_lap()
    b, _ = make_lap(T_B + 0.5, driver="BBB", lap=2)
    pc = pair_comparisons(phases(a, target=tli()), phases(b, target=tli()), [ZONE],
                          target_a=tli(), target_b=tli())
    nc = pc[pc.comparison == ""]
    assert len(nc) and set(nc.quantity) >= {"peak_decel_g", "exit_accel_ms2"}
    for c in ("session", "unit", "claim_class", "basis", "measurement_status", "notes",
              "protocol_version", "analysis_version"):
        assert all(_filled(x) for x in nc[c]), c
    assert set(nc.measurement_status) == {"not_applicable"}
    assert (nc.session == SESSION).all() and (nc.claim_class == "conditional_comparison").all()
    assert nc.notes.str.startswith("not compared").all()


def test_downstream_rows_carry_spatial_step_and_pair_provenance():
    """Protocol F.1 / G.1 (amendment M09-A3): downstream station reads and comparisons."""
    a, _ = make_lap()
    b, _ = make_lap(T_B + 0.5, driver="BBB", lap=2)
    spa, spb = lap_speeds(a, stations(a), [ZONE]), lap_speeds(b, stations(b), [ZONE])
    d0 = spa[(spa.method == "D") & (spa.d_m == 0.0)].iloc[0]
    assert d0.step_m == pytest.approx(160.0 / 3.6 * DT, rel=0.1)     # v * dt at the exit
    ra, ma = qualify_lap_speeds(spa, ("AAA", 1), SESSION, ref_check=REF)
    rb, mb = qualify_lap_speeds(spb, ("BBB", 2), SESSION, ref_check=REF)
    assert set(G1_FIELDS) - {"zone"} <= set(ra.columns)
    assert ra.spatial_step_m.notna().all()
    assert ra.set_index("d_m").loc[0.0, "spatial_step_m"] == pytest.approx(d0.step_m)
    pr = pair_speeds(ma, mb, ("AAA", 1), ("BBB", 2), target_a=tli(), target_b=tli(),
                     recs_a=ra, recs_b=rb)
    for c in ("session", "use", "claim_class", "basis", "checks", "protocol_version",
              "analysis_version", "spatial_step_m"):
        assert c in pr.columns and all(_filled(x) for x in pr[c]), c
    sa, sb = ra.set_index("d_m").spatial_step_m, rb.set_index("d_m").spatial_step_m
    assert pr.set_index("d_m").spatial_step_m.to_dict() == {
        d: max(sa[d], sb[d]) for d in pr.d_m}
    # without lap records the comparison is unchanged apart from the step (backward compatible)
    plain = pair_speeds(ma, mb, ("AAA", 1), ("BBB", 2), target_a=tli(), target_b=tli())
    pd.testing.assert_frame_equal(plain.drop(columns="spatial_step_m"),
                                  pr.drop(columns="spatial_step_m"))


def test_pair_comparison_known_direction_and_determinism():
    a, _ = make_lap()
    b, _ = make_lap(T_B + 0.5, driver="BBB", lap=2)   # brakes 0.5 s (41.7 m) later
    pa, pb = phases(a, target=tli()), phases(b, target=tli())
    pc = pair_comparisons(pa, pb, [ZONE], target_a=tli(), target_b=tli())
    r = pc[pc.quantity == "brake_on"].iloc[0]
    assert r.comparison == "robust" and r.direction == -1
    assert r.delta == pytest.approx(-300 / 3.6 * 0.5, abs=1e-6)
    assert r.eligibility == "conditional"
    mn = pc[pc.quantity == "min_speed_kmh"].iloc[0]
    assert mn.comparison == "within_resolution" and mn.eligibility == "prohibited"
    pd.testing.assert_frame_equal(phases(a, target=tli()).records, pa.records)


# ------------------------------------------------------------------ downstream
def test_downstream_stations_follow_reference_geometry():
    long_z = ZONE
    st = dict(stations_for([long_z]))[long_z]
    straight = long_z.end_m - long_z.exit_ref_m
    assert [d for d, _ in st] == [d for d in (0, 50, 100, 200, 400, 800)
                                  if d <= straight - 50]
    short = CornerZone(2, 0.0, 400.0, 100.0, 100.0, 300.0, 300.0, 200.0, 50.0, 60.0,
                       name="Z2")                   # straight 340 m: up to +200 m
    assert [d for d, _ in dict(stations_for([short]))[short]] == [0.0, 50.0, 100.0, 200.0]
    shorter = CornerZone(3, 0.0, 300.0, 100.0, 100.0, 300.0, 300.0, 200.0, 50.0, 60.0)
    assert stations_for([shorter]) == []            # straight 240 m < 300 m


def test_downstream_known_speeds_gaps_and_cohort():
    tel, s = make_lap()
    sp = lap_speeds(tel, stations(tel), [ZONE])
    d0 = sp[(sp.method == "D") & (sp.d_m == 0.0)].iloc[0]
    assert d0.speed_kmh == pytest.approx(160.0) and d0.support == "ok"
    recs, _ = qualify_lap_speeds(sp, ("AAA", 1), SESSION, ref_check=REF)
    assert (recs.eligibility == "supported").all()
    # removed samples across the +50 m station: read refused, qualification explicit
    t = tel.car_t
    x50 = ZONE.exit_ref_m + 50.0
    t50 = float(np.interp(x50, stations(tel)["D"], t))
    cut = drop_samples(tel, (t > t50 - 0.3) & (t < t50 + 0.3))
    sp2 = lap_speeds(cut, stations(cut), [ZONE])
    r = sp2[(sp2.method == "D") & (sp2.d_m == 50.0)].iloc[0]
    assert not np.isfinite(r.speed_kmh) and r.support == "bridged"
    recs2, _ = qualify_lap_speeds(sp2, ("AAA", 1), SESSION, ref_check=REF)
    assert recs2.set_index("d_m").loc[50.0, "eligibility"] == "prohibited"
    long = long_table({("AAA", 1): sp2}, pd.DataFrame(dict(driver=["AAA"], lap_number=[1],
                                                           segment=["Q1"])))
    masked, ex = mask_unfit_speeds(long, recs2)
    assert len(ex) == 0                     # the +50 m reads are already missing: nothing to blank
    assert masked[masked.d_m == 50.0].speed_kmh.isna().all()
    # an unfit measurement over finite reads is blanked under every method and reported
    intact = long_table({("AAA", 1): sp}, pd.DataFrame(dict(driver=["AAA"], lap_number=[1],
                                                            segment=["Q1"])))
    unfit = recs.copy()
    unfit.loc[unfit.d_m == 100.0, "measurement_status"] = "disqualified"
    masked, ex = mask_unfit_speeds(intact, unfit)
    assert ex.d_m.tolist() == [100.0]
    assert masked[masked.d_m == 100.0].speed_kmh.isna().all()
    assert masked[masked.d_m != 100.0].speed_kmh.equals(intact[intact.d_m != 100.0].speed_kmh)


def test_downstream_cohort_contrast_known_answer():
    rows = []
    zones = [ZONE]
    for drv, base in (("AAA", 200.0), ("BBB", 190.0)):
        for lap in range(1, 5):
            for m in METHODS:
                for d in (0.0, 50.0, 100.0):
                    rows.append(dict(driver=drv, lap_number=lap, segment="Q1", method=m,
                                     zone_id=1, zone="Z1", d_m=d,
                                     speed_kmh=base + lap * 0.5 + (d / 50.0 if drv == "AAA"
                                                                   else 0.0)))
    ct, ver, prof = cohort_profiles(pd.DataFrame(rows), ("AAA", "BBB"), zones)
    assert (ver.verdict == "exceeds").all() and (ver.direction == 1).all()
    assert prof.iloc[0].classification == "persists"
