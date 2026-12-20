"""Gap-preserving channel payloads for distance inspection and elapsed replay."""
import logging
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Literal

import numpy as np
import pandas as pd

from apex.corners.telemetry import suspect_samples, unreliable_samples
from apex.qualifying.numbers import car_number

from .models import ChannelInfo, LapSeries, Point, Reason

LOG = logging.getLogger(__name__)

CHANNELS = (
    ("speed_kmh", "Speed", "km/h", "continuous"),
    ("throttle_pct", "Throttle", "%", "continuous"),
    ("brake", "Brake", "boolean", "discrete"),
    ("gear", "Gear", "integer", "discrete"),
    ("rpm", "RPM", "rpm", "continuous"),
    ("drs_code", "DRS", "code", "discrete"),
)
COLUMNS = [channel[0] for channel in CHANNELS]
GAP_MS = 600.0


def num(value):
    return float(value) if pd.notna(value) and np.isfinite(value) else None


def _clean(frame):
    """Mask basic car samples with the M05 rules without any position dependency."""
    frame = frame.sort_values("elapsed_ms", kind="stable").copy()
    duplicate = frame.elapsed_ms.duplicated(keep=False)
    frame = frame.assign(removed=duplicate | (frame.speed_kmh.eq(0) & frame.rpm.eq(0)))
    frame = frame.loc[frame.elapsed_ms.notna()].drop_duplicates("elapsed_ms")
    # Keep the removed rows as explicit breaks in the elapsed payload.
    ids = np.flatnonzero(~frame.removed.to_numpy())
    if len(ids):
        def samples(i):
            view = frame.iloc[i]
            return SimpleNamespace(speed_kmh=view.speed_kmh.to_numpy(), rpm=view.rpm.to_numpy(),
                                   gear=view.gear.to_numpy(),
                                   car_t=view.elapsed_ms.to_numpy() / 1000)
        bad = unreliable_samples(samples(ids))
        while bad.any():
            frame.iloc[ids[bad], frame.columns.get_loc("removed")] = True
            ids = ids[~bad]
            bad = suspect_samples(samples(ids))
    return frame


LAP_CAP_S = 300.0


def empty_frame():
    return pd.DataFrame(columns=["elapsed_ms", "station_m", "removed", *COLUMNS])


@dataclass(frozen=True)
class Window:
    """A lap's span on the session clock. `basis` says where its end came from."""
    start: pd.Timedelta
    end: pd.Timedelta
    basis: Literal["lap_time", "next_lap_start", "last_sample"]


def _seconds(values) -> np.ndarray:
    stamps = pd.to_timedelta(pd.Series(values)).dt.total_seconds().to_numpy(dtype=float)
    return np.sort(stamps[np.isfinite(stamps)])


