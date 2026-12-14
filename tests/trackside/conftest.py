"""Synthetic FastF1-like qualifying sessions. No provider data is read or written."""
import numpy as np
import pandas as pd
import pytest

ORIGIN = pd.Timestamp("2025-03-15 12:00:00")          # session clock origin (UTC)
STARTS = {"Q1": 600.0, "Q2": 2100.0, "Q3": 3300.0}   # session-time seconds
ENDS = {"Q1": 1500.0, "Q2": 2700.0, "Q3": 3900.0}
ADVANCE = {"Q1": 15, "Q2": 10, "Q3": 0}
SHIFT = {"Q1": 0.0, "Q2": 1500.0, "Q3": 2700.0}
SEGMENT_LAP_OFFSET = {"Q1": 0, "Q2": 3, "Q3": 6}


def td(seconds):
    return pd.Timedelta(float(seconds), unit="s")


def ms_td(value):
    return pd.NaT if value is None or pd.isna(value) else pd.Timedelta(int(round(value)), unit="ms")


class Event(dict):
    year = 2025


class FakeSession:
    """Hashable stand-in for a loaded fastf1 Session (it is an lru_cache key)."""
    name = "Qualifying"
    api_path = "/static/2025/2025-03-16_Synthetic_Grand_Prix/2025-03-15_Qualifying/"

    def __init__(self):
        self.event = Event({"EventName": "Synthetic Grand Prix", "RoundNumber": 3,
                      "Location": "Syntheticville", "Country": "Nowhere",
                      "EventFormat": "conventional", "EventDate": pd.Timestamp("2025-03-16"),
                      "year": 2025})
        self.session_info = {"GmtOffset": "01:00:00", "Meeting": {"Circuit": {"Key": 7}}}
        self.date = pd.Timestamp("2025-03-15")
        self.car_data = {}
        self.pos_data = {}
        self._apex_results_derived = False


def _flying_time(index, segment):
    base = {"Q1": 90_000, "Q2": 88_000, "Q3": 86_000}[segment]
    return base + 100 * index


def build_session(*, entrants=20, car_samples=False, duplicate_position=None):
    """A consistent 20-car knockout qualifying: driver i finishes P(i + 1)."""
    session = FakeSession()
    drivers = [dict(number=str(i + 1), code=f"D{chr(65 + i // 5)}{chr(65 + i % 5)}", team=f"Team {i // 2 + 1}")
               for i in range(entrants)]
    rows, results = [], []
    for i, d in enumerate(drivers):
        times = {}
        for seg in ("Q1", "Q2", "Q3"):
            if i < (20 if seg == "Q1" else 15 if seg == "Q2" else 10):
                times[seg] = _flying_time(i, seg)
        results.append({
            "DriverNumber": d["number"], "Abbreviation": d["code"],
            "FullName": f"Driver {d['code']}", "LastName": d["code"], "TeamName": d["team"],
            "TeamColor": "AAAAAA", "Position": float(i + 1), "Status": "",
            "Q1": ms_td(times.get("Q1")), "Q2": ms_td(times.get("Q2")),
            "Q3": ms_td(times.get("Q3"))})
        lap_number = 1
        for seg in ("Q1", "Q2", "Q3"):
            if seg not in times:
                continue
            shift = SHIFT[seg]
            out_start, out_end = 650 + shift, 740 + shift
            fly_end = out_end + times[seg] / 1000
            in_end = fly_end + 70
            for kind, start, end, lt in (("out", out_start, out_end, None),
                                         ("fly", out_end, fly_end, times[seg]),
                                         ("in", fly_end, in_end, None)):
                rows.append({
                    "Time": td(end), "Driver": d["code"], "DriverNumber": d["number"],
                    "LapTime": ms_td(lt), "LapNumber": float(lap_number), "Stint": 1.0,
                    "PitOutTime": td(start) if kind == "out" else pd.NaT,
                    "PitInTime": td(end) if kind == "in" else pd.NaT,
                    "Sector1Time": ms_td(lt * 0.3 if lt else None),
                    "Sector2Time": ms_td(lt * 0.3 if lt else None),
                    "Sector3Time": ms_td(lt * 0.4 if lt else None),
                    "LapStartTime": td(start), "TrackStatus": "1", "Deleted": False,
                    "DeletedReason": "", "IsAccurate": kind == "fly", "Compound": "SOFT",
                    "TyreLife": 2.0, "FreshTyre": True, "Team": d["team"]})
                lap_number += 1
    session.results = pd.DataFrame(results).set_index("DriverNumber", drop=False)
    if duplicate_position is not None:
        low, high = duplicate_position
        session.results.loc[session.results.Position == high, "Position"] = low
    session.laps = pd.DataFrame(rows)
    status = []
    for seg in ("Q1", "Q2", "Q3"):
        status += [(td(STARTS[seg]), "Started"), (td(ENDS[seg]), "Finished")]
    session.session_status = pd.DataFrame(status, columns=["Time", "Status"])
    messages = []
    for seg in ("Q1", "Q2", "Q3"):
        messages.append((ORIGIN + td(STARTS[seg]), "Other", "", "GREEN LIGHT - PIT EXIT OPEN"))
        messages.append((ORIGIN + td(ENDS[seg]), "Flag", "CHEQUERED", "CHEQUERED FLAG"))
    session.race_control_messages = pd.DataFrame(
        messages, columns=["Time", "Category", "Flag", "Message"])
    if car_samples:
        session.car_data = {d["number"]: _car_frame(session.laps, d["number"])
                            for d in drivers}
    return session


def _car_frame(laps, number):
    mine = laps[laps.DriverNumber == number]
    stamps = np.concatenate([np.arange(row.LapStartTime.total_seconds(),
                                       row.Time.total_seconds() + 1e-9, 0.25)
                             for row in mine.itertuples()])
    stamps = np.unique(np.round(stamps, 3))
    n = len(stamps)
    return pd.DataFrame({
        "SessionTime": pd.to_timedelta(stamps, unit="s"),
        "Speed": 200.0 + 40 * np.sin(np.arange(n) / 20), "Throttle": np.full(n, 80.0),
        "Brake": np.zeros(n, dtype=bool), "nGear": np.full(n, 6), "RPM": np.full(n, 11000.0),
        "DRS": np.zeros(n)})


@pytest.fixture
def make_session():
    return build_session
