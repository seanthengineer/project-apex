"""M01.1 | Visual evidence gallery: VER vs NOR, 2025 Japanese GP qualifying.

Produces five figures from genuine FastF1 telemetry of each driver's fastest
timed lap. No smoothing is applied. Distance-based overlays use FastF1's
ESTIMATED driven distance (add_distance), so equal distance does not
guarantee equal physical track position. Brake is an on/off flag only.

Run from the repository root:  python notebooks/03_figure_gallery.py
Outputs go to outputs/generated/gallery/ (git-ignored) for review.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import fastf1
import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.collections import LineCollection  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, Normalize  # noqa: E402

# --- Configuration ----------------------------------------------------------
ROOT = Path(__file__).resolve().parents[1]
CACHE_DIR = ROOT / "data" / "cache"
OUT_DIR = ROOT / "outputs" / "generated" / "gallery"

YEAR, EVENT, SESSION = 2025, "Japanese Grand Prix", "Q"
DRIVERS = ("VER", "NOR")

# Visual design: one consistent palette for every figure.
COLOURS = {"VER": "#184f95", "NOR": "#eb6834"}  # identity: dark blue VER, orange NOR
SURFACE, INK, INK_2, MUTED, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9"

# Figure 03: hue identifies the driver, lightness encodes speed (light = slow, dark = fast).
SPEED_CMAPS = {
    "VER": LinearSegmentedColormap.from_list(
        "ver_speed", ["#d6e6fb", "#6da7ec", "#256abf", "#0d366b", "#081f40"]),
    "NOR": LinearSegmentedColormap.from_list(
        "nor_speed", ["#fde3d3", "#f5a77c", "#e0612e", "#a33d12", "#4f1a04"]),
}
SPEED_RANGE_KMH = (70, 330)  # one fixed, shared scale; covers both laps' 74-325 km/h

plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "axes.edgecolor": "#c3c2b7", "axes.labelcolor": INK_2, "axes.titlecolor": INK,
    "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.labelsize": 9.5, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
    "axes.spines.top": False, "axes.spines.right": False,
    "xtick.color": MUTED, "ytick.color": MUTED, "xtick.labelsize": 8.5, "ytick.labelsize": 8.5,
    "legend.frameon": False, "legend.fontsize": 9, "font.family": "sans-serif",
})

DIST_LABEL = "Estimated driven distance (m)  [FastF1 add_distance: integrated speed × time, per lap]"
EXPLORATORY = ("EXPLORATORY: distance axis is estimated per lap; equal distance "
               "does not guarantee equal track position.")


# --- Data loading -----------------------------------------------------------
def lap_time_str(lap) -> str:
    seconds = lap["LapTime"].total_seconds()
    return f"{int(seconds // 60)}:{seconds % 60:06.3f}"


def load_laps() -> tuple[object, dict[str, dict]]:
    """Load the cached session and each driver's fastest lap, car and position feeds."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    fastf1.Cache.configure(cache_dir=str(CACHE_DIR))
    session = fastf1.get_session(YEAR, EVENT, SESSION)
    session.load()

    data = {}
    for code in DRIVERS:
        lap = session.laps.pick_drivers(code).pick_fastest()
        if lap is None or pd.isna(lap["LapTime"]):
            raise ValueError(f"No timed fastest lap for {code}")
        data[code] = {
            "lap": lap,
            "car": lap.get_car_data().add_distance(),
            "pos": lap.get_pos_data(),
        }
    return session, data


# --- Shared figure helpers --------------------------------------------------
def header(fig, data: dict, title: str) -> float:
    """Draw title + lap subtitle a fixed distance (in inches) from the top.

    Returns the figure fraction where the plotting area should end.
    """
    h = fig.get_figheight()
    laps = "    ".join(
        f"{c} lap {int(d['lap']['LapNumber'])} · {lap_time_str(d['lap'])}" for c, d in data.items()
    )
    fig.text(0.01, 1 - 0.18 / h, title, va="top", fontsize=14, fontweight="bold", color=INK)
    fig.text(0.01, 1 - 0.50 / h, f"{YEAR} Japanese Grand Prix qualifying, Suzuka · "
             f"fastest timed laps · {laps}", va="top", fontsize=9.5, color=INK_2)
    return 1 - 0.80 / h


def footer(fig, note: str = EXPLORATORY) -> float:
    """Draw the source line; return the figure fraction where plots may start."""
    h = fig.get_figheight()
    fig.text(0.01, 0.10 / h,
             f"Source: FastF1 {fastf1.__version__} car/position data, unsmoothed. {note}",
             fontsize=7.5, color=MUTED)
    return 0.30 / h


def finish(fig, data: dict, title: str, note: str = EXPLORATORY) -> None:
    """Add header/footer and fit the axes between them."""
    top, bottom = header(fig, data, title), footer(fig, note)
    fig.tight_layout(rect=(0, bottom, 1, top))