class LapClock:
    """Where each lap sits on the car-feed clock, for laps with or without a recorded end.

    A lap with a `Time` ends there. Otherwise it ends at the same driver's next
    `LapStartTime`, or at the last car sample, never more than LAP_CAP_S after its start.
    Nothing is interpolated: the window only selects the car samples that exist.
    """

    def __init__(self, session):
        self.samples, self.starts = {}, {}
        for key, frame in dict(getattr(session, "car_data", None) or {}).items():
            try:
                self.samples[car_number(key)] = _seconds(frame["SessionTime"])
            except (KeyError, TypeError, ValueError, AttributeError):
                LOG.warning("Car clock unavailable for driver %s", key, exc_info=True)
        try:
            laps = session.laps
            for key, group in laps.groupby(laps["DriverNumber"].map(car_number)):
                self.starts[key] = _seconds(group["LapStartTime"])
        except (KeyError, TypeError, ValueError, AttributeError):
            LOG.warning("Lap start clock unavailable", exc_info=True)

    def needs_samples(self, lap) -> bool:
        """True when this lap's window may end at the last car sample (no recorded end and no
        later lap start): it cannot be known before the driver's feed is read."""
        start = lap["LapStartTime"]
        if pd.isna(start) or pd.notna(lap["Time"]):
            return False
        stops = self.starts.get(car_number(lap["DriverNumber"]), np.empty(0))
        return not len(stops[np.searchsorted(stops, start.total_seconds(), side="right"):])

    def window(self, lap) -> Window | None:
        start = lap["LapStartTime"]
        if pd.isna(start):
            return None
        end = lap["Time"]
        if pd.notna(end):
            return Window(start, end, "lap_time") if end > start else None
        car, begin = car_number(lap["DriverNumber"]), start.total_seconds()
        stops = self.starts.get(car, np.empty(0))
        later = stops[np.searchsorted(stops, begin, side="right"):]
        basis, stop = "next_lap_start", None
        if len(later):
            stop = later[0]
        else:
            seen = self.samples.get(car, np.empty(0))
            if len(seen) and seen[-1] > begin:
                basis, stop = "last_sample", seen[-1]
        if stop is None:
            return None
        return Window(start, start + pd.Timedelta(min(stop, begin + LAP_CAP_S) - begin,
                                                  unit="s"), basis)

    def count(self, car, window: Window | None) -> int:
        if window is None:
            return 0
        seen = self.samples.get(car_number(car), np.empty(0))
        low, high = window.start.total_seconds(), window.end.total_seconds()
        return int(np.searchsorted(seen, high, side="right")
                   - np.searchsorted(seen, low, side="left"))

    def coverage_ms(self, car, window: Window | None) -> int | None:
        """Span from the lap start to its last car sample inside the window."""
        if not self.count(car, window):
            return None
        seen = self.samples[car_number(car)]
        last = seen[np.searchsorted(seen, window.end.total_seconds(), side="right") - 1]
        return int(round((last - window.start.total_seconds()) * 1000))


def has_telemetry(session, lap) -> bool:
    """False for a lap a provider lists without its own telemetry (TracingInsights
    `telemetry_laps`). FastF1 sessions do not list them: their laps are always sliced."""
    listed = getattr(session, "telemetry_laps", None)
    if listed is None:
        return True
    number = lap["LapNumber"]
    return pd.notna(number) and (car_number(lap["DriverNumber"]), int(number)) in listed


def from_fastf1(session, lap, season, clock: LapClock | None = None):
    source = session.car_data.get(str(lap["DriverNumber"]))
    if source is None or not has_telemetry(session, lap):
        return empty_frame()
    window = (clock or LapClock(session)).window(lap)
    if window is None:
        return empty_frame()
    start, finish = window.start, window.end
    use = None
    if pd.notna(lap["Time"]):
        try:
            use = lap.get_car_data(pad=4, pad_side="both")
        except Exception:  # noqa: BLE001 - slice the feed by session time instead
            LOG.info("Lap.get_car_data unavailable; slicing car data by session time",
                     exc_info=True)
    if use is None:
        stamps = pd.to_timedelta(source["SessionTime"])
        use = source[(stamps >= start) & (stamps <= finish)]
    if not len(use):
        return empty_frame()
    elapsed = (pd.to_timedelta(use.SessionTime) - start).dt.total_seconds() * 1000
    df = pd.DataFrame({
        "elapsed_ms": elapsed, "station_m": np.nan,
        "speed_kmh": use.get("Speed", np.nan), "throttle_pct": use.get("Throttle", np.nan),
        "brake": use.get("Brake", np.nan), "gear": use.get("nGear", np.nan),
        "rpm": use.get("RPM", np.nan),
        "drs_code": use.get("DRS", np.nan) if season < 2026 else np.nan,
    })
    cleaned = _clean(df)
    return cleaned.loc[cleaned.elapsed_ms.between(0, (finish - start).total_seconds() * 1000)]


def from_historical(rows, lap, season):
    if not rows:
        return pd.DataFrame(columns=["elapsed_ms", "station_m", "removed", *COLUMNS])
    src = pd.DataFrame(rows)
    time = pd.to_datetime(src.date, utc=True, errors="coerce")
    src = src[(time >= lap.start_utc) & (time <= lap.end_utc)].copy()
    elapsed = (time.loc[src.index] - lap.start_utc).dt.total_seconds() * 1000
    brake = src.get("brake", pd.Series(dtype=float, index=src.index)).map({0: False, 100: True})
    return _clean(pd.DataFrame({
        "elapsed_ms": elapsed, "station_m": np.nan, "speed_kmh": src.get("speed", np.nan),
        "throttle_pct": src.get("throttle", np.nan), "brake": brake,
        "gear": src.get("n_gear", np.nan), "rpm": src.get("rpm", np.nan),
        "drs_code": src.get("drs", np.nan) if season < 2026 else np.nan,
    }))


