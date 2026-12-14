"""Session details and comparisons without research gates (R5-R9, R16 non-spatial)."""
# ruff: noqa: E402
from types import SimpleNamespace

import pandas as pd
import pytest

pytest.importorskip("fastapi")

from conftest import build_session

from apex.trackside import inventory, models as m
from apex.trackside.config import Config
from apex.trackside.jobs import ServiceError
from apex.trackside.provider import Loaded
from apex.trackside.science import Prepared
from apex.trackside.storage import Store

SID = "2025_Synthetic_Grand_Prix"


def prepare(session, tmp_path):
    config = Config(tmp_path / "store", tmp_path / "inputs", tmp_path / "writes",
                    tmp_path / "fia", last_year=2026)
    summary = m.SessionSummary(session_id=SID, season=2025, event="Synthetic Grand Prix",
                               round=3, circuit_label="Syntheticville", availability="ready",
                               modes=[])
    loaded = Loaded(session, summary, "rev-1", {}, None)
    return Prepared(loaded, config, lambda *a, **k: None, Store(config.storage))


def free(a, b):
    return m.Selection(mode="free", lap_a=f"{SID}:{a}", lap_b=f"{SID}:{b}")


def lap(prepared, lap_id):
    return next(item for item in prepared.details.laps if item.lap_id == f"{SID}:{lap_id}")


def test_a_clean_session_is_ready_with_all_battles(tmp_path):
    prepared = prepare(build_session(), tmp_path)
    details = prepared.details
    assert details.session.availability == "ready" and details.session.reasons == []
    assert details.session.modes == ["official", "free"]
    assert [b.code for b in details.battles] == ["A", "B", "C"]
    assert len(details.drivers) == 20 and len(details.laps) == 20 * 3 + 15 * 3 + 10 * 3


def test_free_comparison_needs_only_two_selectable_laps_of_distinct_drivers(tmp_path):
    prepared = prepare(build_session(), tmp_path)
    comp = prepared.comparison(free("1:2", "2:2"))
    assert comp.status == "limited" and comp.reasons == []
    assert {k: v.value_ms for k, v in comp.durations.items()} == {"A": 90_000, "B": 90_100}
    assert {v.basis for v in comp.durations.values()} == {"lap_time"}
    assert comp.elapsed_end_ms == 90_100
    assert comp.availability["timing"] == "ready" and comp.availability["elapsed"] == "pending"
    assert comp.alignment == {"A": "unavailable", "B": "unavailable"}
    assert comp.timing_delta.lap_ms == -100
    with pytest.raises(ServiceError) as error:
        prepared.comparison(free("1:2", "1:5"))
    assert error.value.detail.code == "drivers_not_distinct"
    with pytest.raises(ServiceError) as error:
        prepared.comparison(free("1:2", "9:99"))
    assert error.value.detail.code == "lap_ineligible"
    with pytest.raises(ServiceError) as error:                  # an out lap with no data
        prepared.comparison(free("1:2", "2:1"))
    assert error.value.detail.code == "lap_ineligible"


def test_deleted_and_unverified_laps_can_be_compared_with_notes(tmp_path):
    session = build_session()
    session.laps.loc[(session.laps.DriverNumber == "2") & (session.laps.LapNumber == 2),
                     "Deleted"] = True
    prepared = prepare(session, tmp_path)
    assert lap(prepared, "2:2").selectable and lap(prepared, "2:2").validity == "deleted"
    comp = prepared.comparison(free("1:2", "2:2"))
    assert comp.status == "limited"
    assert [r.message for r in comp.reasons] == ["Role B: Deleted lap"]
    assert comp.roles["B"].validity == "deleted"


def test_a_lap_without_a_time_replays_for_its_telemetry_coverage(tmp_path):
    prepared = prepare(build_session(car_samples=True), tmp_path)
    comp = prepared.comparison(free("1:1", "2:1"))                  # two out laps
    assert comp.availability["timing"] == "unavailable" and comp.timing_delta.lap_ms is None
    assert comp.availability["elapsed"] == "pending"
    assert {v.basis for v in comp.durations.values()} == {"telemetry_coverage"}
    assert comp.elapsed_end_ms == max(v.value_ms for v in comp.durations.values())
    assert 85_000 < comp.elapsed_end_ms < 95_000
    assert {r.message for r in comp.reasons} == {"Role A: Out lap", "Role B: Out lap"}
    mixed = prepared.comparison(free("1:1", "2:2"))
    assert mixed.durations["A"].basis == "telemetry_coverage"
    assert mixed.durations["B"].basis == "lap_time"
    assert mixed.availability["timing"] == "ready"


