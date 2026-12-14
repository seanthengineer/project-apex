"""Associate authentic FastF1 session weather observations with laps by session timestamp."""
import logging

import numpy as np
import pandas as pd

from apex.qualifying.numbers import car_number

from . import models as m
from . import series

LOG = logging.getLogger(__name__)
# FastF1 weather updates once per minute; cap carry-forward before a lap so a mid-session feed
# dropout never attaches stale weather from an earlier qualifying segment.
MAX_LOOKBACK_S = 300.0


def _sec(value) -> float | None:
    if value is None or pd.isna(value):
        return None
    try:
        seconds = pd.Timedelta(value).total_seconds()
    except (TypeError, ValueError):
        return None
    return float(seconds) if np.isfinite(seconds) else None


def _bounded_float(value, low: float, high: float) -> float | None:
    if value is None or isinstance(value, (bool, np.bool_)) or pd.isna(value):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if np.isfinite(number) and low <= number <= high else None


def _wind_direction(value) -> int | None:
    if value is None or isinstance(value, (bool, np.bool_)) or pd.isna(value):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not np.isfinite(number) or not number.is_integer():
        return None
    deg = int(number)
    return deg if 0 <= deg <= 360 else None


def _rainfall(value) -> bool | None:
    if value is None or pd.isna(value):
        return None
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, (int, float, np.integer, np.floating)) and value in (0, 1):
        return bool(value)
    return None


def _is_fastf1_zero_fallback_row(row: dict) -> bool:
    """True when every channel matches FastF1's `conv(0)` missing-key substitution."""
    return (
        row.get("Pressure") == 0
        and row.get("Humidity") == 0
        and row.get("AirTemp") == 0
        and row.get("TrackTemp") == 0
        and row.get("WindSpeed") == 0
        and row.get("WindDirection") == 0
        and row.get("Rainfall") in (False, 0)
    )


def _record(row: dict) -> m.LapWeather | None:
    if _is_fastf1_zero_fallback_row(row):
        return None
    weather = m.LapWeather(
        air_temp_c=_bounded_float(row.get("AirTemp"), -50.0, 80.0),
        track_temp_c=_bounded_float(row.get("TrackTemp"), -50.0, 100.0),
        # FastF1 substitutes 0.0 when Humidity or Pressure is missing; 0 % RH and 0 mbar are unphysical.
        humidity_pct=_bounded_float(row.get("Humidity"), 0.5, 100.0),
        pressure_mbar=_bounded_float(row.get("Pressure"), 500.0, 1150.0),
        wind_speed_ms=_bounded_float(row.get("WindSpeed"), 0.0, 100.0),
        wind_direction_deg=_wind_direction(row.get("WindDirection")),
        rainfall=_rainfall(row.get("Rainfall")),
    )
    if all(getattr(weather, name) is None for name in m.LapWeather.model_fields):
        return None
    return weather


