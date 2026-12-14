"""Exploratory observations (R14) and the zone-time estimate (R15)."""
# ruff: noqa: E402
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("fastapi")

from apex.corners.telemetry import LapTelemetry
from apex.trackside import models as m, observations

FIXTURE = (Path(__file__).resolve().parents[2] /
           "contracts/trackside/v1/fixtures/workstation.json")
LIMIT = "Estimated from aligned positions at the zone boundaries; not an official timing split."


@pytest.fixture
def provenance():
    wire = json.loads(FIXTURE.read_text(encoding="utf8"))["responses"]
    return m.Provenance.model_validate(wire["/catalog"]["data"]["provenance"])


@pytest.fixture
def comparison():
    wire = json.loads(FIXTURE.read_text(encoding="utf8"))["responses"]
    return m.Envelope[m.Comparison].model_validate(
        wire["/sessions/2026_Synthetic_Grand_Prix/comparison?mode=official&battle=A"]).data


def serialize(provenance, row, scope="pair", **kw):
    return observations.serialize(row | {"quantity": "min_speed_kmh"}, scope, provenance, **kw)


# ---------------------------------------------------------------- pair mapping
@pytest.mark.parametrize("row,expected", [
    # robust and eligible: measured, value and per-method readings kept
    (dict(eligibility="conditional", comparison="robust", delta=8, delta_D=8,
          delta_low=6, delta_high=10), ("measured", 8, 8, 6, 10, [])),
    (dict(eligibility="supported", comparison="robust", delta=8, delta_D=8),
     ("measured", 8, 8, None, None, [])),
    # within resolution: no value; the range survives only when it contains zero
    (dict(eligibility="prohibited", comparison="within_resolution", delta=0.1, delta_D=0.1,
          delta_low=0.01, delta_high=0.2), ("measured", None, None, None, None,
                                            ["No resolved difference."])),
    (dict(eligibility="conditional", comparison="within_resolution", delta=0.1, delta_D=0.1,
          delta_low=-0.5, delta_high=1.5), ("measured", None, None, -2, 2,
                                            ["No resolved difference."])),
    # reversed: exploratory, no value, range kept
    (dict(eligibility="exploratory", comparison="reversed", delta=7, delta_D=7, delta_low=-3,
          delta_high=8), ("exploratory", None, None, -4, 8,
                          ["Direction differs between alignment methods."])),
    # alignment sensitive, unsupported or empty comparisons keep their value as exploratory
    (dict(eligibility="exploratory", comparison="alignment_sensitive", delta=6, delta_D=6,
          delta_low=2, delta_high=9), ("exploratory", 6, None, 2, 10, [])),
    (dict(eligibility="exploratory", comparison="unsupported", delta=6, delta_low=2,
          delta_high=9), ("exploratory", 6, None, 2, 10, [])),
    (dict(eligibility="", comparison="", delta=4, delta_low=2, delta_high=6),
     ("exploratory", 4, None, 2, 6, [])),
    (dict(eligibility="prohibited", comparison="robust", delta=4), ("exploratory", 4, None, None,
                                                                    None, [])),
    # no paired values, or a disqualified or inapplicable measurement
    (dict(eligibility="conditional", comparison="unsupported"),
     ("unavailable", None, None, None, None, [])),
    (dict(eligibility="conditional", measurement_status="disqualified", delta=7, delta_D=7),
     ("unavailable", None, None, None, None, [])),
    (dict(eligibility="exploratory", measurement_status="not_applicable", delta=7),
     ("unavailable", None, None, None, None, [])),
])
def test_pair_mapping(row, expected, provenance):
    record = serialize(provenance, row)
    level, value, method, low, high, notes = expected
    assert (record.evidence_level, record.value, record.per_method.get("D"), record.range_low,
            record.range_high) == (level, value, method, low, high)
    assert record.limitations == notes
    if level == "unavailable":
        assert record.missing and record.value is None and not record.per_method


