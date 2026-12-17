"""OpenF1 historical fallback: race-control timestamps arrive in mixed ISO 8601 precision."""
# ruff: noqa: E402
import pytest

pytest.importorskip("fastapi")

import pandas as pd

from apex.trackside import openf1
from apex.trackside.provider import Provider

START = "2024-06-08T20:00:00+00:00"


def message(date, text, phase, flag=None, scope=None):
    return {"date": date, "message": text, "qualifying_phase": phase, "flag": flag,
            "scope": scope, "category": "Flag" if flag else "Other", "driver_number": None,
            "lap_number": None, "sector": None}


def historical_data():
    drivers = [{"driver_number": 1, "name_acronym": "VER", "team_name": "Red Bull Racing"}]
    laps = [{"driver_number": 1, "lap_number": 2, "lap_duration": 72.0,
             "date_start": "2024-06-08T20:05:00.250000+00:00", "is_pit_out_lap": False,
             "duration_sector_1": 20.0, "duration_sector_2": 30.0, "duration_sector_3": 22.0}]
    # OpenF1 omits the fractional part when it is zero, so precision differs between rows.
    race_control = [
        message(START, "GREEN LIGHT - PIT EXIT OPEN", 1, "GREEN", "Track"),
        message("2024-06-08T20:25:03.120000+00:00", "GREEN LIGHT - PIT EXIT OPEN", 2,
                "GREEN", "Track"),
        message("2024-06-08T20:45:07+00:00", "GREEN LIGHT - PIT EXIT OPEN", 3, "GREEN", "Track"),
    ]
    return {"session": {"session_key": 9, "location": "Montreal", "circuit_key": 23},
            "drivers": drivers, "laps": laps, "race_control": race_control,
            "session_result": []}


def test_race_control_timestamps_of_mixed_precision_are_parsed():
    item = Provider.summary(2024, "Canadian Grand Prix", 9, "Montreal", START)
    reader = openf1.OpenF1(store=None, config=None, fingerprint=lambda _: None)
    historical = reader._normalize(historical_data(), item)
    audit = historical.audit
    assert list(audit["segment"]) == ["Q1"]
    assert audit["start_utc"].dt.tz is not None


def test_race_control_time_parser_keeps_sub_second_precision():
    frame = pd.DataFrame(historical_data()["race_control"]).rename(columns={"date": "time_utc"})
    parsed = openf1.race_control_times(frame["time_utc"])
    assert parsed.iloc[1] == pd.Timestamp("2024-06-08T20:25:03.120000", tz="UTC")
    assert parsed.iloc[2] == pd.Timestamp("2024-06-08T20:45:07", tz="UTC")