def with_stations(frame, raw, cleaned, registered, length):
    """Map only the exact retained native car timestamps from successful registration."""
    frame = frame.copy()
    anchor = raw.raw.anchors.t_start
    timestamps = np.round((cleaned.car_t - anchor) * 1000, 6)
    stations = np.asarray(registered, dtype=float).copy()
    stations[(stations < 0) | (stations > length)] = np.nan
    mapped = pd.Series(stations, index=timestamps)
    # Differences in the independent basic mask may only remove values.
    raw_clock = np.round((raw.car_t - anchor) * 1000, 6)
    known = np.isin(np.round(frame.elapsed_ms, 6), raw_clock)
    frame.loc[known & ~np.isin(np.round(frame.elapsed_ms, 6), timestamps), "removed"] = True
    frame["station_m"] = np.round(frame.elapsed_ms, 6).map(mapped)
    frame.loc[frame.removed, "station_m"] = np.nan
    return frame


def _values(row):
    speed, throttle, rpm = num(row.speed_kmh), num(row.throttle_pct), num(row.rpm)
    gear, drs = num(row.gear), num(row.drs_code)
    return {
        "speed_kmh": speed if speed is not None and speed >= 0 else None,
        "throttle_pct": throttle if throttle is not None and 0 <= throttle <= 100 else None,
        "rpm": rpm if rpm is not None and rpm > 0 else None,
        "brake": bool(row.brake) if pd.notna(row.brake) and row.brake in (0, 1, False, True) else None,
        "gear": int(gear) if gear is not None and gear.is_integer() and 0 <= gear <= 8 else None,
        "drs_code": int(drs) if drs is not None and drs.is_integer() and 0 <= drs <= 14 else None,
    }


def payload(frame, lap_id, axis):
    coverage = {k: [] for k in (*COLUMNS, "position")}
    previous_time, previous_station, previous_axis = None, None, None
    active = {}
    points = []
    pending_break = False
    for row in frame.itertuples(index=False):
        if row.removed:
            pending_break = True
            continue
        station = num(row.station_m)
        elapsed = num(row.elapsed_ms)
        x = station if axis == "distance" else elapsed
        if x is None or (previous_axis is not None and x <= previous_axis):
            pending_break = True
            continue
        broken = pending_break or (previous_time is not None and elapsed - previous_time > GAP_MS)
        values = _values(row)
        active_breaks = []
        for key, value in (("position", station), *values.items()):
            if value is None:
                active.pop(key, None)
                active_breaks.append(key)
                continue
            position_reset = key == "position" and (
                previous_station is not None and station <= previous_station)
            if broken or position_reset or key not in active:
                active[key] = [x, x]
                coverage[key].append(active[key])
                if points:
                    active_breaks.append(key)
            else:
                active[key][1] = x
        points.append(Point(station_m=station, elapsed_ms=elapsed if axis == "elapsed" else None,
                            values=values, break_before=active_breaks))
        previous_time, previous_station, previous_axis = elapsed, station, x
        pending_break = False
    return LapSeries(lap_id=lap_id, points=points, coverage=coverage)


def channel_info(roles, provenance, *, season):
    result = []
    for key, label, unit, kind in CHANNELS:
        role_coverage = {}
        for role, series in roles.items():
            covered = [] if series is None else series.coverage[key]
            role_coverage[role] = ("unavailable" if not covered else
                                   "partial" if len(covered) > 1 else "available")
        reasons = []
        if key == "drs_code" and season >= 2026:
            reasons.append(Reason(code="aero_unavailable",
                                  message="Active aero data is unavailable."))
        result.append(ChannelInfo(key=key, label=label, unit=unit, kind=kind,
                                  source_ref=provenance.source, availability_by_role=role_coverage,
                                  reasons=reasons))
    return result
