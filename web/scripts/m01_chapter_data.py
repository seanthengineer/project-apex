"""Extract the M01 chapter data for the web chapter /research/m01.

Support script. It reads the local FastF1 cache OFFLINE (no
network, no credentials) and reproduces, sample for sample, the inputs of the
published M01 figures (notebooks/03_figure_gallery.py):

  * lap selection: session.laps.pick_drivers(code).pick_fastest();
  * car data: lap.get_car_data().add_distance() (Speed, Throttle, Brake,
    nGear, RPM, and each lap's own speed-integrated Distance);
  * position data: lap.get_pos_data() (X, Y, Status).

Every car and position sample is kept with its timestamp. Nothing is
smoothed, resampled or aligned. The only derived per-sample quantity is the
one figure 03 uses, speed linearly interpolated in time onto the position
timestamps; it is written under its own key ("speedInterp") and labelled as
interpolated. The "checks" block recomputes every number the chapter quotes,
so each can be compared with research/m01/README.md and
assets/figures/README.md.

It changes no research code and no research output.

Run from the repository root:
    .venv/Scripts/python.exe web/scripts/m01_chapter_data.py
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "data" / "cache"
OUT = ROOT / "web" / "components" / "m01" / "data" / "m01-laps.json"

YEAR, EVENT, SESSION = 2025, "Japanese Grand Prix", "Q"
DRIVERS = ("VER", "NOR")


def seconds(td) -> np.ndarray:
    return td.dt.total_seconds().to_numpy(float)


def lap_record(session, code: str) -> dict:
    lap = session.laps.pick_drivers(code).pick_fastest()
    car = lap.get_car_data().add_distance()
    pos = lap.get_pos_data()

    t0 = lap["LapStartTime"].total_seconds()
    t_car = seconds(car["SessionTime"])
    t_pos = seconds(pos["SessionTime"])
    speed = car["Speed"].to_numpy(float)
    dt = np.diff(t_car)
    x, y = pos["X"].to_numpy(float), pos["Y"].to_numpy(float)
    outside = int(((t_pos < t_car[0]) | (t_pos > t_car[-1])).sum())

    return {
        "driver": code,
        "lap": int(lap["LapNumber"]),
        "lapTimeSeconds": round(lap["LapTime"].total_seconds(), 3),
        "compound": str(lap["Compound"]),
        "car": {
            # Seconds from the lap's start (LapStartTime), to the provider's millisecond resolution.
            "t": [round(v - t0, 3) for v in t_car],
            "distance": [round(float(v), 3) for v in car["Distance"]],
            "speed": [float(v) for v in speed],
            "throttle": [float(v) for v in car["Throttle"]],
            "brake": [bool(v) for v in car["Brake"]],
            "gear": [int(v) for v in car["nGear"]],
            "rpm": [float(v) for v in car["RPM"]],
        },
        "pos": {
            "t": [round(v - t0, 3) for v in t_pos],
            "x": [float(v) for v in x],
            "y": [float(v) for v in y],
            # Figure 03's method: np.interp in SessionTime; ends clamp to the end values.
            "speedInterp": [round(float(v), 2) for v in np.interp(t_pos, t_car, speed)],
        },
        "checks": {
            "carSamples": int(len(car)),
            "posSamples": int(len(pos)),
            "medianIntervalS": round(float(np.median(dt)), 4),
            "minIntervalS": round(float(dt.min()), 4),
            "maxIntervalS": round(float(dt.max()), 4),
            "medianStepM": round(float(np.median(np.diff(car["Distance"].to_numpy(float)))), 2),
            "estimatedDistanceM": round(float(car["Distance"].iloc[-1]), 1),
            "firstCarSampleAfterStartS": round(float(t_car[0] - t0), 3),
            "firstDistanceM": round(float(car["Distance"].iloc[0]), 1),
            "brakeOnSamples": int(car["Brake"].astype(bool).sum()),
            "speedMinKmh": float(speed.min()),
            "speedMaxKmh": float(speed.max()),
            "posOutsideCarTime": outside,
            "xyPathLengthRaw": round(float(np.hypot(np.diff(x), np.diff(y)).sum()), 0),
            "statusCounts": {str(k): int(v) for k, v in pos["Status"].value_counts().items()},
        },
    }


def main() -> None:
    import fastf1

    logging.getLogger("fastf1").setLevel(logging.ERROR)
    fastf1.Cache.enable_cache(str(CACHE))
    fastf1.Cache.offline_mode(True)
    s = fastf1.get_session(YEAR, EVENT, SESSION)
    s.load(laps=True, telemetry=True, weather=False, messages=False)

    laps = [lap_record(s, code) for code in DRIVERS]
    gap = round(laps[1]["lapTimeSeconds"] - laps[0]["lapTimeSeconds"], 3)
    out = {
        "source": f"FastF1 {fastf1.__version__}, local cache read offline. {YEAR} {EVENT} "
        "qualifying. Lap selection pick_drivers(code).pick_fastest(); car data "
        "get_car_data().add_distance(); position data get_pos_data(). Unsmoothed.",
        "session": f"{YEAR} {EVENT}, qualifying",
        "officialGapSeconds": gap,
        "laps": laps,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(f"wrote {OUT} ({OUT.stat().st_size // 1024} KB); official gap {gap:+.3f} s")
    for lap in laps:
        print(lap["driver"], "lap", lap["lap"], lap["lapTimeSeconds"], lap["compound"])
        print("  ", json.dumps(lap["checks"]))


if __name__ == "__main__":
    main()
