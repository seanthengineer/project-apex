"""Tolerant inventory of drivers and laps (R5-R7) and the lap model (kind, validity, notes)."""
# ruff: noqa: E402
import pandas as pd
import pytest

pytest.importorskip("fastapi")

from conftest import ORIGIN, build_session, td

from apex.qualifying import fastf1_adapter as qualifying
from apex.trackside import inventory

SID = "2025_Synthetic_Grand_Prix"
WORDS = {"Deleted lap", "Lap validity unverified", "Out lap", "In lap", "No recorded lap time",
         "Qualifying segment not recorded", "Unresolved deletion may refer to this lap",
         "Duplicate provider record", "No lap time or car samples recorded"}


def lap(inv, car, number):
    (row,) = [r for r in inv.laps.itertuples()
              if r.driver_number == str(car) and r.lap_number == number]
    return row


def messages(row):
    return [n.message for n in inventory.notes_for(row)]


def test_a_clean_session_inventories_every_driver_and_lap():
    session = build_session()
    inv = inventory.build(session, SID)
    assert [d.car_number for d in inv.drivers] == [str(n) for n in range(1, 21)]
    assert inv.segments_from == "clock" and inv.audited and inv.notes == []
    assert len(inv.laps) == len(session.laps)
    flying = lap(inv, 1, 2)
    assert (flying.kind, flying.validity, flying.segment) == ("timed", "valid", "Q1")
    assert flying.selectable and messages(flying) == [] and flying.research_ok
    assert {lap(inv, 16, n).segment for n in (1, 2, 3)} == {"Q1"}
    assert lap(inv, 1, 8).segment == "Q3"


def test_drivers_are_the_union_of_results_laps_and_car_data():
    session = build_session()
    session.results = session.results[session.results.DriverNumber != "20"]
    session.car_data = {"99": pd.DataFrame({"SessionTime": [td(1)], "Speed": [100.0]})}
    inv = inventory.build(session, SID)
    by_car = {d.car_number: d for d in inv.drivers}
    assert set(by_car) == {str(n) for n in range(1, 21)} | {"99"}
    assert by_car["20"].code == "DDE" and by_car["20"].team == "Team 10"   # from the lap table
    assert by_car["99"].code == "99" and by_car["99"].name is None         # car data only
    assert by_car["1"].name == "Driver DAA"
    assert [d.car_number for d in inv.drivers][-1] == "99"                 # results first
    assert all(d.driver_id == f"{SID}:{d.car_number}" for d in inv.drivers)


def test_a_failing_driver_source_degrades_only_its_own_drivers(monkeypatch):
    session = build_session()
    monkeypatch.setattr(inventory, "_from_laps", lambda s: (_ for _ in ()).throw(KeyError("x")))
    inv = inventory.build(session, SID)
    assert len(inv.drivers) == 20 and len(inv.laps) == len(session.laps)
    assert [n.code for n in inv.notes] == ["drivers_incomplete"]


def test_lap_kinds_and_selection_without_car_samples():
    inv = inventory.build(build_session(), SID)
    out, fly, back = lap(inv, 1, 1), lap(inv, 1, 2), lap(inv, 1, 3)
    assert (out.kind, back.kind) == ("out_lap", "in_lap")
    assert messages(out) == ["Out lap", "No lap time or car samples recorded"]
    assert messages(back) == ["In lap", "No lap time or car samples recorded"]
    assert not out.selectable and not back.selectable and fly.selectable
    assert fly.telemetry == "unavailable"


def test_laps_with_car_samples_are_selectable_without_a_lap_time():
    inv = inventory.build(build_session(car_samples=True), SID)
    out = lap(inv, 1, 1)
    assert out.kind == "out_lap" and out.selectable and out.telemetry == "available"
    assert messages(out) == ["Out lap"]
    assert out.coverage_ms is not None and out.coverage_ms > 80_000


def test_a_lap_with_neither_time_nor_samples_is_not_selectable_but_listed():
    session = build_session()
    session.laps.loc[(session.laps.DriverNumber == "3") & (session.laps.LapNumber == 2),
                     ["LapTime", "Sector1Time", "Sector2Time", "Sector3Time"]] = pd.NaT
    row = lap(inventory.build(session, SID), 3, 2)
    assert row.kind == "no_time" and not row.selectable
    assert messages(row) == ["No recorded lap time", "No lap time or car samples recorded"]
    sampled = build_session(car_samples=True)
    sampled.laps.loc[(sampled.laps.DriverNumber == "3") & (sampled.laps.LapNumber == 2),
                     "LapTime"] = pd.NaT
    row = lap(inventory.build(sampled, SID), 3, 2)
    assert row.kind == "no_time" and row.selectable
    assert messages(row) == ["No recorded lap time"]


