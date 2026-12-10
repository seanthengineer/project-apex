"""Extract drawing geometry for the Research Lab gallery (M10 Prototype 02).

LAB PROTOTYPE support script. It reads the local FastF1 cache OFFLINE (no
network, no credentials) and writes small, rounded drawing data to
web/components/research-lab/data/geometry.json:

  * circuit outlines: the X/Y position samples of each session's fastest
    lap, scaled into a 1000-unit box (aspect kept). Geometry only.
  * M01 traces: speed, throttle, brake status and gear of the two Suzuka
    2025 qualifying laps compared in M01 (VER lap 16, NOR lap 14), each on
    its OWN speed-integrated distance axis, as in M01. Every measured car
    sample is kept; nothing is interpolated, smoothed or resampled onto a
    common axis.

The output is illustration input for gallery cards, not an analysis result.
It changes no research code and no research output.

Run from the repository root:
    .venv/Scripts/python.exe web/scripts/gallery_geometry.py
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "data" / "cache"
OUT = ROOT / "web" / "components" / "research-lab" / "data" / "geometry.json"

# (key, year, event name, used by)
SESSIONS = [
    ("suzuka", 2025, "Japanese Grand Prix", "M01 M02 M06"),
    ("baku", 2026, "Azerbaijan Grand Prix", "M04 M05 M06"),
    ("jeddah", 2025, "Saudi Arabian Grand Prix", "M06"),
    ("lasvegas", 2026, "Las Vegas Grand Prix", "M06"),
    ("lecastellet", 2022, "French Grand Prix", "M06"),
    ("marinabay", 2026, "Singapore Grand Prix", "M06"),
    ("melbourne", 2026, "Australian Grand Prix", "M06"),
    ("mexicocity", 2026, "Mexico City Grand Prix", "M06"),
    ("montreal", 2026, "Canadian Grand Prix", "M06"),
    ("portimao", 2021, "Portuguese Grand Prix", "M06"),
    ("sakhir", 2020, "Sakhir Grand Prix", "M06"),
    ("sochi", 2020, "Russian Grand Prix", "M06"),
    ("mugello", 2020, "Tuscan Grand Prix", "M09"),
]

NAMES = {
    "suzuka": "Suzuka", "baku": "Baku", "jeddah": "Jeddah", "lasvegas": "Las Vegas",
    "lecastellet": "Le Castellet", "marinabay": "Marina Bay", "melbourne": "Melbourne",
    "mexicocity": "Mexico City", "montreal": "Montréal", "portimao": "Portimão",
    "sakhir": "Sakhir", "sochi": "Sochi", "mugello": "Mugello",
}


def thin_outline(x: np.ndarray, y: np.ndarray, target: int = 170) -> list[list[float]]:
    """Keep every n-th measured position sample (no interpolation), scaled to a 1000 box."""
    ok = np.isfinite(x) & np.isfinite(y)
    x, y = x[ok], y[ok]
    step = max(1, len(x) // target)
    x, y = x[::step], y[::step]
    x0, y0 = x.min(), y.min()
    span = max(x.max() - x0, y.max() - y0)
    # Screen y grows downward: flip so the outline reads as the position frame does.
    return [[round(float((a - x0) / span * 1000), 1), round(float((y.max() - b) / span * 1000), 1)]
            for a, b in zip(x, y)]


def lap_channels(session, driver: str, lap_number: int, every: int = 1) -> dict:
    laps = session.laps
    lap = laps[(laps["Driver"] == driver) & (laps["LapNumber"] == lap_number)].iloc[0]
    car = lap.get_car_data().add_distance()
    car = car.iloc[::every]
    return {
        "driver": driver,
        "lap": int(lap_number),
        "lapTime": str(lap["LapTime"])[-12:-3],
        "distance": [round(float(v), 1) for v in car["Distance"]],
        "speed": [round(float(v), 1) for v in car["Speed"]],
        "throttle": [round(float(v)) for v in car["Throttle"]],
        "brake": [bool(v) for v in car["Brake"]],
        "gear": [int(v) for v in car["nGear"]],
    }


def main() -> None:
    import fastf1

    logging.getLogger("fastf1").setLevel(logging.ERROR)
    fastf1.Cache.enable_cache(str(CACHE))
    fastf1.Cache.offline_mode(True)

    out: dict = {
        "source": "FastF1 3.9.2 local cache, read offline. Outlines: position X/Y of each "
        "session's fastest qualifying lap, every n-th sample. Traces: every measured car "
        "sample, each lap on its own speed-integrated distance axis.",
        "circuits": {},
    }
    for key, year, event, used in SESSIONS:
        s = fastf1.get_session(year, event, "Q")
        s.load(laps=True, telemetry=True, weather=False, messages=False)
        lap = s.laps.pick_fastest()
        if lap is None:
            raise LookupError(f"{key}: no fastest lap in the cached session")
        pos = lap.get_pos_data()
        out["circuits"][key] = {
            "name": NAMES[key],
            "session": f"{year} {event}, qualifying",
            "lap": f"{lap['Driver']} lap {int(lap['LapNumber'])}",
            "usedBy": used,
            "points": thin_outline(pos["X"].to_numpy(float), pos["Y"].to_numpy(float)),
        }
        print(f"{key:12s} {year} {event}: {lap['Driver']} lap {int(lap['LapNumber'])}, "
              f"{len(out['circuits'][key]['points'])} pts")
        if key == "suzuka":
            colours = {r["Abbreviation"]: f"#{r['TeamColor']}" for _, r in s.results.iterrows()}
            out["m01"] = {
                "session": "2025 Japanese Grand Prix, qualifying",
                "officialGapSeconds": 0.012,
                "laps": [lap_channels(s, "VER", 16), lap_channels(s, "NOR", 14)],
                "teamColour": {"VER": colours.get("VER"), "NOR": colours.get("NOR")},
            }
            for t in out["m01"]["laps"]:
                print(f"  {t['driver']} lap {t['lap']} {t['lapTime']}: {len(t['speed'])} samples")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(f"wrote {OUT} ({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