def test_values_are_rounded_to_the_quantity_resolution_and_ranges_outward(provenance):
    row = dict(eligibility="conditional", comparison="robust", delta=7.4, delta_D=7.4,
               delta_low=5.1, delta_high=9.1)
    record = serialize(provenance, row)
    assert (record.resolution, record.value, record.per_method["D"]) == (2.0, 8, 8)
    assert (record.range_low, record.range_high) == (4, 10)        # never narrower than the data
    assert serialize(provenance, row | {"delta": 6.9}).value == 6


# ---------------------------------------------------------------- member mapping
@pytest.mark.parametrize("eligibility,level,notes", [
    ("supported", "measured", []), ("conditional", "measured", []),
    ("exploratory", "exploratory", ["Approximate."]),
    ("prohibited", "exploratory", ["Approximate."]), ("", "exploratory", ["Approximate."]),
])
def test_member_values_are_shown_with_their_level(eligibility, level, notes, provenance):
    row = dict(eligibility=eligibility, value=121.4, value_D=121.4, support_low=119.0,
               support_high=124.0, support_method="sampling", measurement_status="qualified")
    record = serialize(provenance, row, "A")
    assert (record.evidence_level, record.value, record.limitations) == (level, 122, notes)
    assert record.range_low == 118 and record.range_high == 124 and record.range_kind == "sampling"
    assert record.per_method["D"] == 122


@pytest.mark.parametrize("row", [
    dict(eligibility="conditional", measurement_status="disqualified", value=5),
    dict(eligibility="conditional", measurement_status="not_applicable", value=5),
    dict(eligibility="conditional", measurement_status="qualified"),
])
def test_members_without_a_usable_value_stay_unavailable(row, provenance):
    record = serialize(provenance, row, "B")
    assert record.evidence_level == "unavailable" and record.value is None and record.missing


def test_a_lap_that_is_not_on_the_research_path_is_never_called_measured(provenance):
    row = dict(eligibility="conditional", value=121.4, measurement_status="qualified",
               comparison="robust", delta=8, delta_D=8)
    member = serialize(provenance, row, "A", research=False)
    assert (member.evidence_level, member.limitations) == ("exploratory", ["Approximate."])
    pair = serialize(provenance, row, "pair", research=False)
    assert pair.evidence_level == "exploratory" and pair.value == 8 and pair.per_method == {}
    assert pair.limitations == ["Approximate."]
    within = serialize(provenance, dict(eligibility="conditional", comparison="within_resolution",
                                        delta=0.1), "pair", research=False)
    assert within.evidence_level == "exploratory" and within.value is None


def test_fallback_member_uses_its_published_registration(provenance):
    row = dict(eligibility="not_assessed", measurement_status="not_assessed",
               value=112, value_D=112, value_C=128, support_low=110, support_high=115)
    result = serialize(provenance, row, "A", research=False, method="C")
    assert (result.value, result.range_low, result.range_high) == (128, None, None)
    assert result.evidence_level == "exploratory"
    assert result.per_method == {"B": None, "C": 128, "D": 112, "E-path": None}
    assert serialize(provenance, row, "B", research=False, method="B").value is None


def test_supported_acceleration_is_exploratory_even_under_research_alignment(provenance):
    row = dict(quantity="exit_accel_ms2", observation="derived",
               measurement_status="not_applicable", value=2.73, value_D=2.73, value_C=2.43)
    actual = observations.serialize(row, "A", provenance, method="C", research=False)
    assert (actual.value, actual.unit, actual.evidence_level) == (pytest.approx(2.4), "m/s2",
                                                                 "exploratory")
    assert "Derived from speed samples." in actual.limitations
    research = observations.serialize(row, "A", provenance)
    assert (research.value, research.evidence_level) == (2.7, "exploratory")
    gap = observations.serialize(row | {"value_C": None}, "A", provenance, method="C", research=False)
    assert gap.value is None and gap.evidence_level == "unavailable"


def test_fallback_pair_does_not_expose_a_delta_on_different_operands(provenance):
    row = dict(eligibility="conditional", comparison="robust", delta=8, delta_D=8,
               delta_low=6, delta_high=10)
    actual = serialize(provenance, row, research=False, point_delta=False)
    assert (actual.value, actual.range_low, actual.range_high) == (None, 6, 10)
    assert actual.evidence_level == "exploratory"
    assert "Range compares matching alignment methods." in actual.limitations