def test_a_deleted_lap_is_deleted_never_valid():
    session = build_session()
    session.laps.loc[(session.laps.DriverNumber == "2") & (session.laps.LapNumber == 2),
                     ["Deleted", "DeletedReason"]] = [True, "TRACK LIMITS"]
    row = lap(inventory.build(session, SID), 2, 2)
    assert row.validity == "deleted" and row.kind == "timed" and row.selectable
    assert messages(row) == ["Deleted lap"] and not row.research_ok


def test_a_race_control_deletion_is_matched_to_its_lap():
    session = build_session()
    rows = pd.DataFrame([(ORIGIN + td(1000), "Other", "",
                          "CAR 1 (DAA) TIME 1:30.000 DELETED - TRACK LIMITS AT TURN 3")],
                        columns=session.race_control_messages.columns)
    session.race_control_messages = pd.concat([session.race_control_messages, rows],
                                              ignore_index=True)
    inv = inventory.build(session, SID)
    assert lap(inv, 1, 2).validity == "deleted"
    assert lap(inv, 1, 2).rc_deleted
    assert lap(inv, 2, 2).validity == "valid"


def test_an_unresolved_deletion_is_unverified_not_invalid():
    session = build_session()
    rows = pd.DataFrame([(ORIGIN + td(1000), "Other", "",
                          "CAR 1 (DAA) TIME 1:29.999 DELETED - TRACK LIMITS AT TURN 3 LAP 2")],
                        columns=session.race_control_messages.columns)
    session.race_control_messages = pd.concat([session.race_control_messages, rows],
                                              ignore_index=True)
    row = lap(inventory.build(session, SID), 1, 2)
    assert row.validity == "unverified" and row.kind == "timed" and row.selectable
    assert messages(row) == ["Unresolved deletion may refer to this lap"]
    assert not row.research_ok


def test_a_failed_validity_audit_falls_back_to_the_provider_deleted_flag(monkeypatch):
    session = build_session()
    session.laps.loc[(session.laps.DriverNumber == "2") & (session.laps.LapNumber == 2),
                     "Deleted"] = True
    qualifying.session_clock(session)                 # prime the cached clock first
    monkeypatch.setattr(qualifying, "race_control_frame",
                        lambda s: (_ for _ in ()).throw(RuntimeError("no messages")))
    inv = inventory.build(session, SID)
    assert not inv.audited and inv.deletions is None
    assert [n.code for n in inv.notes] == ["validity_unchecked"]
    assert lap(inv, 2, 2).validity == "deleted"
    unchecked = lap(inv, 1, 2)
    assert unchecked.validity == "unverified" and unchecked.selectable
    assert messages(unchecked) == ["Lap validity unverified"]
    assert unchecked.segment == "Q1"                  # segments are independent of validity


def test_a_failed_lap_table_is_rebuilt_from_session_laps(monkeypatch):
    session = build_session()
    monkeypatch.setattr(qualifying, "laps_from_session",
                        lambda s: (_ for _ in ()).throw(ValueError("clock")))
    inv = inventory.build(session, SID)
    assert len(inv.laps) == len(session.laps) and len(inv.drivers) == 20
    assert inv.laps.start_utc.isna().all() and inv.laps.end_utc.isna().all()
    assert inv.segments_from == "none"
    codes = [n.code for n in inv.notes]
    assert codes[:2] == ["lap_table_direct", "segments_unavailable"]
    row = lap(inv, 4, 2)
    assert row.lap_time_ms == 90_300 and row.selectable and row.kind == "timed"
    assert messages(row) == ["Qualifying segment not recorded"]
    assert (row.sector1_ms, row.sector3_ms) == (27_090, 36_120)


def test_laps_read_without_the_clock_are_still_audited_against_race_control(monkeypatch):
    """2026 Austria and Sao Paulo: the direct lap table's UTC bounds were tz-naive, so matching
    a deletion raised TypeError and every lap fell back to "unverified". Without the clock a
    deletion can be matched only by its stated time; laps with no deletion are valid, and
    none is research-eligible (no UTC bounds)."""
    session = build_session()
    rows = pd.DataFrame([(ORIGIN + td(1000), "Other", "",
                          "CAR 1 (DAA) TIME 1:30.000 DELETED - TRACK LIMITS AT TURN 3 LAP 2")],
                        columns=session.race_control_messages.columns)
    session.race_control_messages = pd.concat([session.race_control_messages, rows],
                                              ignore_index=True)
    monkeypatch.setattr(qualifying, "laps_from_session",
                        lambda s: (_ for _ in ()).throw(ValueError("clock")))
    inv = inventory.build(session, SID)
    assert str(inv.laps.start_utc.dtype) == "datetime64[ns, UTC]"
    assert inv.audited and "validity_unchecked" not in [n.code for n in inv.notes]
    (pin,) = inv.deletions.itertuples()
    assert (pin.match_method, pin.lap_number) == ("stated_time", 2)
    assert lap(inv, 1, 2).validity == "deleted"
    clean = lap(inv, 3, 2)
    assert clean.validity == "valid" and not clean.research_ok


