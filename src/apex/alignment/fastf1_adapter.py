"""The only alignment module that knows about FastF1 data structures.

Converts FastF1 lap telemetry into RawLap: SessionTime -> seconds, Speed km/h -> m/s,
X/Y/Z 1/10 m -> m (FastF1 3.9 documentation, 2020 onward). API zero-filled rows
(Speed = RPM = 0, or X = Y = Z = 0) are removed and counted, never interpolated over.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from apex.alignment.types import RawLap, TimingAnchors


def _seconds(td) -> np.ndarray:
    return pd.to_timedelta(td).dt.total_seconds().to_numpy()


def raw_lap_from_frames(car: pd.DataFrame, pos: pd.DataFrame, *, t_start: float, t_s1: float,
                        t_s2: float, t_end: float, meta: dict | None = None,
                        allow_missing_position: bool = False) -> RawLap:
    car_t, pos_t = _seconds(car["SessionTime"]), _seconds(pos["SessionTime"])
    car_zero = ((car["Speed"] == 0) & (car["RPM"] == 0)).to_numpy()
    pos_zero = ((pos["X"] == 0) & (pos["Y"] == 0) & (pos["Z"] == 0)).to_numpy()
    in_lap_car = (car_t >= t_start) & (car_t <= t_end)
    in_lap_pos = (pos_t >= t_start) & (pos_t <= t_end)
    m = dict(meta or {})
    m.update(car_zero_rows=int(car_zero.sum()), pos_zero_rows=int(pos_zero.sum()),
             car_zero_rows_in_lap=int((car_zero & in_lap_car).sum()),
             pos_zero_rows_in_lap=int((pos_zero & in_lap_pos).sum()))
    ck, pk = ~car_zero, ~pos_zero
    return RawLap(
        car_t=car_t[ck], speed_ms=car["Speed"].to_numpy(float)[ck] / 3.6,
        pos_t=pos_t[pk], x=pos["X"].to_numpy(float)[pk] / 10.0,
        y=pos["Y"].to_numpy(float)[pk] / 10.0, z=pos["Z"].to_numpy(float)[pk] / 10.0,
        anchors=TimingAnchors(t_start, t_s1, t_s2, t_end), meta=m,
        allow_missing_position=allow_missing_position)


def _td(x) -> float:
    return float(pd.Timedelta(x).total_seconds()) if pd.notna(x) else float("nan")


def lap_flags(lap) -> dict:
    """Official lap-validity fields used by alignment_eligibility."""
    return dict(
        is_accurate=bool(lap["IsAccurate"]),
        deleted=bool(lap["Deleted"]) if pd.notna(lap["Deleted"]) else False,
        track_status=str(lap["TrackStatus"]),
        pit_in=bool(pd.notna(lap["PitInTime"])),
        pit_out=bool(pd.notna(lap["PitOutTime"])),
    )


def raw_lap_from_fastf1(lap, pad: int = 4) -> RawLap:
    """Build a RawLap from a fastf1.core.Lap, padded by `pad` samples on both sides."""
    import fastf1

    car = lap.get_car_data(pad=pad, pad_side="both")
    pos = lap.get_pos_data(pad=pad, pad_side="both")
    meta = dict(driver=lap["Driver"], team=lap["Team"], lap_number=int(lap["LapNumber"]),
                lap_time=_td(lap["LapTime"]), compound=lap["Compound"],
                tyre_life=lap["TyreLife"], fresh_tyre=lap["FreshTyre"],
                fastf1_version=fastf1.__version__, **lap_flags(lap))
    return raw_lap_from_frames(car, pos, t_start=_td(lap["LapStartTime"]),
                               t_s1=_td(lap["Sector1SessionTime"]),
                               t_s2=_td(lap["Sector2SessionTime"]), t_end=_td(lap["Time"]),
                               meta=meta)