def test_the_elapsed_series_of_a_lap_without_an_end_comes_from_the_session_clock(tmp_path):
    session = build_session(car_samples=True)
    session.laps.loc[(session.laps.DriverNumber == "1") & (session.laps.LapNumber == 2),
                     ["Time", "LapTime"]] = pd.NaT
    prepared = prepare(session, tmp_path)
    comp = prepared.comparison(free("1:2", "2:2"))
    assert comp.durations["A"].basis == "telemetry_coverage"
    frames, reasons = prepared.basic(comp, lambda *a, **k: None)
    assert reasons == [] and set(frames) == {"A", "B"}
    assert frames["A"].elapsed_ms.max() == pytest.approx(
        comp.durations["A"].value_ms, abs=300)               # to the next lap's start


def test_an_official_comparison_uses_the_battle_laps(tmp_path):
    prepared = prepare(build_session(), tmp_path)
    comp = prepared.comparison(m.Selection(mode="official", battle="A"))
    assert comp.status == "limited" and comp.battle_id == f"{SID}:A"
    assert [comp.roles[r].lap_id for r in "AB"] == [f"{SID}:1:8", f"{SID}:2:8"]
    assert comp.classification.verification == "provider_reported"
    assert comp.elapsed_end_ms == 86_100


def test_a_rejected_battle_publishes_a_rejected_comparison_with_its_reason(tmp_path):
    session = build_session()
    session.laps = session.laps[~((session.laps.DriverNumber == "2")
                                  & (session.laps.LapNumber == 8))]
    prepared = prepare(session, tmp_path)
    comp = prepared.comparison(m.Selection(mode="official", battle="A"))
    assert comp.status == "rejected" and comp.roles == {"A": None, "B": None}
    assert [r.message for r in comp.reasons] == ["No provider lap carries DAB's official Q3 time."]
    assert set(comp.availability.values()) == {"unavailable"}
    assert comp.durations == {"A": None, "B": None} and comp.elapsed_end_ms is None
    with pytest.raises(ServiceError) as error:
        prepared.comparison(m.Selection(mode="free", lap_a="x", lap_b="y"))
    assert error.value.detail.code == "lap_ineligible"


def test_timing_is_ready_when_any_timing_value_exists(tmp_path):
    session = build_session(car_samples=True)
    both = (session.laps.DriverNumber.isin(["1", "2"])) & (session.laps.LapNumber == 2)
    session.laps.loc[both, ["LapTime"]] = pd.NaT                    # sectors remain
    prepared = prepare(session, tmp_path)
    comp = prepared.comparison(free("1:2", "2:2"))
    assert comp.availability["timing"] == "ready"
    assert comp.timing_delta.lap_ms is None and comp.timing_delta.sector_ms[0] == -30
    session = build_session(car_samples=True)
    session.laps.loc[both, ["LapTime", "Sector1Time", "Sector2Time", "Sector3Time"]] = pd.NaT
    comp = prepare(session, tmp_path).comparison(free("1:2", "2:2"))
    assert comp.availability["timing"] == "unavailable"
    assert comp.availability["elapsed"] == "pending"                # other parts never wait on it


def test_the_session_is_unavailable_only_when_nothing_can_be_selected(tmp_path):
    session = build_session()
    session.laps["LapTime"] = pd.NaT
    prepared = prepare(session, tmp_path)
    assert prepared.details.session.availability == "unavailable"
    assert prepared.details.session.modes == []
    assert all(not item.selectable for item in prepared.details.laps)
    assert len(prepared.details.drivers) == 20


