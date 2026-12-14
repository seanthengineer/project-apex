"""Synthetic laps on the alignment figure-eight circuit (no FastF1, no provider data).

Builds on tests/corners/csynth.py. A lap carries brake, throttle and speed channels from the
true speed profile; its official timing anchors come from the simulation, so reference and
registration behaviour has known answers.
"""
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from apex.comparison.laps import prepare_laps
from apex.corners.telemetry import LapTelemetry

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "corners"))
from csynth import synthetic_tel  # noqa: E402


def make_lap(seed, driver, team, number=1, speed_offset=0.0, **meta):
    tel, _, _ = synthetic_tel(seed, driver=driver, lap=number, speed_offset=speed_offset)
    info = dict(tel.meta, team=team, compound="SOFT", **meta)
    info["sector3_ms"] = info["lap_time_ms"] - info["sector1_ms"] - info["sector2_ms"]
    # csynth's constant RPM would look like a frozen car feed; real RPM varies per sample.
    rpm = 5000.0 + 30.0 * tel.speed_kmh + 0.37 * np.arange(len(tel.car_t))
    return LapTelemetry(raw=replace(tel.raw, meta=info), throttle_pct=tel.throttle_pct,
                        brake=tel.brake, gear=tel.gear, rpm=rpm, meta=info)


def no_markers():
    empty = pd.DataFrame(columns=["label", "number", "letter", "x_m", "y_m", "angle_deg"])
    return {"corners": empty, "marshal_sectors": empty.copy(), "rotation_deg": 0.0,
            "source": "synthetic"}


def lap_set(*, others=3, selected=True, **meta):
    """Selected laps AAA 5 (team TA) and BBB 7 (team TB) plus one lap for each of `others`
    other teams. `meta` overrides apply to every lap."""
    laps = {}
    if selected:
        laps[("AAA", 5)] = make_lap(100, "AAA", "TA", 5, 1.0, **meta)
        laps[("BBB", 7)] = make_lap(101, "BBB", "TB", 7, 0.0, **meta)
    for t in range(others):
        laps[(f"C{t}", 2)] = make_lap(200 + t, f"C{t}", f"T{t}", 2, 0.2 * (t % 3), **meta)
    return laps


def store_of(laps):
    return prepare_laps(laps)
