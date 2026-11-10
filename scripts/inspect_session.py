"""Inspect one real FastF1 lap without merging telemetry feeds.

Default study case: 2025 Japanese Grand Prix qualifying, Verstappen.
Run from the repository root: python scripts/inspect_session.py
"""

from __future__ import annotations

import argparse
from pathlib import Path

import fastf1
import pandas as pd

from apex.data_quality import summarize_feed

ROOT = Path(__file__).resolve().parents[1]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Inspect car and position samples from a fastest qualifying lap."
    )
    parser.add_argument("--year", type=int, default=2025)
    parser.add_argument("--event", default="Japanese Grand Prix")
    parser.add_argument("--session", default="Q")
    parser.add_argument("--driver", default="VER")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    cache_dir = ROOT / "data" / "cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    fastf1.Cache.configure(cache_dir=str(cache_dir))

    print("APEX | SESSION TELEMETRY INSPECTION")
    print(f"FastF1: {fastf1.__version__}")
    print(f"Requested: {args.year} {args.event} {args.session}, {args.driver.upper()}")
    print(f"Cache: {cache_dir}")

    session = fastf1.get_session(args.year, args.event, args.session)
    session.load()
    driver_laps = session.laps.pick_drivers(args.driver.upper())
    if driver_laps.empty:
        raise ValueError(f"No lap rows found for driver {args.driver!r}")

    lap = driver_laps.pick_fastest()
    if lap is None or pd.isna(lap["LapTime"]):
        raise ValueError(f"No timed fastest lap found for {args.driver!r}")

    print(f"Session: {session.event['EventName']} / {session.name}")
    print(f"Driver: {lap['Driver']} | Lap number: {lap['LapNumber']}")
    print(f"Fastest lap: {lap['LapTime'].total_seconds():.3f} s")

    feeds = (
        ("CAR", lap.get_car_data(), ("Speed", "Throttle", "Brake", "nGear")),
        ("POSITION", lap.get_pos_data(), ("X", "Y", "Z", "Status")),
    )
    for label, frame, expected in feeds:
        report = summarize_feed(frame, expected)
        print(f"\n{label} FEED")
        print(f"Samples: {report.samples}")
        print(f"Columns: {', '.join(frame.columns)}")
        print(f"Missing expected channels: {list(report.missing_columns)}")
        print(f"Null counts: {report.null_counts}")
        print(f"Missing Date timestamps: {report.missing_timestamps}")
        print(f"Duplicate Date timestamps: {report.duplicate_timestamps}")
        print(f"Out-of-order Date timestamps: {report.out_of_order_timestamps}")
        print(f"Date sampling interval (median): {report.median_interval_s} s")
        print(f"Source values: {report.source_counts}")

    print("\nINTERPRETATION: Separate feeds. No spatial or row-wise alignment performed.")
    print("Coordinate units and exact track reference require independent validation.")
    print("No cross-driver results or causal conclusions have been computed.")


if __name__ == "__main__":
    main()