def test_the_provider_segment_is_used_when_the_clock_windows_fail(monkeypatch):
    session = build_session()
    original = qualifying.laps_from_session

    def with_provider_split(s):
        table = original(s)
        table["provider_segment"] = ["Q1" if n <= 3 else "Q2" if n <= 6 else "Q3"
                                     for n in table.lap_number]
        return table

    monkeypatch.setattr(qualifying, "laps_from_session", with_provider_split)
    monkeypatch.setattr(qualifying, "segment_windows_utc",
                        lambda *a, **k: (_ for _ in ()).throw(ValueError("status feed")))
    inv = inventory.build(session, SID)
    assert inv.segments_from == "provider" and inv.windows == {}
    assert lap(inv, 1, 8).segment == "Q3" and lap(inv, 11, 5).segment == "Q2"
    assert [n.code for n in inv.notes] == ["segments_provider"]


def test_a_repeated_driver_lap_keeps_the_first_record_with_a_note():
    session = build_session()
    again = session.laps[(session.laps.DriverNumber == "5")
                         & (session.laps.LapNumber == 2)].copy()
    again["LapTime"] = pd.Timedelta(80_000, unit="ms")
    session.laps = pd.concat([session.laps, again], ignore_index=True)
    inv = inventory.build(session, SID)
    assert len(inv.laps) == len(build_session().laps)
    row = lap(inv, 5, 2)
    assert row.lap_time_ms == 90_400 and row.duplicate
    assert messages(row) == ["Duplicate provider record"]
    assert not any(r.duplicate for r in inv.laps.itertuples() if (r.driver_number, r.lap_number)
                   != ("5", 2))


def test_every_note_is_short_and_free_of_research_wording():
    session = build_session(car_samples=True)
    session.laps.loc[session.laps.DriverNumber == "7", "Deleted"] = True
    inv = inventory.build(session, SID)
    seen = {text for row in inv.laps.itertuples() for text in messages(row)}
    assert seen and seen <= WORDS
    for text in WORDS:
        assert "invalid" not in text.casefold() and "eligib" not in text.casefold()


def test_lap_models_follow_the_contract():
    session = build_session(car_samples=True)
    session.laps.loc[(session.laps.DriverNumber == "2") & (session.laps.LapNumber == 2),
                     "Deleted"] = True
    inv = inventory.build(session, SID)
    models = {lap_model.lap_id: lap_model for lap_model, _ in inventory.lap_models(
        inv, sid=SID, source_ref="ref", research_available=True)}
    assert len(models) == len(session.laps)
    good = models[f"{SID}:1:2"]
    assert (good.kind, good.validity, good.selectable, good.telemetry) == (
        "timed", "valid", True, "available")
    assert good.analysis_eligibility == "candidate" and good.reasons == []
    assert good.timing.lap.value_ms == 90_000 and good.timing.lap.source == "provider_reported"
    deleted = models[f"{SID}:2:2"]
    assert deleted.validity == "deleted" and deleted.analysis_eligibility == "restricted"
    assert [r.message for r in deleted.reasons] == ["Deleted lap"]
    assert models[f"{SID}:1:1"].kind == "out_lap" and models[f"{SID}:1:1"].selectable
    assert models[f"{SID}:1:1"].timing.lap.value_ms is None
    offline = inventory.lap_models(inv, sid=SID, source_ref="ref", research_available=False)
    assert {lap_model.analysis_eligibility for lap_model, _ in offline} == {"restricted"}


def test_an_unreadable_lap_is_skipped_without_removing_the_others(monkeypatch):
    inv = inventory.build(build_session(), SID)
    original = inventory.notes_for

    def broken(row):
        if (row.driver_number, row.lap_number) == ("3", 2):
            raise ValueError("synthetic failure")
        return original(row)

    monkeypatch.setattr(inventory, "notes_for", broken)
    notes = []
    models = inventory.lap_models(inv, sid=SID, source_ref="ref", research_available=True,
                                  notes=notes)
    assert len(models) == len(inv.laps) - 1
    assert f"{SID}:3:2" not in {lap.lap_id for lap, _ in models}
    assert [n.code for n in notes] == ["laps_skipped"]


def test_a_failing_sample_count_leaves_only_that_lap_unknown(monkeypatch):
    from apex.trackside import series

    session = build_session(car_samples=True)
    original = series.LapClock.count

    def count(self, car, window):
        if car == "4" and window is not None and window.start == td(740):
            raise RuntimeError("synthetic failure")
        return original(self, car, window)

    monkeypatch.setattr(series.LapClock, "count", count)
    inv = inventory.build(session, SID)
    assert lap(inv, 4, 2).telemetry == "unknown" and lap(inv, 4, 2).selectable   # timed
    assert lap(inv, 5, 2).telemetry == "available"