def test_historical_inventory_marks_unresolved_validity_as_unverified():
    audit = pd.DataFrame({
        "driver": ["AAA", "AAA", "BBB"], "driver_number": ["1", "1", "2"],
        "lap_number": [1, 2, 1], "lap_time_ms": [90_000, 91_000, 92_000],
        "sector1_ms": [1, 2, 3], "sector2_ms": [1, 2, 3], "sector3_ms": [1, 2, 3],
        "start_utc": pd.to_datetime(["2025-01-01T10:00:00Z"] * 3),
        "end_utc": pd.to_datetime(["2025-01-01T10:01:30Z"] * 3),
        "provider_deleted": [False] * 3, "rc_deleted": [False, True, False],
        "valid": [True, False, False], "pit_in": [False] * 3, "pit_out": [False] * 3,
        "is_accurate": [False] * 3, "segment": ["Q1", "Q1", None], "track_status": [""] * 3,
        "compound": [None] * 3, "tyre_life": [None] * 3, "fresh_tyre": [None] * 3})
    stub = SimpleNamespace(audit=audit, drivers=[{"driver_number": 1, "name_acronym": "AAA",
                                                  "full_name": "A A", "team_name": "T"}])
    inv = inventory.historical(stub, SID)
    assert [d.car_number for d in inv.drivers] == ["1", "2"]            # laps keep BBB
    states = {(r.driver_number, r.lap_number): (r.validity, r.telemetry)
              for r in inv.laps.itertuples()}
    assert states == {("1", 1): ("valid", "unknown"), ("1", 2): ("deleted", "unknown"),
                      ("2", 1): ("unverified", "unknown")}
    models = [lap for lap, _ in inventory.lap_models(
        inv, sid=SID, source_ref="x", research_available=False)]
    assert all(lap.selectable for lap in models)
    assert [r.message for r in models[2].reasons] == [
        "Lap validity unverified", "Qualifying segment not recorded"]


def test_historical_session_notes_reach_the_summary(tmp_path):
    from apex.trackside.openf1 import Historical

    audit = pd.DataFrame({
        "driver": ["AAA", "BBB"], "driver_number": ["1", "2"], "lap_number": [1, 1],
        "lap_time_ms": [90_000, 91_000], "sector1_ms": [1, 1], "sector2_ms": [1, 1],
        "sector3_ms": [1, 1], "start_utc": pd.to_datetime(["2025-01-01T10:00:00Z"] * 2),
        "end_utc": pd.to_datetime(["2025-01-01T10:01:30Z"] * 2),
        "provider_deleted": [False] * 2, "rc_deleted": [False] * 2, "valid": [True] * 2,
        "pit_in": [False] * 2, "pit_out": [False] * 2, "is_accurate": [False] * 2,
        "segment": ["Q1", "Q1"], "track_status": [""] * 2, "compound": [None] * 2,
        "tyre_life": [None] * 2, "fresh_tyre": [None] * 2})
    reason = m.Reason(code="historical_registration_unverified", message="Not verified.")
    session = Historical(reader=None, source={"session_key": 1}, drivers=[
        {"driver_number": 1, "name_acronym": "AAA", "full_name": "A", "team_name": "T"},
        {"driver_number": 2, "name_acronym": "BBB", "full_name": "B", "team_name": "U"}],
        audit=audit, analysis=None, reasons=[reason])
    config = Config(tmp_path / "store", tmp_path / "inputs", tmp_path / "writes",
                    tmp_path / "fia", last_year=2026)
    summary = m.SessionSummary(session_id=SID, season=2025, event="Synthetic Grand Prix",
                               round=3, circuit_label="Syntheticville", availability="ready",
                               modes=[])
    prepared = Prepared(Loaded(session, summary, "rev-1", {}, None), config,
                        lambda *a, **k: None, Store(config.storage))
    details = prepared.details
    assert details.session.availability == "limited"
    assert [r.code for r in details.session.reasons] == ["historical_registration_unverified"]
    assert details.session.modes == ["free"] and details.battles == []
    assert all(lap.telemetry == "unknown" and lap.selectable for lap in details.laps)
    comp = prepared.comparison(free("1:1", "2:1"))
    assert comp.status == "limited" and comp.durations["A"].value_ms == 90_000