# ---------------------------------------------------------------- zone time
def hand_lap(t, *, removed=()):
    t = np.asarray(t, dtype=float)
    meta = {"removed_car_t": list(removed)}
    raw = SimpleNamespace(car_t=t)
    return LapTelemetry(raw=raw, throttle_pct=np.zeros(len(t)), brake=np.zeros(len(t), bool),
                        gear=np.full(len(t), 4), rpm=np.full(len(t), 1e4),
                        meta=meta), t * 100.0                  # a constant 100 m/s


ZONES = [SimpleNamespace(zone_id=1, start_m=0.0, end_m=300.0),
         SimpleNamespace(zone_id=2, start_m=300.0, end_m=900.0)]


def test_zone_time_interpolates_between_adjacent_samples():
    tel, stations = hand_lap(np.arange(-0.5, 10.0, 0.25))
    times = observations.zone_times(tel, stations, ZONES)
    assert times == {1: pytest.approx(3000.0), 2: pytest.approx(6000.0)}


def test_a_boundary_between_two_samples_is_interpolated_linearly_in_station():
    tel, stations = hand_lap(np.arange(-0.5, 10.0, 0.5))
    stations = stations.copy()
    stations[8:] += 20.0                                      # a 20 m step from t = 3.5
    got = observations.zone_times(tel, stations, [SimpleNamespace(zone_id=1, start_m=0.0,
                                                                   end_m=380.0)])
    # 380 m lies between the samples at t = 3.5 (350 + 20 = 370 m) and t = 4.0 (420 m)
    assert got[1] == pytest.approx(1000 * (3.5 + 0.5 * (380 - 370) / (420 - 370)))


def test_an_exact_sample_station_needs_no_interpolation_even_beside_a_gap():
    t = np.array([0.0, 1.0, 3.0, 4.0, 5.0])                   # a 2 s gap after the sample at 1 s
    tel, stations = hand_lap(t)
    got = observations.zone_times(tel, stations, [SimpleNamespace(zone_id=1, start_m=100.0,
                                                                   end_m=400.0)])
    assert got[1] == pytest.approx(3000.0)


def test_a_boundary_inside_a_cadence_gap_is_unavailable():
    t = np.array([0.0, 0.25, 0.5, 1.5, 1.75, 2.0, 3.0, 4.0])  # 1.0 s between 0.5 and 1.5
    tel, stations = hand_lap(t)
    inside = SimpleNamespace(zone_id=1, start_m=0.0, end_m=100.0)       # ends at 1.0 s: in the gap
    clear = SimpleNamespace(zone_id=2, start_m=0.0, end_m=137.5)        # ends at 1.375 s: same gap
    far = SimpleNamespace(zone_id=3, start_m=0.0, end_m=300.0)          # exact sample at 3.0 s
    got = observations.zone_times(tel, stations, [inside, clear, far])
    assert got == {1: None, 2: None, 3: pytest.approx(3000.0)}


def test_a_gap_just_under_the_limit_is_still_interpolated():
    t = np.array([0.0, 0.5, 1.09, 1.6])                        # 0.59 s between 0.5 and 1.09
    tel, stations = hand_lap(t)
    got = observations.zone_times(tel, stations, [SimpleNamespace(zone_id=1, start_m=0.0,
                                                                   end_m=80.0)])
    assert got[1] == pytest.approx(800.0)
    over = observations.zone_times(*hand_lap(np.array([0.0, 0.5, 1.2, 1.6])), [
        SimpleNamespace(zone_id=1, start_m=0.0, end_m=80.0)])
    assert over[1] is None                                     # 0.7 s between the brackets


def test_a_nominal_600_ms_interval_is_within_the_cadence_limit():
    times = observations.zone_times(*hand_lap([0.0, 0.5, 1.1, 1.6]), [
        SimpleNamespace(zone_id=1, start_m=0.0, end_m=80.0)])
    assert times[1] == pytest.approx(800.0)