def save(fig, name: str) -> Path:
    path = OUT_DIR / name
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def plot_brake_lanes(ax, data: dict) -> None:
    """One lane per driver; filled where the boolean Brake flag is True.

    step='post' holds each sample's state until the next sample (~0.24 s), so
    edges are only known to within one sample interval.
    """
    for i, (code, d) in enumerate(data.items()):
        car = d["car"]
        on = car["Brake"].astype(bool).to_numpy()
        ax.fill_between(car["Distance"], i - 0.35, i + 0.35, where=on, step="post",
                        color=COLOURS[code], linewidth=0)
    ax.set_yticks(range(len(data)), list(data))
    ax.set_ylim(-0.7, len(data) - 0.3)
    ax.invert_yaxis()
    ax.grid(axis="y", visible=False)


# --- Figures ----------------------------------------------------------------
def fig_speed(data: dict) -> Path:
    fig, ax = plt.subplots(figsize=(13, 6))
    for code, d in data.items():
        ax.plot(d["car"]["Distance"], d["car"]["Speed"], color=COLOURS[code],
                linewidth=1.6, label=code)
    ax.set_xlabel(DIST_LABEL)
    ax.set_ylabel("Speed (km/h)")
    ax.legend(loc="lower left", ncols=2)
    finish(fig, data, "Speed vs estimated driven distance")
    return save(fig, "01_speed_vs_distance.png")


def fig_throttle_brake(data: dict) -> Path:
    fig, (ax_t, ax_b) = plt.subplots(2, 1, figsize=(13, 7), sharex=True,
                                     gridspec_kw={"height_ratios": [3, 1.1]})
    for code, d in data.items():
        ax_t.plot(d["car"]["Distance"], d["car"]["Throttle"], color=COLOURS[code],
                  linewidth=1.4, label=code)
    ax_t.set_ylabel("Throttle (%)")
    ax_t.set_ylim(-3, 105)
    ax_t.set_title("Throttle (reported pedal channel, %)")
    ax_t.legend(loc="lower left", ncols=2)

    plot_brake_lanes(ax_b, data)
    ax_b.set_title("Brake status: on/off flag only (not pressure or braking force)")
    ax_b.set_xlabel(DIST_LABEL)

    finish(fig, data, "Throttle and brake status")
    return save(fig, "02_throttle_brake.png")


def speed_on_position(d: dict) -> tuple[np.ndarray, int]:
    """Linearly interpolate car Speed onto position timestamps (by SessionTime).

    Returns the interpolated speeds and how many position samples fell outside
    the car-data time range (np.interp clamps those to the end values).
    """
    t_car = d["car"]["SessionTime"].dt.total_seconds().to_numpy()
    t_pos = d["pos"]["SessionTime"].dt.total_seconds().to_numpy()
    outside = int(((t_pos < t_car[0]) | (t_pos > t_car[-1])).sum())
    return np.interp(t_pos, t_car, d["car"]["Speed"].to_numpy()), outside


def fig_track(data: dict, checks: dict) -> Path:
    fig, axes = plt.subplots(1, 2, figsize=(14, 6.4), layout="constrained")
    speeds = {c: speed_on_position(d) for c, d in data.items()}
    lo, hi = SPEED_RANGE_KMH
    for code, (s, _) in speeds.items():  # never let the fixed scale clip real data
        if s.min() < lo or s.max() > hi:
            raise ValueError(f"{code} speed {s.min():.0f}-{s.max():.0f} km/h outside {lo}-{hi}")
    norm = Normalize(lo, hi)  # one shared numeric scale so both maps are comparable

    for ax, (code, d) in zip(axes, data.items()):
        x, y = d["pos"]["X"].to_numpy(), d["pos"]["Y"].to_numpy()
        speed, outside = speeds[code]
        # Neutral underlay keeps the circuit shape visible where the colour is light.
        ax.plot(x, y, color="#c3c2b7", linewidth=8, solid_capstyle="round", zorder=1)
        points = np.column_stack([x, y]).reshape(-1, 1, 2)
        segments = np.concatenate([points[:-1], points[1:]], axis=1)
        lc = LineCollection(segments, cmap=SPEED_CMAPS[code], norm=norm, linewidth=5,
                            capstyle="round", zorder=2)
        lc.set_array((speed[:-1] + speed[1:]) / 2)  # colour each segment by its mean speed
        ax.add_collection(lc)
        cbar = fig.colorbar(lc, ax=ax, location="bottom", shrink=0.85, aspect=40, pad=0.02)
        cbar.set_label(f"{code} speed (km/h): lighter = slower, darker = faster", color=INK_2)
        ax.plot(x[0], y[0], marker="o", markersize=8, color=INK, zorder=3)
        ax.annotate("lap start", (x[0], y[0]), xytext=(8, 8), textcoords="offset points",
                    fontsize=8.5, color=INK_2)
        ax.set_aspect("equal")
        ax.autoscale_view()
        ax.margins(0.05)
        ax.set_title(f"{code} · {lap_time_str(d['lap'])}", color=COLOURS[code])
        ax.set_xlabel("X (FastF1 position units)", fontsize=8.5)
        ax.set_ylabel("Y (FastF1 position units)")
        checks[code] = {
            "pos_samples": len(x),
            "pos_outside_car_time": outside,
            "xy_path_length_raw": float(np.hypot(np.diff(x), np.diff(y)).sum()),
            "status_counts": d["pos"]["Status"].value_counts().to_dict(),
        }

    axes[1].set_ylabel("")
    top = header(fig, data, "Telemetry path coloured by speed")
    fig.text(0.01, 1 - 0.78 / fig.get_figheight(),
             f"Hue identifies the driver; lightness shows speed on the SAME {lo}-{hi} km/h "
             "scale for both maps.", va="top", fontsize=9.5, color=INK_2)
    top -= 0.25 / fig.get_figheight()
    bottom = footer(fig, "X/Y in FastF1 position units (scale not independently verified). "
                         "Speed linearly interpolated in time from car data onto position "
                         "timestamps.")
    fig.get_layout_engine().set(rect=(0, bottom, 1, top - bottom))
    return save(fig, "03_track_map_speed.png")


