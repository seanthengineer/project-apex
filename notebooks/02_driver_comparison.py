"""M01 | Exploratory speed comparison: VER vs NOR, 2025 Japanese GP qualifying.

Plots each driver's fastest timed lap as speed against ESTIMATED cumulative
driven distance (FastF1 add_distance, integrated from speed and time).
Equal distance values do NOT guarantee the same physical track position, so
this figure is exploratory. No spatially aligned time delta is computed here.

Run from the repository root:  python notebooks/02_driver_comparison.py
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import fastf1
import matplotlib
import pandas as pd

matplotlib.use("Agg")  # render straight to a file; no pop-up window needed
import matplotlib.pyplot as plt  # noqa: E402  (must come after matplotlib.use)

from apex.data_quality import summarize_feed  # noqa: E402

# --- 1. Configuration -------------------------------------------------------
ROOT = Path(__file__).resolve().parents[1]
CACHE_DIR = ROOT / "data" / "cache"
OUTPUT_DIR = ROOT / "outputs" / "generated"

YEAR, EVENT, SESSION = 2025, "Japanese Grand Prix", "Q"
DRIVERS = ("VER", "NOR")
COLOURS = {"VER": "tab:blue", "NOR": "tab:orange"}


def fastest_lap(session, driver: str):
    """Return the driver's fastest timed lap, or raise a clear error."""
    laps = session.laps.pick_drivers(driver)
    if laps.empty:
        raise ValueError(f"No lap rows for {driver}")
    lap = laps.pick_fastest()
    if lap is None or pd.isna(lap["LapTime"]):
        raise ValueError(f"No timed fastest lap for {driver}")
    return lap


def main() -> None:
    # --- 2. Load the cached session ------------------------------------------
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    fastf1.Cache.configure(cache_dir=str(CACHE_DIR))
    session = fastf1.get_session(YEAR, EVENT, SESSION)
    session.load()

    print("APEX M01 | EXPLORATORY SPEED COMPARISON")
    print(f"FastF1 {fastf1.__version__} | {session.event['EventName']} / {session.name}\n")

    # --- 3. Select laps and report lap metadata ------------------------------
    laps = {}
    for code in DRIVERS:
        lap = fastest_lap(session, code)
        laps[code] = lap
        print(
            f"{code}: lap {int(lap['LapNumber'])} | "
            f"{lap['LapTime'].total_seconds():.3f} s | compound {lap['Compound']}"
        )

    gap_s = (laps["NOR"]["LapTime"] - laps["VER"]["LapTime"]).total_seconds()
    print(f"\nOfficial lap-time gap, NOR minus VER: {gap_s:+.3f} s "
          "(positive = NOR slower)\n")

    # --- 4. Car telemetry + estimated distance --------------------------------
    telemetry = {}
    for code, lap in laps.items():
        car = lap.get_car_data().add_distance()
        telemetry[code] = car
        quality = summarize_feed(car, ("Speed", "Distance"))
        spacing_m = car["Distance"].diff().median()
        print(
            f"{code} car feed: {quality.samples} samples | "
            f"median interval {quality.median_interval_s} s | "
            f"median spacing {spacing_m:.1f} m | "
            f"estimated distance {car['Distance'].iloc[-1]:.1f} m | "
            f"speed {car['Speed'].min():.0f}-{car['Speed'].max():.0f} km/h | "
            f"duplicate/out-of-order stamps "
            f"{quality.duplicate_timestamps}/{quality.out_of_order_timestamps}"
        )

    # --- 5. Plot --------------------------------------------------------------
    fig, ax = plt.subplots(figsize=(14, 6))
    for code, car in telemetry.items():
        lap_s = laps[code]["LapTime"].total_seconds()
        ax.plot(car["Distance"], car["Speed"], color=COLOURS[code], linewidth=1.2,
                label=f"{code}  lap {int(laps[code]['LapNumber'])}  ({lap_s:.3f} s)")

    ax.set_xlabel("Estimated cumulative driven distance (m)  [integrated from speed, per lap]")
    ax.set_ylabel("Speed (km/h)")
    ax.set_title(f"{YEAR} {EVENT} qualifying: fastest timed laps, VER vs NOR\n"
                 "EXPLORATORY: equal distance does not guarantee equal track position")
    ax.grid(alpha=0.3)
    ax.legend(loc="lower right")
    fig.text(0.01, 0.01,
             f"Source: FastF1 {fastf1.__version__} car data (Speed, ~4 Hz). "
             "No spatial alignment, smoothing or time delta applied.",
             fontsize=8, alpha=0.7)
    fig.tight_layout(rect=(0, 0.03, 1, 1))

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUTPUT_DIR / "m01_ver_nor_suzuka_2025_q_speed.png"
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    print(f"\nSaved figure: {out_path.relative_to(ROOT)}")

    # --- 6. Provenance record next to the figure --------------------------------
    lines = [
        "APEX M01 | provenance for m01_ver_nor_suzuka_2025_q_speed.png",
        f"Generated (UTC): {datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S}",
        f"FastF1 version: {fastf1.__version__}",
        f"Session: {YEAR} {session.event['EventName']} / {session.name}",
        "Lap selection: pick_drivers(code).pick_fastest()",
    ]
    for code, lap in laps.items():
        car = telemetry[code]
        lines.append(
            f"{code}: lap {int(lap['LapNumber'])} | {lap['LapTime'].total_seconds():.3f} s | "
            f"compound {lap['Compound']} | {len(car)} car samples | "
            f"estimated distance {car['Distance'].iloc[-1]:.1f} m"
        )
    lines += [
        f"Official gap NOR minus VER: {gap_s:+.3f} s (positive = NOR slower)",
        "Distance basis: FastF1 add_distance() (integrated speed x time, per lap).",
        "Status: EXPLORATORY. No spatial alignment, smoothing or time delta applied.",
    ]
    prov_path = out_path.with_name(out_path.stem + "_provenance.txt")
    prov_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Saved provenance: {prov_path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