def test_a_removed_sample_between_the_brackets_blocks_the_boundary():
    t = np.arange(0.0, 6.0, 0.25)
    tel, stations = hand_lap(t, removed=[2.6])                 # removed between 2.5 and 2.75
    blocked = observations.zone_times(tel, stations, [SimpleNamespace(
        zone_id=1, start_m=0.0, end_m=265.0)])
    assert blocked[1] is None
    elsewhere = observations.zone_times(tel, stations, [SimpleNamespace(
        zone_id=1, start_m=0.0, end_m=405.0)])
    assert elsewhere[1] == pytest.approx(4050.0)               # removal elsewhere is irrelevant


def test_unregistered_or_ambiguous_stations_give_no_zone_time():
    t = np.arange(0.0, 6.0, 0.25)
    tel, stations = hand_lap(t)
    unknown = stations.copy()
    unknown[8:12] = np.nan                                     # 2.0 to 2.75 s unregistered
    got = observations.zone_times(tel, unknown, [SimpleNamespace(zone_id=1, start_m=0.0,
                                                                  end_m=230.0)])
    assert got[1] is None
    looping = stations.copy()
    looping[12:] -= 150.0                                      # the station history goes back
    again = observations.zone_times(tel, looping, [SimpleNamespace(zone_id=1, start_m=0.0,
                                                                    end_m=240.0)])
    assert again[1] is None
    assert observations.zone_times(tel, np.full(len(t), np.nan), ZONES) == {1: None, 2: None}


def test_an_exact_station_does_not_hide_a_second_crossing():
    tel, _ = hand_lap([0.0, 0.1, 0.2, 0.3, 0.4])
    stations = np.asarray([0.0, 5.0, 10.0, 4.0, 12.0])
    got = observations.zone_times(tel, stations, [
        SimpleNamespace(zone_id=1, start_m=5.0, end_m=12.0)])
    assert got[1] is None


def test_a_zone_outside_the_registered_span_is_unavailable():
    tel, stations = hand_lap(np.arange(0.0, 3.0, 0.25))
    assert observations.zone_times(tel, stations, [SimpleNamespace(
        zone_id=1, start_m=0.0, end_m=5000.0)]) == {1: None}


def test_zone_time_measurements_are_exploratory_and_rounded(comparison):
    items = observations.corner_time(comparison, {"A": 1234.0, "B": 1011.0})
    by_scope = {i.scope: i for i in items}
    assert set(by_scope) == {"A", "B", "pair"}
    assert (by_scope["A"].value, by_scope["B"].value, by_scope["pair"].value) == (1230, 1010, 220)
    for item in items:
        assert (item.quantity, item.label, item.unit, item.phase) == (
            "corner_time", "Zone time (approximate)", "ms", "corner")
        assert item.evidence_level == "exploratory" and item.resolution == 10
        assert item.limitations == [LIMIT] and item.missing == []
        assert item.range_low is None and item.range_high is None


def test_zone_time_is_the_difference_a_minus_b_and_needs_both_roles(comparison):
    only_a = {i.scope: i for i in observations.corner_time(comparison, {"A": 2000.0, "B": None})}
    assert only_a["A"].value == 2000 and only_a["A"].evidence_level == "exploratory"
    for scope in ("B", "pair"):
        assert only_a[scope].value is None and only_a[scope].evidence_level == "unavailable"
        assert only_a[scope].missing == ["corner_time_unavailable"]
    nothing = observations.corner_time(comparison, {})
    assert {i.evidence_level for i in nothing} == {"unavailable"}
    slower = {i.scope: i for i in observations.corner_time(comparison, {"A": 2500.0, "B": 2000.0})}
    assert slower["pair"].value == 500                           # positive: A is slower


def test_zone_time_keeps_its_role_values_with_mixed_alignment(comparison):
    comp = comparison.model_copy(update={
        "alignment": {"A": "research", "B": "speed_scaled"}})
    items = {i.scope: i for i in observations.corner_time(comp, {"A": 1050, "B": 1000})}
    assert (items["A"].value, items["B"].value) == (1050, 1000)
    assert items["pair"].value is None and items["pair"].evidence_level == "unavailable"
    assert items["pair"].missing == ["mixed_alignment"]