def fig_gear(data: dict) -> Path:
    fig, axes = plt.subplots(2, 1, figsize=(13, 6.5), sharex=True, sharey=True)
    for ax, (code, d) in zip(axes, data.items()):
        ax.step(d["car"]["Distance"], d["car"]["nGear"], where="post",
                color=COLOURS[code], linewidth=1.6)
        ax.set_title(code)
        ax.set_ylabel("Gear")
        ax.set_yticks(range(1, 9))
    axes[-1].set_xlabel(DIST_LABEL)
    finish(fig, data, "Gear selection (nGear)")
    return save(fig, "04_gear.png")


def fig_dashboard(data: dict) -> Path:
    fig, axes = plt.subplots(
        5, 1, figsize=(13, 13), sharex=True,
        gridspec_kw={"height_ratios": [3, 1.6, 0.8, 1.4, 1.6]},
    )
    ax_s, ax_t, ax_b, ax_g, ax_r = axes
    for code, d in data.items():
        car, colour = d["car"], COLOURS[code]
        ax_s.plot(car["Distance"], car["Speed"], color=colour, linewidth=1.5, label=code)
        ax_t.plot(car["Distance"], car["Throttle"], color=colour, linewidth=1.2)
        ax_g.step(car["Distance"], car["nGear"], where="post", color=colour, linewidth=1.2,
                  linestyle="-" if code == "VER" else "--")
        ax_r.plot(car["Distance"], car["RPM"], color=colour, linewidth=1.2)
    plot_brake_lanes(ax_b, data)

    ax_s.set_ylabel("Speed (km/h)")
    ax_s.legend(loc="lower left", ncols=2)
    ax_t.set_ylabel("Throttle (%)")
    ax_t.set_ylim(-3, 105)
    ax_b.set_ylabel("Brake\n(on/off)")
    ax_g.set_ylabel("Gear")
    ax_g.set_yticks(range(1, 9, 2))
    ax_r.set_ylabel("RPM")
    ax_r.set_xlabel(DIST_LABEL)

    finish(fig, data, "Car telemetry overview",
           EXPLORATORY + " Brake is a status flag. Gear: NOR dashed. DRS not plotted.")
    return save(fig, "05_overview_dashboard.png")


# --- Provenance -------------------------------------------------------------
def write_provenance(session, data: dict, checks: dict, figures: list[Path]) -> Path:
    lines = [
        "APEX M01.1 | figure gallery provenance",
        f"Generated (UTC): {datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S}",
        f"FastF1 version: {fastf1.__version__}",
        f"Session: {YEAR} {session.event['EventName']} / {session.name}",
        "Lap selection: pick_drivers(code).pick_fastest()",
    ]
    for code, d in data.items():
        lap, car, c = d["lap"], d["car"], checks[code]
        lines += [
            f"{code}: lap {int(lap['LapNumber'])} | {lap['LapTime'].total_seconds():.3f} s | "
            f"compound {lap['Compound']}",
            f"  car samples {len(car)} | estimated distance {car['Distance'].iloc[-1]:.1f} m | "
            f"Brake dtype {car['Brake'].dtype} | brake-on samples {int(car['Brake'].sum())}",
            f"  position samples {c['pos_samples']} | outside car time range "
            f"{c['pos_outside_car_time']} | X/Y path length {c['xy_path_length_raw']:.0f} raw units"
            f" | Status {c['status_counts']}",
        ]
    lines += [
        "Processing: no smoothing; speed interpolated onto position timestamps for figure 03 only.",
        "Figures: " + ", ".join(p.name for p in figures),
    ]
    path = OUT_DIR / "gallery_provenance.txt"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    session, data = load_laps()
    checks: dict = {}
    figures = [
        fig_speed(data),
        fig_throttle_brake(data),
        fig_track(data, checks),
        fig_gear(data),
        fig_dashboard(data),
    ]
    prov = write_provenance(session, data, checks, figures)
    print(prov.read_text(encoding="utf-8"))
    for path in figures:
        print(f"Saved: {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
