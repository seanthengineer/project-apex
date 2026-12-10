"""Gap-preserving channel payloads for distance inspection and elapsed replay."""
from types import SimpleNamespace

import numpy as np
import pandas as pd

from apex.corners.telemetry import suspect_samples, unreliable_samples

from .models import ChannelInfo, LapSeries, Point, Reason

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


def from_fastf1(session, lap, season):
    source = session.car_data.get(str(lap["DriverNumber"]))
    if source is None:
        return pd.DataFrame(columns=["elapsed_ms", "station_m", "removed", *COLUMNS])
    start, finish = lap["LapStartTime"], lap["Time"]
    if pd.isna(start) or pd.isna(finish):
        return pd.DataFrame(columns=["elapsed_ms", "station_m", "removed", *COLUMNS])
    use = lap.get_car_data(pad=4, pad_side="both")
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
                                  message="No verified active-aero channel is available."))
        result.append(ChannelInfo(key=key, label=label, unit=unit, kind=kind,
                                  source_ref=provenance.source, availability_by_role=role_coverage,
                                  reasons=reasons))
    return result