@pytest.mark.parametrize("difference", [-9, -4, 0, 4, 9])
def test_zone_time_near_zero_does_not_show_a_signed_point(comparison, difference):
    items = {i.scope: i for i in observations.corner_time(
        comparison, {"A": 1000 + difference, "B": 1000})}
    assert items["pair"].value is None
    assert "No resolved difference." in items["pair"].limitations


# ---------------------------------------------------------------- building a zone's record
ZONE_OBJECTS = [SimpleNamespace(zone_id=1, exit_ref_m=140.0, name="Z1"),
                SimpleNamespace(zone_id=2, exit_ref_m=380.0, name="Z2")]


def role_record(key):
    return (SimpleNamespace(records=pd.DataFrame(), key=key), pd.DataFrame(), {}, {})


def build(comparison, monkeypatch, *, zones=ZONE_OBJECTS, records=None, pair=None, downstream=None,
          **kw):
    monkeypatch.setattr(observations, "pair_comparisons",
                        pair or (lambda *a, **k: pd.DataFrame()))
    monkeypatch.setattr(observations, "pair_speeds", downstream or (lambda *a, **k: pd.DataFrame()))
    records = records or {"A": role_record(("TSA", 8)), "B": role_record(("TSB", 8))}
    return list(observations.build(comparison, SimpleNamespace(zones=zones), records,
                                   {"A": None, "B": None}, {}, **kw))


def test_the_zone_time_estimate_replaces_the_withheld_corner_time(comparison, monkeypatch):
    out = build(comparison, monkeypatch, zone_times={"A": {1: 1500.0, 2: None},
                                                     "B": {1: 1400.0, 2: 900.0}})
    first, second = out
    time = {i.scope: i for i in first.observations if i.quantity == "corner_time"}
    assert (time["A"].value, time["B"].value, time["pair"].value) == (1500, 1400, 100)
    assert all(i.evidence_level == "exploratory" for i in time.values())
    time2 = {i.scope: i for i in second.observations if i.quantity == "corner_time"}
    assert time2["A"].evidence_level == "unavailable" and time2["pair"].value is None
    assert time2["B"].value == 900


def test_without_an_estimate_corner_time_stays_withheld(comparison, monkeypatch):
    out = build(comparison, monkeypatch)
    time, = [i for i in out[0].observations if i.quantity == "corner_time"]
    assert time.scope == "pair" and time.evidence_level == "unavailable" and time.value is None


def test_a_failing_zone_never_removes_another_zone(comparison, monkeypatch):
    def pair(a, b, zones, **kwargs):
        if zones[0].zone_id == 2:
            raise RuntimeError("synthetic failure")
        return pd.DataFrame([{"zone_id": 1, "quantity": "min_speed_kmh", "comparison": "robust",
                              "eligibility": "conditional", "delta": 8.0, "delta_D": 8.0}])

    out = build(comparison, monkeypatch, pair=pair, zone_times={"A": {1: 1000.0, 2: 1000.0},
                                                                "B": {1: 900.0, 2: 900.0}})
    good, bad = out
    assert [i.value for i in good.observations if i.quantity == "min_speed_kmh"] == [8.0]
    assert good.reasons == []
    assert not [i for i in bad.observations if i.quantity != "corner_time"]
    assert [r.message for r in bad.reasons] == ["Corner comparison is unavailable here."]
    assert [r.code for r in bad.reasons] == ["corner_pair_unavailable"]
    # the zone time does not depend on the failing measurements
    assert [i.value for i in bad.observations if i.scope == "pair"] == [100]


def test_one_role_with_measurements_still_reports_its_own_values(comparison, monkeypatch):
    out = build(comparison, monkeypatch, records={"A": role_record(("TSA", 8))},
                zone_times={"A": {1: 1000.0, 2: 800.0}},
                role_reasons=[m.Reason(code="alignment_unavailable_B",
                                       message="Distance alignment is unavailable for role B.")])
    time = {i.scope: i for i in out[0].observations if i.quantity == "corner_time"}
    assert time["A"].value == 1000 and time["pair"].evidence_level == "unavailable"
    assert [r.code for r in out[0].reasons] == ["alignment_unavailable_B"]
    assert [r.code for r in out[1].reasons] == ["alignment_unavailable_B"]


