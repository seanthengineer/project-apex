"""The only apex.corners module that knows FastF1 data structures.

Units and conversions (FastF1 3.9 documentation):
  SessionTime -> seconds on the session clock; Speed km/h (kept, plus m/s in RawLap);
  Throttle percent; Brake boolean; nGear integer; RPM 1/min; X/Y/Z 1/10 m -> m.
Car rows zero-filled by the API (Speed = RPM = 0) and position rows with X = Y = Z = 0 are
removed and counted by apex.alignment.fastf1_adapter.raw_lap_from_frames; the same car-row
mask is applied to every car channel here, so all channels stay on identical timestamps.

Circuit markers (corners, marshal sectors) come from FastF1's CircuitInfo, which FastF1
retrieves from the MultiViewer circuit API. Their X/Y use the position-data frame (1/10 m).
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from apex.alignment.fastf1_adapter import _td, lap_flags, raw_lap_from_frames
from apex.corners.telemetry import LapTelemetry
from apex.qualifying.numbers import car_number


def lap_telemetry_from_frames(car: pd.DataFrame, pos: pd.DataFrame, *, t_start: float,
                              t_s1: float, t_s2: float, t_end: float,
                              meta: dict | None = None,
                              allow_missing_position: bool = False) -> LapTelemetry:
    raw = raw_lap_from_frames(car, pos, t_start=t_start, t_s1=t_s1, t_s2=t_s2, t_end=t_end,
                              meta=meta, allow_missing_position=allow_missing_position)
    keep = ~((car["Speed"] == 0) & (car["RPM"] == 0)).to_numpy()
    brake = car["Brake"].to_numpy()
    if brake.dtype == object:
        brake = pd.Series(brake).astype(bool).to_numpy()
    return LapTelemetry(raw=raw, throttle_pct=car["Throttle"].to_numpy(float)[keep],
                        brake=brake[keep], gear=car["nGear"].to_numpy()[keep],
                        rpm=car["RPM"].to_numpy(float)[keep], meta=dict(raw.meta))


def lap_meta(lap) -> dict:
    import fastf1

    def ms(x):
        return int(round(_td(x) * 1000)) if pd.notna(x) else None

    return dict(driver=str(lap["Driver"]), driver_number=car_number(lap["DriverNumber"]),
                team=str(lap["Team"]), lap_number=int(lap["LapNumber"]),
                lap_time_ms=ms(lap["LapTime"]), sector1_ms=ms(lap["Sector1Time"]),
                sector2_ms=ms(lap["Sector2Time"]), sector3_ms=ms(lap["Sector3Time"]),
                compound=str(lap["Compound"]),
                tyre_life=float(lap["TyreLife"]) if pd.notna(lap["TyreLife"]) else None,
                speed_trap_kmh={k: (float(lap[k]) if pd.notna(lap[k]) else None)
                                for k in ("SpeedI1", "SpeedI2", "SpeedFL", "SpeedST")},
                fastf1_version=fastf1.__version__, **lap_flags(lap))


def lap_telemetry_from_fastf1(lap, pad: int = 4, *,
                             allow_missing_position: bool = False) -> LapTelemetry:
    """LapTelemetry from a FastF1 lap. Speed-only consumers may opt in to empty positions."""
    car = lap.get_car_data(pad=pad, pad_side="both")
    try:
        pos = lap.get_pos_data(pad=pad, pad_side="both")
    except KeyError as error:
        if not allow_missing_position or error.args != (lap["DriverNumber"],):
            raise
        pos = pd.DataFrame({"SessionTime": pd.Series(dtype="timedelta64[ns]"),
                            "X": [], "Y": [], "Z": []})
    return lap_telemetry_from_frames(car, pos, t_start=_td(lap["LapStartTime"]),
                                     t_s1=_td(lap["Sector1SessionTime"]),
                                     t_s2=_td(lap["Sector2SessionTime"]),
                                     t_end=_td(lap["Time"]), meta=lap_meta(lap),
                                     allow_missing_position=allow_missing_position)


def load_session(year: int, event: str | int, session: str = "Q", *,
                 cache_dir: str | Path | None = None, offline: bool = False):
    """Load laps, car and position telemetry and messages for ONE session."""
    import fastf1

    if cache_dir is not None:
        Path(cache_dir).mkdir(parents=True, exist_ok=True)
        fastf1.Cache.configure(cache_dir=str(cache_dir))
    if offline:
        fastf1.Cache.offline_mode(True)
    s = fastf1.get_session(year, event, session)
    s.load(laps=True, telemetry=True, weather=False, messages=True)
    return s


def find_lap(session, driver: str, lap_number: int, *, expected_lap_ms: int | None = None):
    """Return the unique lap; if expected_lap_ms is given, its LapTime must match exactly."""
    laps = session.laps
    sel = laps[(laps["Driver"] == driver) & (laps["LapNumber"] == lap_number)]
    if len(sel) != 1:
        raise LookupError(f"{driver} lap {lap_number}: found {len(sel)} rows")
    lap = sel.iloc[0]
    if expected_lap_ms is not None:
        got = int(round(_td(lap["LapTime"]) * 1000)) if pd.notna(lap["LapTime"]) else None
        if got != int(expected_lap_ms):
            raise ValueError(f"{driver} lap {lap_number}: LapTime {got} ms != expected "
                             f"{expected_lap_ms} ms (lap identity not confirmed)")
    return lap


def circuit_markers(session) -> dict:
    """Corner and marshal-sector markers in metres (position-data frame)."""
    ci = session.get_circuit_info()

    def frame(df, kind):
        letters = df["Letter"].fillna("").astype(str).str.strip()
        nums = df["Number"].astype(int)
        prefix = "T" if kind == "corner" else "MS"
        return pd.DataFrame({
            "label": [f"{prefix}{n}{L}" for n, L in zip(nums, letters)],
            "number": nums.to_numpy(), "letter": letters.to_numpy(),
            "x_m": df["X"].to_numpy(float) / 10.0, "y_m": df["Y"].to_numpy(float) / 10.0,
            "angle_deg": df["Angle"].to_numpy(float),
        })

    return {"corners": frame(ci.corners, "corner"),
            "marshal_sectors": frame(ci.marshal_sectors, "sector"),
            "rotation_deg": float(ci.rotation),
            "source": "FastF1 CircuitInfo (MultiViewer circuit API)"}


def track_status_frame(session) -> pd.DataFrame:
    ts = session.track_status
    return pd.DataFrame({"session_time_s": pd.to_timedelta(ts["Time"]).dt.total_seconds(),
                         "status": ts["Status"].astype(str).to_numpy(),
                         "message": ts["Message"].astype(str).to_numpy()})


def race_control_frame(session) -> pd.DataFrame:
    """Race-control messages with UTC times (whole seconds) and session time via t0_date."""
    m = session.race_control_messages
    t0 = pd.Timestamp(session.t0_date)
    t = pd.to_datetime(m["Time"])
    return pd.DataFrame({"time_utc": t.dt.tz_localize("UTC") if t.dt.tz is None else t,
                         "session_time_s": (t - t0).dt.total_seconds().to_numpy(),
                         "category": m["Category"].astype(str).to_numpy(),
                         "flag": m["Flag"].fillna("").astype(str).to_numpy(),
                         "scope": m["Scope"].fillna("").astype(str).to_numpy(),
                         "sector": pd.to_numeric(m["Sector"], errors="coerce").to_numpy(),
                         "message": m["Message"].astype(str).to_numpy()})


def provenance(session) -> dict:
    import fastf1

    info = session.session_info
    car = session.car_data
    return {
        "provider": "FastF1 (Formula 1 live-timing archive)",
        "fastf1_version": fastf1.__version__,
        "event": str(session.event["EventName"]),
        "official_event_name": info.get("Meeting", {}).get("OfficialName"),
        "location": str(session.event["Location"]),
        "session": session.name,
        "session_key": info.get("Key"),
        "archive_path": info.get("Path"),
        "t0_date_utc": str(pd.Timestamp(session.t0_date)),
        "channels_loaded": ["laps", "car_data", "pos_data", "track_status",
                            "race_control_messages", "circuit_info"],
        "telemetry_loaded": True,
        "n_laps": int(len(session.laps)),
        "n_drivers_with_car_data": int(len(car)) if car is not None else 0,
    }


def all_lap_telemetry(session, pad: int = 4):
    """(rows, telemetry dict keyed by (driver, lap_number)) for every lap with telemetry."""
    rows, tels = [], {}
    for _, lap in session.laps.iterrows():
        key = (str(lap["Driver"]), int(lap["LapNumber"]))
        rec = dict(driver=key[0], lap_number=key[1], team=str(lap["Team"]),
                   lap_time_s=_td(lap["LapTime"]))
        try:
            tels[key] = lap_telemetry_from_fastf1(lap, pad=pad)
            rec["telemetry"] = "ok"
        except Exception as e:  # noqa: BLE001 - recorded, never fatal for one lap
            rec["telemetry"] = f"unavailable: {type(e).__name__}"
        rows.append(rec)
    return pd.DataFrame(rows), tels