class WeatherIndex:
    """Sorted session-timestamp weather observations for O(log N) per-lap lookup."""

    def __init__(self, times: np.ndarray, records: list[m.LapWeather | None]):
        self.times = times
        self.records = records

    @classmethod
    def from_session(cls, session, sid: str) -> "WeatherIndex":
        try:
            frame = session.weather_data
        except Exception:  # noqa: BLE001 - unloaded weather is normal in offline partial caches
            return cls(np.empty(0, dtype=float), [])
        if frame is None or not len(frame) or "Time" not in frame.columns:
            return cls(np.empty(0, dtype=float), [])
        try:
            raw_times = pd.to_timedelta(frame["Time"], errors="coerce").dt.total_seconds().to_numpy(
                dtype=float
            )
            valid = np.isfinite(raw_times)
            if not valid.any():
                return cls(np.empty(0, dtype=float), [])
            sub = frame.loc[valid].reset_index(drop=True)
            times = raw_times[valid]
            order = np.argsort(times, kind="stable")
            sorted_times = times[order]
            rows = sub.to_dict("records")
            records = [_record(rows[int(i)]) for i in order]
            return cls(sorted_times, records)
        except Exception:  # noqa: BLE001 - corrupt weather never blocks lap inventory
            LOG.warning("Weather table unreadable for %s", sid, exc_info=True)
            return cls(np.empty(0, dtype=float), [])

    def match(self, start_s: float | None, end_s: float | None) -> m.LapWeather | None:
        """First observation within [start_s, end_s], else last observation within MAX_LOOKBACK_S."""
        if not len(self.times):
            return None
        if start_s is not None and end_s is not None and end_s >= start_s:
            at = int(np.searchsorted(self.times, start_s, side="left"))
            if at < len(self.times) and self.times[at] <= end_s:
                return self.records[at]
            before = int(np.searchsorted(self.times, end_s, side="right")) - 1
            if before >= 0 and start_s - self.times[before] <= MAX_LOOKBACK_S:
                return self.records[before]
            return None
        target = end_s if end_s is not None else start_s
        if target is None:
            return None
        before = int(np.searchsorted(self.times, target, side="right")) - 1
        if before >= 0 and target - self.times[before] <= MAX_LOOKBACK_S:
            return self.records[before]
        return None


def _lap_span(lap, clock: series.LapClock | None, starts_by_car: dict[str, np.ndarray]):
    if clock is not None:
        try:
            window = clock.window(lap)
        except Exception:  # noqa: BLE001
            window = None
        if window is not None:
            return window.start.total_seconds(), window.end.total_seconds()

    start_s = _sec(lap.get("LapStartTime"))
    end_s = _sec(lap.get("Time"))
    dur_s = _sec(lap.get("LapTime"))
    pit_out_s = _sec(lap.get("PitOutTime"))
    pit_in_s = _sec(lap.get("PitInTime"))

    if start_s is None and pit_out_s is not None:
        start_s = pit_out_s
    if start_s is None and end_s is not None and dur_s is not None and dur_s > 0:
        start_s = end_s - dur_s
    if end_s is None and start_s is not None:
        if dur_s is not None and dur_s > 0:
            end_s = start_s + dur_s
        elif pit_in_s is not None and pit_in_s >= start_s:
            end_s = pit_in_s
        else:
            try:
                car = car_number(lap.get("DriverNumber"))
            except Exception:  # noqa: BLE001
                car = ""
            stops = starts_by_car.get(car, np.empty(0))
            later = stops[np.searchsorted(stops, start_s, side="right"):]
            if len(later):
                end_s = min(float(later[0]), start_s + series.LAP_CAP_S)
            else:
                end_s = start_s
    return start_s, end_s


def for_laps(session, sid: str, count: int, clock: series.LapClock | None = None) -> list:
    """Associate a `LapWeather | None` with each of the first `count` rows of `session.laps`."""
    out = [None] * count
    if count <= 0:
        return out
    index = WeatherIndex.from_session(session, sid)
    if not len(index.times):
        return out
    try:
        laps = session.laps
        rows = list(laps.iterrows())
    except Exception:  # noqa: BLE001
        LOG.warning("Session laps unavailable for weather association on %s", sid, exc_info=True)
        return out

    starts_by_car: dict[str, np.ndarray] = dict(clock.starts) if clock is not None else {}
    if not starts_by_car:
        try:
            for key, group in laps.groupby(laps["DriverNumber"].map(car_number)):
                stamps = pd.to_timedelta(group["LapStartTime"], errors="coerce").dt.total_seconds()
                vals = stamps.to_numpy(dtype=float)
                starts_by_car[key] = np.sort(vals[np.isfinite(vals)])
        except Exception:  # noqa: BLE001
            starts_by_car = {}

    for position, (_, lap) in enumerate(rows[:count]):
        try:
            start_s, end_s = _lap_span(lap, clock, starts_by_car)
            out[position] = index.match(start_s, end_s)
        except Exception:  # noqa: BLE001 - one lap never blocks weather on other laps
            LOG.warning("Weather lookup failed for lap %d of %s", position, sid, exc_info=True)
    return out