def test_downstream_comparison_failure_preserves_individual_values(comparison, monkeypatch):
    def fail(*_args, **_kwargs):
        raise ValueError("downstream comparison failure")

    phases = pd.DataFrame([{"zone_id": 1, "quantity": "min_speed_kmh", "value": 118,
                            "measurement_status": "qualified", "eligibility": "conditional"}])
    speeds = pd.DataFrame([{"zone_id": 1, "d_m": 100.0, "value": 190,
                            "measurement_status": "qualified", "eligibility": "conditional"}])
    records = {role: (SimpleNamespace(records=phases, key=(role, 1)), speeds, {}, {})
               for role in ("A", "B")}
    zone, *_ = build(comparison, monkeypatch, records=records, downstream=fail)
    assert {i.scope: i.value for i in zone.observations if i.quantity == "min_speed_kmh"} == {
        "A": 118, "B": 118}
    assert {i.scope: i.value for i in zone.downstream} == {"A": 190, "B": 190}
    assert [r.code for r in zone.reasons] == ["downstream_pair_unavailable"]


def test_one_failed_phase_zone_preserves_other_zones_and_downstream(comparison, monkeypatch):
    rows = pd.DataFrame([{"zone_id": 1, "quantity": "min_speed_kmh", "value": 118,
                          "measurement_status": "qualified", "eligibility": "conditional"}])

    def lap_phase(_tel, _stations, zones):
        if any(z.zone_id == 2 for z in zones):
            raise ValueError("malformed corner at zone 2")
        return rows

    monkeypatch.setattr(observations, "lap_table", lap_phase)
    monkeypatch.setattr(observations, "qualify_lap",
                        lambda table, *_args, **_kw: SimpleNamespace(records=table, key=("A", 1)))
    monkeypatch.setattr(observations, "lap_speeds", lambda *_args: pd.DataFrame([{"zone_id": 2}]))
    monkeypatch.setattr(observations, "qualify_lap_speeds", lambda *_args, **_kw: (
        pd.DataFrame([{"zone_id": 2, "d_m": 100.0, "value": 190}]), {}))
    records = observations.measurements(SimpleNamespace(zones=ZONE_OBJECTS), ("A", 1),
                                        None, {}, None, "synthetic", research=False)
    first, second = build(comparison, monkeypatch, records={"A": records})
    assert records[3] == {2: {"corner"}}
    assert [i.value for i in first.observations if i.quantity == "min_speed_kmh"] == [118]
    assert [i.value for i in second.downstream] == [190]
    assert [r.code for r in second.reasons] == ["corner_unavailable_A"]


def test_research_flags_cap_each_scope(comparison, monkeypatch):
    rows = pd.DataFrame([{"zone_id": 1, "quantity": "min_speed_kmh", "value": 120.0,
                          "eligibility": "conditional", "measurement_status": "qualified"}])
    records = {"A": (SimpleNamespace(records=rows, key=("TSA", 8)), pd.DataFrame(), {}, {}),
               "B": (SimpleNamespace(records=rows, key=("TSB", 8)), pd.DataFrame(), {}, {})}
    out = build(comparison, monkeypatch, records=records, research={"A": True, "B": False})
    members = {i.scope: i for i in out[0].observations if i.quantity == "min_speed_kmh"}
    assert members["A"].evidence_level == "measured"
    assert members["B"].evidence_level == "exploratory" and members["B"].limitations == [
        "Approximate."]


def test_plain_notes_come_before_the_research_gates_own_wording(provenance):
    row = dict(eligibility="exploratory", value=121.4, measurement_status="qualified",
               material="R3 measurement: measurement not_assessed", checks="a=pass")
    record = serialize(provenance, row, "A")
    assert record.limitations == ["Approximate.", "R3 measurement: measurement not_assessed",
                                  "a=pass"]
