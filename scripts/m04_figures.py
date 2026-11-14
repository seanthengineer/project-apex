"""M04 figures from the saved analysis bundle (no recomputation of the analysis, no network).

Run from the repository root after m04_corner_atlas.py:
    python scripts/m04_figures.py [--battle A] [--publish]
Figures are written to outputs/generated/m04/<battle>/figures/ (scratch). Every figure is
drawn only if the pipeline consistency checks pass. --publish copies the reviewed figures and
summary tables to docs/research/m04/ (primary battle) or
docs/research/m04/supplemental/<battle>-<driverA>-<driverB>/ (any other battle), so one
comparison never overwrites another.

Colour roles
  driver identity  official team colours (apex.corners.style), contrast-checked; used for
                   heading rules, swatches, traces, markers and legends only
  speed            violet sequential (shared scale for both laps)
  throttle         amber sequential
  acceleration     plum (deceleration) - grey - olive (acceleration), derived quantity
  speed difference diverging between the two drivers' identity colours through grey
  brake            near-black (on) and grey (state changing) - binary status
  methods          D black solid, E-path purple dashed, C brown dotted, B amber dash-dot
  yellow flag      pale yellow hatch, only where a lap was exposed
"""

from __future__ import annotations

import argparse
import pickle
import textwrap
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.collections import LineCollection  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm  # noqa: E402
from matplotlib.legend_handler import HandlerTuple  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Patch, Rectangle  # noqa: E402

from apex.corners.atlas import consistency_report  # noqa: E402
from apex.corners.circuit import rotate_xy  # noqa: E402
from apex.corners.flags import exposure_summary  # noqa: E402
from apex.corners.registration import (  # noqa: E402
    METHODS,
    PRIMARY_METHOD,
    resample_on_stations,
)
from apex.corners.style import COLOUR_SOURCE, pair_style, tint  # noqa: E402
from apex.corners.telemetry import (  # noqa: E402
    G0,
    longitudinal_acceleration,
    suspect_samples,
)

ROOT = Path(__file__).resolve().parents[1]
PRIMARY_BATTLE = "A"
BATTLE_KIND = {"A": "pole position (P1 vs P2, Q3 laps)",
               "B": "Q3 advancement (last in vs first out, Q2 laps)",
               "C": "Q2 advancement (last in vs first out, Q1 laps)"}

SURFACE, INK, INK2, MUTED = "#fcfcfb", "#0b0b0b", "#52514e", "#77756f"
GRID, AXIS, CASING, NEUTRAL, PANEL = "#e1e0d9", "#c3c2b7", "#d9d8d2", "#f0efec", "#f4f3ef"
BAND = "#f1f0eb"
METHOD_STYLE = {"D": (INK, "-", 1.9), "E-path": ("#9b3fb5", (0, (5, 2)), 1.4),
                "C": ("#8c6d46", (0, (1.5, 1.5)), 1.5), "B": ("#d08c00", (0, (6, 2, 1, 2)), 1.4)}
SPEED_CMAP = LinearSegmentedColormap.from_list("speed", ["#ece9fb", "#a99def", "#6250d6",
                                                         "#2f2380"])
THR_CMAP = LinearSegmentedColormap.from_list("thr", ["#fbf4e2", "#f3d08a", "#e0a21a",
                                                     "#a86b00", "#5e3d00"])
ACC_CMAP = LinearSegmentedColormap.from_list("acc", ["#6e1f5a", "#c98bb5", NEUTRAL,
                                                     "#a9bd7a", "#4d6418"])
BRAKE, BRAKE_TRANS = "#1f1e1c", "#a8a6a0"
FLAG_FILL, FLAG_EDGE, FLAG_BOX = "#f7dc6f", "#b88a00", "#fff4c7"
DPI = 200
FS = dict(title=16.0, sub=10.5, panel=11.0, label=10.0, note=9.0, small=8.6, foot=8.3)

plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "font.family": ["Segoe UI", "DejaVu Sans"], "font.size": FS["label"], "text.color": INK,
    "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.titleweight": "bold", "axes.titlesize": FS["panel"], "axes.titlelocation": "left",
    "axes.labelsize": FS["label"], "xtick.labelsize": 9.2, "ytick.labelsize": 9.2,
    "axes.spines.top": False, "axes.spines.right": False, "grid.color": GRID,
    "grid.linewidth": 0.8, "legend.frameon": False, "legend.fontsize": FS["small"],
    "hatch.linewidth": 0.6,
})


# ------------------------------------------------------------------ helpers
def fmt_ms(ms):
    ms = int(ms)
    return f"{ms // 60000}:{(ms % 60000) // 1000:02d}.{ms % 1000:03d}"


def wrap(text, width_in, fs):
    """Wrap to a width in inches at font size fs (average glyph about 0.47 em)."""
    n = max(20, int(width_in * 72 / (fs * 0.47)))
    return textwrap.wrap(text, n)


def zlab(z, sep=" · "):
    """Operational zone label: Z<id> plus the numbered turns that name it."""
    return f"Z{z.zone_id}{sep}{z.name}"


class Frame:
    """Vertical layout in inches: header (top), body, footer (bottom)."""

    def __init__(self, H, head_in, foot_in):
        self.H, self.head_in, self.foot_in = H, head_in, foot_in

    def by(self, d):
        """Figure y fraction at d inches below the top of the body."""
        return 1 - (self.head_in + d) / self.H

    @property
    def bottom(self):
        return self.foot_in / self.H


class Ctx:
    def __init__(self, battle):
        self.battle = battle
        self.primary = battle == PRIMARY_BATTLE
        self.dir = ROOT / "outputs" / "generated" / "m04" / battle
        b = pickle.loads((self.dir / "bundle.pkl").read_bytes())
        self.__dict__.update(b)
        self.pa = b["pair"]
        self.fig_dir = self.dir / "figures"
        self.fig_dir.mkdir(exist_ok=True)
        sel = self.selected.set_index("role")
        self.sel = sel
        self.drv = {r: sel.loc[r, "driver"] for r in ("A", "B")}
        self.team = {r: sel.loc[r, "team"] for r in ("A", "B")}
        self.lapno = {r: int(sel.loc[r, "provider_lap_number"]) for r in ("A", "B")}
        self.seg = sel.loc["A", "segment"]
        self.season = int(str(sel.loc["A", "battle_id"])[:4])
        self.margin = int(sel.loc["B", "official_ms"] - sel.loc["A", "official_ms"])
        self.L = self.circuit.length
        self.grid = self.circuit.grid
        # identity colours
        self.ps = pair_style(self.team["A"], self.team["B"], self.season)
        self.col, self.light = self.ps.colour, self.ps.light
        self.mk, self.ls = self.ps.marker, self.ps.linestyle
        self.diff_cmap = LinearSegmentedColormap.from_list(
            "diff", [self.col["B"], tint(self.col["B"], 0.55), NEUTRAL,
                     tint(self.col["A"], 0.55), self.col["A"]])
        # telemetry on stations
        self.st = {r: self.pa.stations[r][PRIMARY_METHOD] for r in ("A", "B")}
        self.tel = self.pa.tel
        self.desc = self.pa.descriptors[self.pa.descriptors.method == PRIMARY_METHOD]
        self.sus = {r: suspect_samples(self.tel[r]) for r in ("A", "B")}
        self.v = {r: np.where(self.sus[r], np.nan, self.tel[r].speed_kmh) for r in ("A", "B")}
        self.v_grid = {r: resample_on_stations(self.st[r], self.v[r], self.grid)
                       for r in ("A", "B")}
        self.thr_grid = {r: resample_on_stations(
            self.st[r], np.where(self.tel[r].throttle_valid, self.tel[r].throttle_pct, np.nan),
            self.grid) for r in ("A", "B")}
        self.acc = {}
        for r in ("A", "B"):
            ok = ~self.sus[r]
            a = np.full(len(ok), np.nan)
            a[ok] = longitudinal_acceleration(self.tel[r].car_t[ok],
                                              self.tel[r].raw.speed_ms[ok])
            self.acc[r] = a
        self.acc_grid = {r: resample_on_stations(self.st[r], self.acc[r], self.grid)
                         for r in ("A", "B")}
        self.xy = self.circuit.display_xy(self.grid)
        # flag exposure (context only; never changes any analysed value)
        fe_path = self.dir / "flag_exposure.csv"
        self.flags = exposure_summary(pd.read_csv(fe_path) if fe_path.exists() else None)
        self.flag_spans = [(a, b, d.split()[0]) for d, v in self.flags["exposed"].items()
                           for a, b in v["spans_m"]]
        self.n_turns = len(self.circuit.corners)

    # ---- labels
    def name(self, r):
        return f"{self.drv[r]} lap {self.lapno[r]}"

    def lap_label(self, r):
        return (f"{self.drv[r]} ({self.team[r]}) · {self.seg} lap {self.lapno[r]} · "
                f"{fmt_ms(self.sel.loc[r, 'official_ms'])}")

    def pair_line(self):
        return (f"{self.lap_label('A')}  vs  {self.lap_label('B')}  ·  official margin "
                f"{self.margin} ms")

    @property
    def battle_tag(self):
        kind = BATTLE_KIND.get(self.battle, "")
        role = "primary development case" if self.primary else "supplemental comparison"
        return f"Battle {self.battle}" + (f" · {kind}" if kind else "") + f" · {role}"

    @property
    def zone_note(self):
        return (f"Z1–Z{len(self.zones)}: the {len(self.zones)} M04 operational analysis zones "
                "(bounded by maxima of a reference speed profile from other teams' laps); "
                f"T1–T{self.n_turns}: the circuit's numbered turns (provider markers). One zone "
                "can contain several turns.")

    # ---- conditions line / yellow-flag warning
    def conditions(self):
        """(is_warning, text) for the header."""
        ex = self.flags["exposed"]
        if not ex:
            cl = self.flags["clearance_s"]
            if not cl:
                return False, ("Flag-exposure check: no local yellow-flag interval overlapped "
                               "either lap's passage (race-control sector messages).")
            who = min(cl, key=cl.get)
            return False, ("Flag-exposure check: neither lap passed a marshal sector while it "
                           "showed a yellow flag (race-control sector messages, ±1 s margin; "
                           f"closest: {who}, {cl[who]:.1f} s clear).")
        parts = []
        for d, v in ex.items():
            secs = " and ".join(f"{s} ({f.lower()})" for s, f in v["sectors"])
            spans = ", ".join(f"{a / 1000:.2f}–{b / 1000:.2f} km" for a, b in v["spans_m"])
            parts.append(f"{d} passed marshal sector{'s' if len(v['sectors']) > 1 else ''} "
                         f"{secs} while flagged (station span ≈ {spans}, widened sector "
                         "envelope, hatched in station plots)")
        return True, ("; ".join(parts) + ". These laps were NOT run under condition-equivalent "
                      "circumstances: observed differences, especially in that section, must "
                      "not be attributed to driver performance alone. The official qualifying "
                      "result and the M03 sporting-validity assessment are unchanged.")

    # ---- figure scaffold
    def figure(self, W, body_in, title, subtitle, foot_extra=""):
        sub_lines = subtitle.split("\n")
        warn, ctext = self.conditions()
        clines = wrap(ctext, W - 2.6 if warn else W - 0.4, FS["note"])
        head_in = 0.66 + 0.2 * len(sub_lines) + (0.30 + 0.175 * len(clines) if warn else
                                                  0.32 * len(clines))
        flines = self.footer_lines(W, foot_extra)
        foot_in = 0.14 + 0.15 * len(flines)
        H = head_in + body_in + foot_in
        fig = plt.figure(figsize=(W, H))
        fig.text(0.012, 1 - 0.16 / H, title, fontsize=FS["title"], fontweight="bold", va="top")
        fig.text(0.988, 1 - 0.2 / H, self.battle_tag, fontsize=9.2, color=MUTED, va="top",
                 ha="right")
        fig.text(0.012, 1 - 0.6 / H, subtitle, fontsize=FS["sub"], color=INK2, va="top",
                 linespacing=1.35)
        y = 0.6 + 0.2 * len(sub_lines) + 0.1
        if warn:
            hbox = 0.12 + 0.175 * len(clines)
            fig.patches.append(FancyBboxPatch(
                (0.008, 1 - (y + hbox) / H), 0.984, hbox / H, transform=fig.transFigure,
                boxstyle="round,pad=0,rounding_size=0.004", fc=FLAG_BOX, ec=FLAG_EDGE,
                lw=1.1, zorder=-5))
            fig.text(0.016, 1 - (y + 0.07) / H, "⚠ YELLOW-FLAG\n   CONTEXT", fontsize=10,
                     fontweight="bold", color="#5c4500", va="top", linespacing=1.15)
            fig.text(0.016 + 2.1 / W, 1 - (y + 0.07) / H, "\n".join(clines),
                     fontsize=FS["note"], color=INK, va="top", linespacing=1.3)
        else:
            fig.text(0.012, 1 - (y + 0.02) / H, "\n".join(clines), fontsize=FS["note"],
                     color=INK2, va="top")
        fig.text(0.012, 0.006, "\n".join(flines), fontsize=FS["foot"], color=MUTED,
                 va="bottom", linespacing=1.25)
        return fig, Frame(H, head_in, foot_in)

    def footer_lines(self, W, extra=""):
        p = self.provenance
        txt = (f"Source: FastF1 {p['fastf1_version']} car and position telemetry + lap timing "
               f"(Formula 1 live-timing archive); corner and marshal-sector markers: "
               f"{p['circuit_markers']} · {self.season} {p['event']} qualifying, "
               f"{p['location']} · laps from M03 (docs/research/m03) · REAL TELEMETRY, one "
               "lap pair, development analysis, not independently validated · driver colours: "
               f"official team colours ({COLOUR_SOURCE}) · Project APEX M04")
        return wrap(txt, W - 0.3, FS["foot"]) + (wrap(extra, W - 0.3, FS["foot"])
                                                  if extra else [])

    def save(self, fig, name):
        fig.savefig(self.fig_dir / name, dpi=DPI)
        plt.close(fig)
        print("saved", self.fig_dir / name)


def heading_rule(ax, color, y=1.0, lw=3.2):
    """Team-colour rule across the top of a map panel (identity cue)."""
    ax.plot([0, 1], [y, y], transform=ax.transAxes, color=color, lw=lw,
            solid_capstyle="butt", clip_on=False)


def driver_handles(ctx, line=True, ms=6.5):
    return [Line2D([], [], color=ctx.col[r], lw=1.8 if line else 0, ls=ctx.ls[r],
                   marker=ctx.mk[r], ms=ms, label=ctx.lap_label(r)) for r in "AB"]


def corner_labels(ax, ctx, size=8.6, dist=62.0):
    rot = ctx.circuit.rotation_deg
    for _, r in ctx.circuit.corners.iterrows():
        p = rotate_xy(np.array([[r.x_m, r.y_m]]), rot)[0]
        a = np.deg2rad(r.angle_deg + rot)
        q = p + dist * np.array([np.cos(a), np.sin(a)])
        ax.text(q[0], q[1], r.label, fontsize=size, color=INK2, ha="center", va="center")


def track_casing(ax, ctx, lw=9.0):
    xy = ctx.circuit.display_xy()
    xy = np.vstack([xy, xy[:1]])
    ax.plot(xy[:, 0], xy[:, 1], color=CASING, lw=lw, solid_capstyle="round", zorder=1)


def colored_track(ax, ctx, values, cmap, norm, lw=5.0, z=3):
    pts = ctx.xy
    segs = np.stack([pts[:-1], pts[1:]], axis=1)
    lc = LineCollection(segs, cmap=cmap, norm=norm, linewidths=lw, capstyle="round", zorder=z)
    lc.set_array(0.5 * (values[:-1] + values[1:]))
    ax.add_collection(lc)
    return lc


def track_piece(ax, ctx, a, b, color, lw, z, step=2.0):
    """Draw the reference line between stations a and b (wrapping at the finish)."""
    for lo, hi in _wrap_pieces(a, b, ctx.L):
        sg = np.arange(lo, hi + step, step)
        if len(sg) < 2:
            sg = np.array([lo, hi + 0.5])
        p = ctx.circuit.display_xy(np.clip(sg, 0, ctx.L))
        ax.plot(p[:, 0], p[:, 1], color=color, lw=lw, solid_capstyle="butt", zorder=z)


def _wrap_pieces(a, b, L):
    if b <= L:
        return [(max(a, 0.0), b)]
    return [(max(a, 0.0), L), (0.0, b - L)]


def flag_on_map(ax, ctx, lw=17.0):
    for a, b, _ in ctx.flag_spans:
        track_piece(ax, ctx, a, b, FLAG_FILL, lw, 0.8)


def flag_bands(ax, ctx, label=False, x0=None, x1=None):
    for a, b, who in ctx.flag_spans:
        for lo, hi in _wrap_pieces(a, b, ctx.L):
            if x1 is not None and (hi < x0 or lo > x1):
                continue
            ax.axvspan(lo, hi, facecolor=FLAG_FILL, edgecolor=FLAG_EDGE, hatch="////",
                       alpha=0.32, lw=0, zorder=1.3)
            if label:
                a0, a1 = (lo, hi) if x1 is None else (max(lo, x0), min(hi, x1))
                width = (ctx.L if x1 is None else x1 - x0)
                if a1 - a0 > 0.3 * width or (x1 is None and a1 - a0 > 0.05 * width):
                    ax.text(0.5 * (a0 + a1), 0.985, f"{who}: yellow-flag sectors",
                            transform=ax.get_xaxis_transform(), ha="center", va="top",
                            fontsize=FS["small"], color="#5c4500", fontweight="bold",
                            zorder=7, clip_on=True)


def finish_map(ax, ctx):
    ax.set_facecolor("none")
    ax.set_aspect("equal")
    ax.axis("off")
    xy = ctx.circuit.display_xy()
    pad = 120
    ax.set_xlim(xy[:, 0].min() - pad, xy[:, 0].max() + pad)
    ax.set_ylim(xy[:, 1].min() - pad, xy[:, 1].max() + pad)
    for s, lab in ((0.0, "finish"), (ctx.circuit.lines.s1, "S1"), (ctx.circuit.lines.s2, "S2")):
        p = ctx.circuit.display_xy(np.array([s]))[0]
        q = ctx.circuit.display_xy(np.array([s + 5.0]))[0]
        n = np.array([-(q - p)[1], (q - p)[0]])
        n /= np.linalg.norm(n)
        ax.plot([p[0] - 45 * n[0], p[0] + 45 * n[0]], [p[1] - 45 * n[1], p[1] + 45 * n[1]],
                color=INK, lw=1.4, zorder=6)
        ax.text(p[0] + 85 * n[0], p[1] + 85 * n[1], lab, fontsize=8.6, color=INK, ha="center",
                va="center", zorder=6, fontweight="bold")


def brake_runs(stations, brake):
    """[(first_on, last_on, prev_off, next_off)] stations of each run of brake=True samples."""
    s, b = np.asarray(stations), np.asarray(brake)
    ok = np.isfinite(s)
    idx = np.flatnonzero(ok)
    s, b = s[idx], b[idx]
    runs, i = [], 0
    while i < len(b):
        if b[i]:
            j = i
            while j + 1 < len(b) and b[j + 1]:
                j += 1
            runs.append((s[i], s[j], s[i - 1] if i > 0 else s[i],
                         s[j + 1] if j + 1 < len(b) else s[j]))
            i = j + 1
        else:
            i += 1
    return runs


def zone_bands(ax, ctx, labels=True, y=1.0, fs=8.4, x0=None, x1=None):
    last_x, lift = -1e9, False
    for k, z in enumerate(ctx.zones):
        if x1 is not None and (z.end_m < x0 or z.start_m > x1):
            continue
        if k % 2 == 0:
            ax.axvspan(z.start_m, z.end_m, color=BAND, zorder=0, lw=0)
        if labels:
            lift = (not lift) and (z.apex_ref_m - last_x) < 0.045 * ctx.L
            ax.text(z.apex_ref_m, y + (0.06 if lift else 0.0), zlab(z, " "),
                    transform=ax.get_xaxis_transform(), fontsize=fs, ha="center",
                    va="bottom", color=INK2, fontweight="bold", clip_on=False)
            last_x = z.apex_ref_m


def timing_lines(ax, ctx, labels=False):
    for s, lab in ((ctx.circuit.lines.s1, "S1"), (ctx.circuit.lines.s2, "S2")):
        ax.axvline(s, color=INK2, lw=0.9, ls=(0, (1, 1.5)), zorder=1)
        if labels:
            ax.text(s, 0.97, f" {lab}", transform=ax.get_xaxis_transform(), fontsize=8.6,
                    color=INK2, va="top")


def km_axis(ax, x0=0, x1=None, step=500):
    x1 = x1 if x1 is not None else ax.get_xlim()[1]
    ticks = np.arange(np.ceil(x0 / step) * step, x1 + 1, step)
    ax.set_xticks(ticks)
    ax.set_xticklabels([f"{t / 1000:.1f}" for t in ticks])


def group_box(fig, x0, x1, y0, y1, label):
    fig.patches.append(FancyBboxPatch((x0, y0), x1 - x0, y1 - y0, transform=fig.transFigure,
                                      boxstyle="round,pad=0,rounding_size=0.006", fc=PANEL,
                                      ec="none", zorder=-5))
    fig.text(x0 + 0.008, y1 - 0.012, label, fontsize=9.6, fontweight="bold", color=INK2,
             va="top")


# ------------------------------------------------------------------ M04-01
def fig_speed_maps(ctx):
    W = 17.0
    fig, F = ctx.figure(
        W, 5.8,
        f"M04-01 · Full-circuit speed comparison: {ctx.drv['A']} vs {ctx.drv['B']}, "
        f"{ctx.season} {ctx.provenance['event']} {ctx.seg}",
        ctx.pair_line() + "  ·  measured Speed channel placed on ONE shared reference line "
        "(method D); maps do not show racing lines",
        "Station = arc length on a session reference line fitted to calibration laps of other "
        "teams (FastF1 X/Y appear snapped to a common model path, M02a); its length (5.96 km "
        "at Baku) is the distance along that path, shorter than the published centreline "
        "length (M04 report §3.1). Speed difference at a station depends on registration; a 1 s "
        "sampling gap at 300 km/h spans ~80 m. Straight-line speed differences may reflect "
        "2026 power-unit energy deployment, which is not observed in this data.")
    top, mh = 0.62, 3.75                 # map top (in below body top) and map height
    group_box(fig, 0.006, 0.630, F.by(5.55), F.by(0.04),
              "MEASURED SPEED · both laps on one shared km/h scale")
    group_box(fig, 0.642, 0.994, F.by(5.55), F.by(0.04),
              f"DERIVED DIFFERENCE · {ctx.drv['A']} − {ctx.drv['B']} speed at the same station")
    vmin = np.nanmin([np.nanmin(ctx.v_grid[r]) for r in "AB"])
    vmax = np.nanmax([np.nanmax(ctx.v_grid[r]) for r in "AB"])
    norm = plt.Normalize(np.floor(vmin / 10) * 10, np.ceil(vmax / 10) * 10)
    lc = None
    samp = ctx.pa.sampling.set_index("role")
    for k, r in enumerate("AB"):
        ax = fig.add_axes([0.014 + 0.308 * k, F.by(top + mh), 0.300, F.by(top) - F.by(top + mh)])
        flag_on_map(ax, ctx)
        track_casing(ax, ctx)
        lc = colored_track(ax, ctx, ctx.v_grid[r], SPEED_CMAP, norm)
        s = ctx.st[r]
        inl = np.isfinite(s) & (s >= 0) & (s <= ctx.L)
        pts = ctx.circuit.display_xy(s[inl])
        ax.scatter(pts[:, 0], pts[:, 1], s=2.2, color=INK, zorder=4, lw=0)
        corner_labels(ax, ctx)
        finish_map(ax, ctx)
        ax.set_title(ctx.lap_label(r), color=INK, loc="left", fontsize=11.5, pad=9)
        heading_rule(ax, ctx.col[r])
        d = ctx.desc[ctx.desc.role == r]
        slow = d.loc[d.min_speed_kmh.idxmin()]
        z = next(z for z in ctx.zones if z.zone_id == slow.zone_id)
        n_lap = int(samp.loc[r, "car_samples"])
        ax.text(0.0, -0.015, f"Sampled speed {np.nanmin(ctx.v[r][inl]):.0f}–"
                f"{np.nanmax(ctx.v[r][inl]):.0f} km/h · slowest sample in {zlab(z)}\n"
                f"{n_lap} car samples between the official lap start and finish",
                transform=ax.transAxes, fontsize=FS["note"], color=INK2, va="top",
                linespacing=1.35)
    cax = fig.add_axes([0.07, F.by(5.0), 0.50, 0.13 / F.H])
    cb = fig.colorbar(lc, cax=cax, orientation="horizontal")
    cb.set_label("Speed (km/h) · black dots: measured car samples (~4 Hz); colour between "
                 "samples linearly interpolated", fontsize=FS["note"], color=INK2)
    cb.outline.set_visible(False)

    ax = fig.add_axes([0.650, F.by(top + mh), 0.338, F.by(top) - F.by(top + mh)])
    dv = ctx.v_grid["A"] - ctx.v_grid["B"]
    lim = 20.0
    dn = TwoSlopeNorm(vcenter=0.0, vmin=-lim, vmax=lim)
    flag_on_map(ax, ctx)
    track_casing(ax, ctx)
    lc2 = colored_track(ax, ctx, np.clip(dv, -lim, lim), ctx.diff_cmap, dn, lw=5.5)
    corner_labels(ax, ctx)
    finish_map(ax, ctx)
    ax.set_title(f"Δv = v({ctx.drv['A']}) − v({ctx.drv['B']})", loc="left", fontsize=11.5,
                 pad=9)
    q = np.nanpercentile(np.abs(dv), [50, 90])
    ax.text(0.0, -0.015, f"Median |Δv| {q[0]:.0f} km/h, 90th percentile {q[1]:.0f} km/h\n"
            f"colour clipped at ±{lim:.0f} km/h · interpolated between samples",
            transform=ax.transAxes, fontsize=FS["note"], color=INK2, va="top",
            linespacing=1.35)
    cax = fig.add_axes([0.672, F.by(5.0), 0.296, 0.13 / F.H])
    cb = fig.colorbar(lc2, cax=cax, orientation="horizontal")
    cb.set_label("Δv (km/h)", fontsize=FS["note"], color=INK2)
    cb.outline.set_visible(False)
    cax.text(0.0, -2.2, f"◀ {ctx.drv['B']} faster", transform=cax.transAxes, ha="left",
             va="top", fontsize=FS["note"], color=INK, fontweight="bold")
    cax.text(1.0, -2.2, f"{ctx.drv['A']} faster ▶", transform=cax.transAxes, ha="right",
             va="top", fontsize=FS["note"], color=INK, fontweight="bold")
    if ctx.flag_spans:
        fig.legend(handles=[Line2D([], [], color=FLAG_FILL, lw=9,
                                   label="pale yellow halo: marshal sectors where "
                                   f"{', '.join(sorted({w for *_, w in ctx.flag_spans}))} "
                                   "passed a yellow flag")],
                   loc="lower left", bbox_to_anchor=(0.006, F.by(5.8)), fontsize=FS["small"])
    ctx.save(fig, "m04_01_speed_maps.png")


# ------------------------------------------------------------------ M04-02
def fig_brake_accel_maps(ctx):
    W = 15.0
    fig, F = ctx.figure(
        W, 12.7, "M04-02 · Braking, throttle and acceleration on the circuit",
        ctx.pair_line(),
        "Brake is a binary status channel: it shows when the brake was on, not how hard. The "
        "dark edge marks stations between consecutive brake-on samples; the grey edge marks "
        "the interval in which the state changed (last off sample → first on sample, or the "
        "reverse). Positions are registered stations (method D). Throttle is the logged "
        "pedal channel, not wheel torque. Acceleration is a derivative of a quantised ~4 Hz "
        "speed signal: short peaks are smoothed out and values are indicative only.")
    tnorm = plt.Normalize(0, 100)
    anorm = TwoSlopeNorm(vcenter=0.0, vmin=-4.0, vmax=1.5)
    lc_t = lc_a = None
    rows = ((0.05, "MEASURED · throttle pedal channel (%) along the track, with brake status as "
             "a dark edge"),
            (6.45, "DERIVED · longitudinal acceleration from the Speed channel (g)"))
    for y_lab, lab in rows:
        fig.text(0.012, F.by(y_lab), lab, fontsize=9.8, fontweight="bold", color=INK2,
                 va="top")
        fig.add_artist(Line2D([0.012, 0.988], [F.by(y_lab + 0.27)] * 2, color=AXIS, lw=0.8))
    for k, r in enumerate("AB"):
        x = 0.012 + 0.494 * k
        # throttle + brake halo
        ax = fig.add_axes([x, F.by(5.2), 0.48, F.by(0.75) - F.by(5.2)])
        flag_on_map(ax, ctx, lw=19)
        track_casing(ax, ctx, lw=7.0)
        for on0, on1, off0, off1 in brake_runs(ctx.st[r], ctx.tel[r].brake):
            track_piece(ax, ctx, off0, on0, BRAKE_TRANS, 12.5, 2)
            track_piece(ax, ctx, on1, off1, BRAKE_TRANS, 12.5, 2)
            track_piece(ax, ctx, on0, max(on1, on0 + 3.0), BRAKE, 12.5, 2.2)
        lc_t = colored_track(ax, ctx, ctx.thr_grid[r], THR_CMAP, tnorm, lw=5.0)
        corner_labels(ax, ctx, dist=78)
        finish_map(ax, ctx)
        ax.set_title(ctx.lap_label(r), loc="left", fontsize=11.5, pad=9)
        heading_rule(ax, ctx.col[r])
        th = ctx.tel[r].throttle_pct
        inl = (ctx.st[r] >= 0) & (ctx.st[r] <= ctx.L)
        full = float(np.mean(th[inl] >= 98)) * 100
        brk = float(np.mean(ctx.tel[r].brake[inl])) * 100
        ax.text(0.0, -0.01, f"Share of car samples in the lap: throttle ≥ 98 %: {full:.0f} % · "
                f"brake on: {brk:.0f} %", transform=ax.transAxes, fontsize=FS["note"],
                color=INK2, va="top")
        # acceleration
        ax = fig.add_axes([x, F.by(11.6), 0.48, F.by(7.15) - F.by(11.6)])
        flag_on_map(ax, ctx, lw=19)
        track_casing(ax, ctx, lw=7.0)
        lc_a = colored_track(ax, ctx, np.clip(ctx.acc_grid[r] / G0, -4, 1.5), ACC_CMAP, anorm,
                             lw=5.5)
        corner_labels(ax, ctx, dist=70)
        finish_map(ax, ctx)
        a = ctx.acc[r][inl] / G0
        ax.set_title(f"{ctx.lap_label(r)}", loc="left", fontsize=11.5, pad=9)
        heading_rule(ax, ctx.col[r])
        ax.text(0.0, -0.01, f"Derived range {np.nanmin(a):.1f} to {np.nanmax(a):.1f} g "
                "(1 s local regression of 1 km/h-quantised speed)", transform=ax.transAxes,
                fontsize=FS["note"], color=INK2, va="top")
    cax = fig.add_axes([0.04, F.by(5.75), 0.30, 0.12 / F.H])
    cb = fig.colorbar(lc_t, cax=cax, orientation="horizontal")
    cb.set_label("Throttle channel (%)", fontsize=FS["note"], color=INK2)
    cb.outline.set_visible(False)
    mid = THR_CMAP(0.15)
    hands = [(Line2D([], [], color=BRAKE, lw=12), Line2D([], [], color=mid, lw=4.5)),
             (Line2D([], [], color=BRAKE_TRANS, lw=12), Line2D([], [], color=mid, lw=4.5))]
    labs = ["brake ON (between consecutive brake-on samples)",
            "brake state changing (between the last sample before and the first after)"]
    if ctx.flag_spans:
        hands.append(Line2D([], [], color=FLAG_FILL, lw=12))
        labs.append("pale yellow halo: yellow-flag marshal sectors ("
                    + ", ".join(sorted({w for *_, w in ctx.flag_spans})) + ")")
    fig.legend(hands, labs, handler_map={tuple: HandlerTuple(ndivide=1)},
               loc="center left", bbox_to_anchor=(0.40, F.by(5.78)), fontsize=FS["note"],
               handlelength=3.2, ncol=1)
    cax = fig.add_axes([0.04, F.by(12.15), 0.30, 0.12 / F.H])
    cb = fig.colorbar(lc_a, cax=cax, orientation="horizontal")
    cb.set_label("Derived longitudinal acceleration (g)", fontsize=FS["note"], color=INK2)
    cb.outline.set_visible(False)
    cax.text(0.0, 1.4, "◀ deceleration (plum)", transform=cax.transAxes, fontsize=FS["note"],
             va="bottom", color=INK)
    cax.text(1.0, 1.4, "acceleration (olive) ▶", transform=cax.transAxes, ha="right",
             fontsize=FS["note"], va="bottom", color=INK)
    ctx.save(fig, "m04_02_brake_throttle_accel_maps.png")


# ------------------------------------------------------------------ M04-03
def fig_overlay(ctx):
    W = 17.0
    fig, F = ctx.figure(
        W, 11.7, "M04-03 · Full-lap telemetry overlay on a common station axis",
        ctx.pair_line() + "  ·  x: registered station (method D) on the shared reference, km "
        "from the finish line",
        "Each lap's samples are placed at their own registered station; the two laps are not "
        "sampled at the same places. Brake strips: solid = between consecutive brake-on "
        "samples, pale = state-change intervals. Shaded columns are the operational zones. "
        + ctx.zone_note)
    hs = [3.0, 1.3, 1.7, 0.75, 1.1, 1.1]
    gs = fig.add_gridspec(len(hs), 1, height_ratios=hs, left=0.06, right=0.985,
                          top=F.by(0.5), bottom=F.by(11.15), hspace=0.13)
    axs = [fig.add_subplot(gs[i]) for i in range(len(hs))]
    for ax in axs[1:]:
        ax.sharex(axs[0])
    g = ctx.grid
    ax = axs[0]
    zone_bands(ax, ctx, labels=True, y=1.01)
    flag_bands(ax, ctx, label=True)
    timing_lines(ax, ctx, labels=True)
    notes = []
    for r in "AB":
        ax.plot(g, ctx.v_grid[r], color=ctx.col[r], lw=1.5, ls=ctx.ls[r], zorder=3)
        s = ctx.st[r]
        ax.scatter(s, ctx.v[r], s=9, color=ctx.col[r], marker=ctx.mk[r], zorder=4, lw=0)
        sus = ctx.sus[r]
        if sus.any():
            ax.scatter(s[sus], ctx.tel[r].speed_kmh[sus], s=40, facecolor="none",
                       edgecolor=ctx.col[r], marker=ctx.mk[r], lw=1.2, zorder=5)
            notes.append(f"{ctx.drv[r]}: {int(sus.sum())} stale repeated samples (hollow, "
                         "excluded)")
    ax.set_ylabel("Speed (km/h)")
    ax.legend(handles=driver_handles(ctx), loc="lower left", ncol=2)
    ax.text(0.995, 0.03, "  ·  ".join(["markers: measured car samples · lines: linear "
                                       "interpolation"] + notes),
            transform=ax.transAxes, ha="right", fontsize=FS["small"], color=INK2)
    ax.grid(axis="y")

    ax = axs[1]
    zone_bands(ax, ctx, labels=False)
    flag_bands(ax, ctx)
    timing_lines(ax, ctx)
    dv = ctx.v_grid["A"] - ctx.v_grid["B"]
    ax.fill_between(g, 0, dv, where=dv >= 0, color=ctx.col["A"], alpha=0.8, lw=0)
    ax.fill_between(g, 0, dv, where=dv < 0, color=ctx.col["B"], alpha=0.8, lw=0)
    ax.axhline(0, color=AXIS, lw=0.8)
    ax.set_ylabel(f"Δv {ctx.drv['A']}−{ctx.drv['B']}\n(km/h, interp.)")
    ax.set_ylim(-40, 40)
    ax.text(0.003, 0.95, f"above 0: {ctx.drv['A']} faster", transform=ax.transAxes,
            fontsize=FS["small"], va="top", color=INK2)
    ax.text(0.003, 0.05, f"below 0: {ctx.drv['B']} faster", transform=ax.transAxes,
            fontsize=FS["small"], va="bottom", color=INK2)
    ax.grid(axis="y")

    ax = axs[2]
    zone_bands(ax, ctx, labels=False)
    flag_bands(ax, ctx)
    timing_lines(ax, ctx)
    for r in "AB":
        th = np.where(ctx.tel[r].throttle_valid, ctx.tel[r].throttle_pct, np.nan)
        o = np.argsort(ctx.st[r])
        ax.plot(ctx.st[r][o], th[o], color=ctx.col[r], lw=1.3, ls=ctx.ls[r])
    ax.set_ylabel("Throttle (%)")
    ax.set_ylim(-5, 105)
    ax.grid(axis="y")

    ax = axs[3]
    zone_bands(ax, ctx, labels=False)
    flag_bands(ax, ctx)
    for k, r in enumerate("AB"):
        y0 = 1 - k
        for on0, on1, off0, off1 in brake_runs(ctx.st[r], ctx.tel[r].brake):
            ax.add_patch(Rectangle((off0, y0 + 0.12), off1 - off0, 0.76, color=ctx.light[r],
                                   lw=0))
            ax.add_patch(Rectangle((on0, y0 + 0.12), max(on1 - on0, 3.0), 0.76,
                                   color=ctx.col[r], lw=0))
    ax.set_ylim(0, 2)
    ax.set_yticks([1.5, 0.5])
    ax.set_yticklabels([f"{ctx.drv['A']}", f"{ctx.drv['B']}"])
    ax.set_ylabel("Brake\n(on/off)")
    ax.tick_params(axis="y", length=0)

    ax = axs[4]
    zone_bands(ax, ctx, labels=False)
    flag_bands(ax, ctx)
    for r in "AB":
        o = np.argsort(ctx.st[r])
        ax.step(ctx.st[r][o], ctx.tel[r].gear[o], where="post", color=ctx.col[r], lw=1.3,
                ls=ctx.ls[r])
    ax.set_ylabel("Gear")
    ax.set_yticks(range(1, 9, 1))
    ax.set_ylim(0.5, 8.5)
    ax.grid(axis="y")

    ax = axs[5]
    zone_bands(ax, ctx, labels=False)
    flag_bands(ax, ctx)
    for r in "AB":
        S = np.vstack([ctx.pa.stations[r][m] for m in METHODS])
        spread = np.ptp(S, axis=0)
        o = np.argsort(ctx.st[r])
        ax.plot(ctx.st[r][o], spread[o], color=ctx.col[r], lw=1.2, ls=ctx.ls[r])
    ax.set_ylabel("Registration\nspread (m)")
    ax.set_xlabel("Station along the shared reference line (km)")
    ax.grid(axis="y")
    ax.text(0.995, 0.92, "max − min registered station of each sample across methods B, C, D, "
            "E-path (sensitivity indicator, not an error bound)", transform=ax.transAxes,
            ha="right", va="top", fontsize=FS["small"], color=INK2)
    for a in axs[:-1]:
        plt.setp(a.get_xticklabels(), visible=False)
    axs[0].set_xlim(-30, ctx.L + 30)
    km_axis(axs[-1], 0, ctx.L)
    ctx.save(fig, "m04_03_full_lap_overlay.png")


# ------------------------------------------------------------------ M04-04
def select_deep_dive(zones):
    """Four contrasting zones chosen ONLY from reference (calibration) properties, in order:
    heaviest braking (largest entry-to-minimum drop of the reference profile), slowest
    reference minimum, longest following straight (zone end - reference exit), and the zone
    whose reference minimum speed is the median of the remaining zones. Ties or repeats
    fall through to the next-ranked zone. Driver differences play no part."""
    usable = [z for z in zones if np.isfinite(z.exit_ref_m)]
    chosen, why = [], []

    def take(ranked, reason):
        for z in ranked:
            if z not in chosen:
                chosen.append(z)
                why.append(reason)
                return

    take(sorted(usable, key=lambda z: -(z.v_start_ref_kmh - z.v_min_ref_kmh)),
         "heaviest braking")
    take(sorted(usable, key=lambda z: z.v_min_ref_kmh), "slowest reference minimum")
    take(sorted(usable, key=lambda z: -(z.end_m - z.exit_ref_m)), "longest following straight")
    rest = [z for z in usable if z not in chosen]
    med = float(np.median([z.v_min_ref_kmh for z in rest]))
    take(sorted(rest, key=lambda z: abs(z.v_min_ref_kmh - med)), "median-speed corner")
    order = np.argsort([z.start_m for z in chosen])
    return [chosen[i] for i in order], [why[i] for i in order]


def bracket_bar(ax, lo, hi, y, color, h=0.07):
    if np.isfinite(lo) and np.isfinite(hi):
        ax.add_patch(Rectangle((lo, y - h / 2), max(hi - lo, 1.5), h,
                               transform=ax.get_xaxis_transform(), color=color, lw=0,
                               alpha=0.9))


def fig_deep_dive(ctx):
    zs, why = select_deep_dive(ctx.zones)
    n = len(zs)
    W = 19.0
    fig, F = ctx.figure(
        W, 12.6, "M04-04 · Corner deep dive: entry, braking, minimum speed, throttle "
        "recovery, exit and the following straight",
        ctx.pair_line() + "  ·  zones chosen by pre-defined reference criteria (below each "
        "title), not by where the drivers differ",
        "Phases (approach, entry, exit, straight) are common to both laps: reference entry = "
        "median deceleration onset and reference exit = median full-throttle station of "
        "calibration laps from other teams; the minimum-speed station is a cornering "
        "reference, not a surveyed apex. Station registration (method D) is unvalidated "
        "between timing lines; event brackets show sampling resolution only. " + ctx.zone_note)
    gs = fig.add_gridspec(5, n, height_ratios=[1.05, 2.3, 1.2, 0.6, 0.9], left=0.045,
                          right=0.99, top=F.by(0.62), bottom=F.by(11.75), hspace=0.13,
                          wspace=0.16)
    for j, (z, reason) in enumerate(zip(zs, why)):
        x0 = z.start_m - 20
        x1 = min(z.end_m, z.exit_ref_m + 650) + 20
        truncated = z.end_m > x1
        ax = fig.add_subplot(gs[0, j])
        xy = ctx.circuit.display_xy()
        ax.plot(*np.vstack([xy, xy[:1]]).T, color=CASING, lw=2.5)
        m = (ctx.grid >= z.start_m) & (ctx.grid <= z.end_m)
        ax.plot(ctx.xy[m, 0], ctx.xy[m, 1], color=INK, lw=3.4)
        p = ctx.circuit.display_xy(np.array([z.apex_ref_m]))[0]
        ax.scatter([p[0]], [p[1]], s=30, color=INK, zorder=5)
        ax.set_aspect("equal")
        ax.axis("off")
        ax.set_title(f"Zone {zlab(z)}" + (f"  (kinks {' '.join(z.kinks)})" if z.kinks else ""),
                     loc="left", fontsize=12.5, pad=19)
        ax.text(0, 1.015, f"Selected as: {reason}", transform=ax.transAxes, fontsize=FS["note"],
                color=INK2, va="bottom")
        ax = fig.add_subplot(gs[1, j])
        flag_bands(ax, ctx, label=True, x0=x0, x1=x1)
        for name, (a, b) in z.phases.items():
            if b > a:
                ax.axvspan(max(a, x0), min(b, x1), color={"approach": "#f6f5f1", "entry":
                           "#eceae4", "exit": "#f6f5f1", "straight": SURFACE}[name], lw=0)
                if min(b, x1) - max(a, x0) > 0.09 * (x1 - x0):
                    ax.text(0.5 * (max(a, x0) + min(b, x1)), 1.0, name, fontsize=FS["small"],
                            color=MUTED, ha="center", va="bottom",
                            transform=ax.get_xaxis_transform())
        for r in "AB":
            s = ctx.st[r]
            k = (s >= x0) & (s <= x1)
            o = np.argsort(s[k])
            vv = ctx.v[r][k][o]
            fin = np.isfinite(vv)
            ax.plot(s[k][o][fin], vv[fin], color=ctx.col[r], lw=1.5, ls=ctx.ls[r])
            ax.scatter(s[k], ctx.v[r][k], s=14, color=ctx.col[r], marker=ctx.mk[r], zorder=4,
                       lw=0)
            su = ctx.sus[r] & k
            if su.any():
                ax.scatter(s[su], ctx.tel[r].speed_kmh[su], s=36, facecolor="none",
                           edgecolor=ctx.col[r], marker=ctx.mk[r], lw=1.1, zorder=5)
                ax.text(s[su].mean(), ctx.tel[r].speed_kmh[su].mean(), "  stale repeats\n"
                        "  (excluded)", fontsize=FS["small"], color=INK2, va="top")
            d = ctx.desc[(ctx.desc.role == r) & (ctx.desc.zone_id == z.zone_id)].iloc[0]
            ax.scatter([d.min_speed_m], [d.min_speed_kmh], s=95, facecolor="none",
                       edgecolor=INK, lw=1.3, zorder=5)
            ax.annotate(f"{ctx.drv[r]} {d.min_speed_kmh:.0f}", (d.min_speed_m, d.min_speed_kmh),
                        xytext=(-10 if r == "A" else 10, -4), textcoords="offset points",
                        ha="right" if r == "A" else "left", va="top", fontsize=FS["note"],
                        color=INK, fontweight="bold")
        ax.set_xlim(x0, x1)
        ax.grid(axis="y")
        if j == 0:
            ax.set_ylabel("Speed (km/h)")
        ax2 = fig.add_subplot(gs[2, j], sharex=ax)
        for r in "AB":
            s = ctx.st[r]
            k = (s >= x0 - 30) & (s <= x1 + 30)
            o = np.argsort(s[k])
            th = np.where(ctx.tel[r].throttle_valid, ctx.tel[r].throttle_pct, np.nan)[k][o]
            ax2.plot(s[k][o], th, color=ctx.col[r], lw=1.3, ls=ctx.ls[r], marker=ctx.mk[r],
                     ms=2.8)
        ax2.set_ylim(-5, 108)
        ax2.grid(axis="y")
        if j == 0:
            ax2.set_ylabel("Throttle (%)")
        ax3 = fig.add_subplot(gs[3, j], sharex=ax)
        rows = [("brake_on", "final brake on"), ("pickup", "throttle pickup"),
                ("full_throttle", "full throttle")]
        for i, (ev, lab) in enumerate(rows):
            for k2, r in enumerate("AB"):
                d = ctx.desc[(ctx.desc.role == r) & (ctx.desc.zone_id == z.zone_id)].iloc[0]
                y = 1 - (i + 0.32 + 0.36 * k2) / len(rows)
                bracket_bar(ax3, d[f"{ev}_lo_m"], d[f"{ev}_hi_m"], y, ctx.col[r], h=0.11)
            if j == 0:
                ax3.text(-0.01, 1 - (i + 0.5) / len(rows), lab, transform=ax3.transAxes,
                         ha="right", va="center", fontsize=FS["small"], color=INK2)
        ax3.set_yticks([])
        ax3.spines["left"].set_visible(False)
        ax4 = fig.add_subplot(gs[4, j], sharex=ax)
        for r in "AB":
            s = ctx.st[r]
            k = (s >= x0 - 60) & (s <= x1 + 60)
            o = np.argsort(s[k])
            ax4.step(s[k][o], ctx.tel[r].gear[k][o], where="post", color=ctx.col[r], lw=1.3,
                     ls=ctx.ls[r])
        ax4.set_ylim(0.5, 8.5)
        ax4.set_yticks([2, 4, 6, 8])
        ax4.grid(axis="y")
        if j == 0:
            ax4.set_ylabel("Gear")
        ax4.set_xlabel("Station (m)" + ("  ·  straight continues to "
                                        f"{z.end_m:.0f} m" if truncated else ""))
        for a in (ax, ax2, ax3):
            plt.setp(a.get_xticklabels(), visible=False)
        ax.set_xlim(x0, x1)
    fig.legend(handles=driver_handles(ctx)
               + [Line2D([], [], ls="", marker="o", ms=10, mfc="none", mec=INK,
                         label="lowest sampled speed (km/h)"),
                  Patch(color=MUTED, label="event bracket: last sample before → first after "
                        "(the transition happened somewhere inside)")],
               loc="lower left", bbox_to_anchor=(0.04, F.by(12.55)), ncol=4,
               fontsize=FS["note"])
    ctx.save(fig, "m04_04_corner_deep_dive.png")
    return zs, why


# ------------------------------------------------------------------ M04-05
def fig_summary(ctx):
    zs = ctx.zones
    comp = ctx.pa.event_comparison
    sep = {(r.event, r.zone_id): bool(r.all_methods_disjoint) for r in comp.itertuples()}
    mins = ctx.desc.pivot_table(index="zone_id", columns="role", values="min_speed_kmh")
    n_min = int((np.abs(mins["A"] - mins["B"]) >= 3).sum())
    n_bf = sum(sep.get((e, z.zone_id), False) for z in zs for e in ("brake_on", "full_throttle"))
    n_all, n_cmp = int(comp.all_methods_disjoint.sum()), len(comp)
    W = 17.0
    fig, F = ctx.figure(
        W, 8.6, f"M04-05 · Corner behaviour summary across all {len(zs)} operational zones",
        ctx.pair_line() + "  ·  observed and derived descriptors with sampling brackets",
        "Station descriptors are relative to the zone's common reference entry (median "
        "calibration deceleration onset) or exit (median full-throttle station); positive = "
        "later along the track. Minimum speed: 1 km/h quantisation, the sampled value can "
        "exceed the true minimum (parabola estimate shown); differences under 3 km/h are not "
        "marked as resolved. In multi-turn zones 'final brake on' is the last brake "
        "application before the zone minimum, measured from the zone's entry. Interpolated "
        "speeds depend on registration. No ranking or cause is implied. " + ctx.zone_note)
    key = (f"Main message: lowest sampled speeds differ by ≥ 3 km/h in {n_min} of {len(zs)} "
           f"zones, but at ~4 Hz the braking and throttle event positions rarely separate: "
           f"final brake on and full throttle are resolved under all four registration methods "
           f"in {n_bf} of {2 * len(zs)} comparisons ({n_all} of {n_cmp} event comparisons "
           "overall). Filled markers and bold differences are resolved; hollow markers are "
           "within sampling resolution.")
    fig.patches.append(FancyBboxPatch((0.008, F.by(0.62)), 0.984, 0.52 / F.H,
                                      transform=fig.transFigure, fc=PANEL, ec="none",
                                      boxstyle="round,pad=0,rounding_size=0.005", zorder=-5))
    fig.text(0.016, F.by(0.13), "\n".join(wrap(key, W - 0.6, 10.2)), fontsize=10.2,
             color=INK, va="top", linespacing=1.3)
    panels = [("min_speed", "Lowest sampled speed\n(km/h)"),
              ("brake_on", "Final brake on\n(m from zone ref. entry)"),
              ("full_throttle", "Full throttle\n(m from zone ref. exit)"),
              ("exit_ref_speed", "Speed at zone ref. exit\n(km/h, interpolated)"),
              ("end_speed", "Speed at zone end\n(km/h, interpolated)")]
    gs = fig.add_gridspec(1, len(panels), left=0.085, right=0.99, top=F.by(1.45),
                          bottom=F.by(7.8), wspace=0.12)
    ys = np.arange(len(zs))[::-1]
    for j, (key_, title) in enumerate(panels):
        ax = fig.add_subplot(gs[0, j])
        for yi, z in zip(ys, zs):
            ax.axhspan(yi - 0.5, yi + 0.5, color=BAND if yi % 2 else SURFACE, lw=0)
            vals, res_any = {}, False
            for r in "AB":
                d = ctx.desc[(ctx.desc.role == r) & (ctx.desc.zone_id == z.zone_id)].iloc[0]
                off = 0.15 if r == "A" else -0.15
                if key_ == "min_speed":
                    v, lo, hi = d.min_speed_kmh, d.min_speed_parabola_kmh, d.min_speed_kmh
                    resolved = abs(mins.loc[z.zone_id, "A"] - mins.loc[z.zone_id, "B"]) >= 3
                elif key_ in ("brake_on", "full_throttle"):
                    ref = z.entry_ref_m if key_ == "brake_on" else z.exit_ref_m
                    v, lo, hi = (d[f"{key_}_m"] - ref, d[f"{key_}_lo_m"] - ref,
                                 d[f"{key_}_hi_m"] - ref)
                    resolved = sep.get((key_, z.zone_id), False)
                else:
                    v = d[f"{key_}_kmh"]
                    lo = hi = v
                    resolved = False
                vals[r] = v
                res_any |= bool(resolved)
                if not np.isfinite(v):
                    continue
                ax.plot([lo, hi], [yi + off] * 2, color=ctx.col[r], lw=2.8,
                        solid_capstyle="butt", alpha=0.5)
                ax.scatter([v], [yi + off], s=46, marker=ctx.mk[r],
                           color=ctx.col[r] if resolved else SURFACE, edgecolor=ctx.col[r],
                           lw=1.5, zorder=4)
            if all(np.isfinite(vals.get(r, np.nan)) for r in "AB"):
                ax.text(1.0, yi, f"{vals['A'] - vals['B']:+.0f}",
                        transform=ax.get_yaxis_transform(), fontsize=9.6 if res_any else 8.8,
                        color=INK if res_any else MUTED, ha="right", va="center",
                        fontweight="bold" if res_any else "normal")
        ax.set_ylim(-0.6, len(zs) - 0.4)
        lo_x, hi_x = ax.get_xlim()
        ax.set_xlim(lo_x, hi_x + 0.22 * (hi_x - lo_x))
        ax.set_yticks(ys)
        ax.set_yticklabels([zlab(z) for z in zs] if j == 0 else [], fontsize=9.6)
        ax.tick_params(axis="y", length=0)
        ax.set_title(title, fontsize=10.2, loc="left")
        ax.grid(axis="x")
        if key_ in ("brake_on", "full_throttle"):
            ax.axvline(0, color=AXIS, lw=0.9)
        ax.text(1.0, 1.003, f"Δ {ctx.drv['A']}−{ctx.drv['B']}", transform=ax.transAxes,
                fontsize=FS["small"], color=MUTED, ha="right", va="bottom")
    fig.legend(handles=driver_handles(ctx, line=False, ms=7.5)
               + [Line2D([], [], ls="", marker="o", ms=7.5, mfc=SURFACE, mec=INK2,
                         label="hollow: not resolved (brackets overlap under at least one "
                               "method, or < 3 km/h)"),
                  Line2D([], [], color=INK2, lw=2.8, alpha=0.5,
                         label="bar: sampling bracket (min speed: parabola estimate → sample)")],
               loc="lower left", bbox_to_anchor=(0.08, F.by(8.55)), ncol=4,
               fontsize=FS["note"])
    ctx.save(fig, "m04_05_corner_summary.png")


# ------------------------------------------------------------------ M04-06
def slow_corner_numbers(ctx, v_max_kmh=110.0):
    """Station spread (m) and its time equivalent (ms) for samples slower than v_max_kmh."""
    sp, dt = [], []
    for r in "AB":
        S = np.vstack([ctx.pa.stations[r][m] for m in METHODS])
        spread = np.ptp(S, axis=0)
        v = ctx.tel[r].raw.speed_ms
        k = (ctx.tel[r].speed_kmh < v_max_kmh) & np.isfinite(spread)
        sp.append(spread[k])
        dt.append(1e3 * spread[k] / np.maximum(v[k], 1.0))
    sp, dt = np.concatenate(sp), np.concatenate(dt)
    return np.percentile(sp, [50, 90]), np.percentile(dt, [50, 90])


def fig_timing(ctx, heldout):
    pa = ctx.pa
    o = pa.official.set_index("segment")
    zsum = pa.zone_delta_summary
    zl = pa.zone_delta_long
    sd = float(zsum.indicative_sd_ms.iloc[0])
    n_ind = int((zsum.status == "indicative").sum())
    cumv = [0, int(o.loc["S1", "cumulative_delta_ms"]), int(o.loc["S2", "cumulative_delta_ms"]),
            int(o.loc["S3", "cumulative_delta_ms"])]
    sp_q, dt_q = slow_corner_numbers(ctx)
    W = 17.0
    fig, F = ctx.figure(
        W, 15.45, f"M04-06 · Timing and measurement limits: the official {ctx.margin} ms "
        "versus model-dependent local estimates",
        ctx.pair_line() + "  ·  ΔT = T_" + ctx.drv["A"] + " − T_" + ctx.drv["B"]
        + " (negative: " + ctx.drv["A"] + " ahead)",
        "Methods: B speed-integrated distance rescaled to the reference length; C projected "
        "positions smoothed in time; D C plus a clock correction through the official lines "
        "(primary); E-path Method E with path term (lam_c 1e7). Calibration: alignment-"
        "eligible laps of other teams. The held-out check (C) tests accuracy only at withheld "
        "timing lines; it says nothing about corners. " + ctx.zone_note)
    key = (f"Main message: the lap gap ({cumv[-1]:+d} ms) and its official sector split are "
           f"exact (A). Everything between the timing lines is model-dependent: "
           f"{len(zsum) - n_ind} of {len(zsum)} zone allocations are unresolved and "
           f"{n_ind} indicative (E), because the station of a sample is uncertain by metres "
           "and at 90 km/h each metre is worth 40 ms of passing time (F).")
    fig.patches.append(FancyBboxPatch((0.008, F.by(0.6)), 0.984, 0.5 / F.H,
                                      transform=fig.transFigure, fc=PANEL, ec="none",
                                      boxstyle="round,pad=0,rounding_size=0.005", zorder=-5))
    fig.text(0.016, F.by(0.13), "\n".join(wrap(key, W - 0.6, 10.4)), fontsize=10.4,
             color=INK, va="top", linespacing=1.3)
    gs = fig.add_gridspec(4, 3, height_ratios=[1.0, 1.55, 0.75, 1.2], width_ratios=[1, 1, 1.05],
                          left=0.06, right=0.975, top=F.by(1.25), bottom=F.by(14.75),
                          hspace=0.52, wspace=0.24)
    # A: official sectors (waterfall)
    ax = fig.add_subplot(gs[0, 0])
    cum, ends = 0, [0]
    for i, sgm in enumerate(("S1", "S2", "S3")):
        d = int(o.loc[sgm, "delta_ms"])
        ax.bar(i, d, bottom=cum, color=ctx.col["A"] if d < 0 else ctx.col["B"], width=0.55)
        cum += d
        ends.append(cum)
    ax.bar(3, cum, color=INK, width=0.55)
    lo, hi = min(ends + [cum]), max(ends + [cum])
    span = max(hi - lo, 50)
    pad = 0.04 * span
    cum = 0
    for i, sgm in enumerate(("S1", "S2", "S3", "lap")):
        d = int(o.loc[sgm, "delta_ms"]) if sgm != "lap" else cumv[-1]
        base = cum if sgm != "lap" else 0
        end = base + d
        ax.text(i, end - pad if d < 0 else end + pad, f"{d:+d} ms", ha="center",
                va="top" if d < 0 else "bottom", fontsize=9.4,
                fontweight="bold" if sgm == "lap" else "normal")
        if sgm != "lap":
            cum += d
    ax.set_xticks(np.arange(4))
    ax.set_xticklabels(["Sector 1", "Sector 2", "Sector 3", "Lap"])
    ax.set_ylim(lo - 0.25 * span, hi + 0.25 * span)
    ax.axhline(0, color=AXIS, lw=0.8)
    ax.set_ylabel("ΔT (ms)")
    ax.set_title("A · Official sector differences (exact)\nbar colour: driver ahead in that "
                 "sector", fontsize=10.4)
    ax.grid(axis="y")
    # B: checkpoint errors by method
    ax = fig.add_subplot(gs[0, 1])
    ck = pa.checkpoints
    for m in METHODS:
        g = ck[ck.method == m].set_index("checkpoint").reindex(["S1", "S2", "finish"])
        c, ls, lw = METHOD_STYLE[m]
        ax.plot([0, 1, 2], g.error_ms, color=c, ls=ls, lw=lw, marker="o", ms=5, label=m)
    ax.axhline(0, color=AXIS, lw=0.8)
    ax.set_xticks([0, 1, 2])
    ax.set_xticklabels(["S1 line", "S2 line", "Finish"])
    ax.set_xlim(-0.2, 2.9)
    ax.set_ylabel("Model − official (ms)")
    ax.set_title("B · Registration error at the official lines\nD and E-path are anchored "
                 "there (≈ 0 by construction, not a test)", fontsize=10.4)
    ax.legend(fontsize=FS["small"], ncol=1, loc="center right")
    ax.grid(axis="y")
    # C: held-out
    ax = fig.add_subplot(gs[0, 2])
    suz = {"B": (71.6, 65.2, 78.5), "C": (42.8, 35.9, 49.8), "D": (33.5, 28.6, 38.2),
           "E-path": (39.7, 32.9, 45.3)}
    ys = np.arange(len(METHODS))[::-1]
    xmax = max(v[2] for v in suz.values())
    for y, m in zip(ys, METHODS):
        s, lo_, hi_ = suz[m]
        ax.plot([lo_, hi_], [y + 0.15] * 2, color=MUTED, lw=2.4)
        ax.scatter([s], [y + 0.15], color=MUTED, s=26, zorder=3)
        ax.text(hi_ + 2, y + 0.15, f"{s:.0f}", fontsize=8.6, va="center", color=MUTED)
        if heldout is not None and m in heldout.index:
            h = heldout.loc[m]
            xmax = max(xmax, h.sd_hi)
            ax.plot([h.sd_lo, h.sd_hi], [y - 0.15] * 2, color=INK, lw=2.4)
            ax.scatter([h.sd_ms], [y - 0.15], color=INK, s=26, zorder=3)
            ax.text(h.sd_hi + 2, y - 0.15, f"{h.sd_ms:.0f}", fontsize=8.6, va="center")
    ax.set_yticks(ys)
    ax.set_yticklabels(METHODS)
    ax.set_ylim(-0.6, len(METHODS) - 0.4)
    ax.set_xlim(0, xmax * 1.15 + 5)
    ax.set_xlabel("SD of error at a WITHHELD timing line (ms, 95 % driver-cluster CI)")
    ax.set_title("C · Single-lap timing error, leave-one-team-out\n(session-level check, same "
                 "for every lap pair)", fontsize=10.4)
    ax.legend(handles=[Line2D([], [], color=MUTED, marker="o", lw=2.4,
                              label="Suzuka 2025 (M02b)"),
                       Line2D([], [], color=INK, marker="o", lw=2.4,
                              label="Baku 2026 (M04 check)" if heldout is not None
                              else "Baku: not run")], fontsize=FS["small"], loc="upper left",
              bbox_to_anchor=(0.0, -0.26), ncol=2)
    ax.grid(axis="x")

    # D: delta curves
    ax = fig.add_subplot(gs[1, :])
    g = pa.curves["grid"]
    zone_bands(ax, ctx, labels=True, y=1.01)
    flag_bands(ax, ctx)
    sd_pt = np.sqrt(2) * 1e3 * ctx.provenance["sigma_eps_s"]
    dD = 1e3 * pa.curves[PRIMARY_METHOD]
    ax.fill_between(g, dD - 2 * sd_pt, dD + 2 * sd_pt, color="#e6e5df", lw=0,
                    label=f"D ± 2 × {sd_pt:.0f} ms (indicative √2·σε; not validated between "
                          "lines)")
    allc = np.concatenate([1e3 * pa.curves[m] for m in METHODS] + [dD - 2 * sd_pt,
                                                                     dD + 2 * sd_pt])
    for m in METHODS:
        c, ls, lw = METHOD_STYLE[m]
        ax.plot(g, 1e3 * pa.curves[m], color=c, ls=ls, lw=lw, label=f"method {m}")
    stn = [0.0, ctx.circuit.lines.s1, ctx.circuit.lines.s2, ctx.L]
    ax.scatter(stn, cumv, marker="D", s=62, color=INK, zorder=6,
               label="official cumulative gap (exact)")
    lo, hi = np.nanmin(allc), np.nanmax(allc)
    span = hi - lo
    ax.set_ylim(lo - 0.1 * span, hi + 0.1 * span)
    for s_, c_ in zip(stn[1:], cumv[1:]):
        above = np.interp(s_, g, dD) < 0.5 * (lo + hi)
        ax.annotate(f"{c_:+d} ms", (s_, c_), xytext=(-8, 12 if above else -14),
                    textcoords="offset points", fontsize=9.4, fontweight="bold", ha="right",
                    va="bottom" if above else "top",
                    bbox=dict(boxstyle="round,pad=0.15", fc=SURFACE, ec="none", alpha=0.85))
    timing_lines(ax, ctx, labels=False)
    steps = pd.read_csv(ctx.dir / "delta_step_indicators.csv")
    st60 = steps[(steps.method == PRIMARY_METHOD) & (steps.window_m == 60)].iloc[0]
    xs = st60.at_station_m + 30
    y0 = float(np.interp(xs, g, dD))
    up = y0 < 0.5 * (lo + hi)
    ax.annotate(f"D changes by {st60.largest_change_ms:.0f} ms within 60 m",
                (xs, y0), xytext=(0, 34 if up else -34), textcoords="offset points",
                ha="center", va="bottom" if up else "top", fontsize=FS["note"],
                arrowprops=dict(arrowstyle="-", color=INK2, lw=0.8),
                bbox=dict(boxstyle="round,pad=0.25", fc=SURFACE, ec=AXIS, lw=0.6))
    ax.set_xlim(-20, ctx.L + 20)
    km_axis(ax, 0, ctx.L)
    plt.setp(ax.get_xticklabels(), visible=False)
    ax.set_ylabel("Cumulative ΔT (ms)")
    ax.set_title("D · Cumulative time difference along the lap: four registration methods",
                 fontsize=10.4, pad=36)
    ax.legend(fontsize=FS["small"], ncol=6, loc="upper left", bbox_to_anchor=(0.0, -0.015))
    ax.grid(axis="y")

    # F: time equivalent of station uncertainty
    axf = fig.add_subplot(gs[2, :], sharex=ax)
    zone_bands(axf, ctx, labels=False)
    flag_bands(axf, ctx)
    vref = ctx.circuit.profile_kmh / 3.6
    for dsig, ls in ((2.0, ":"), (5.0, "--")):
        axf.plot(ctx.grid, 1e3 * dsig / vref, color=INK2, ls=ls, lw=1.1,
                 label=f"{dsig:.0f} m / v_ref")
    for r in "AB":
        S = np.vstack([ctx.pa.stations[r][m] for m in METHODS])
        spread = np.ptp(S, axis=0)
        v = np.maximum(ctx.tel[r].raw.speed_ms, 1.0)
        s = ctx.st[r]
        oo = np.argsort(s)
        axf.plot(s[oo], (1e3 * spread / v)[oo], color=ctx.col[r], lw=1.2, ls=ctx.ls[r],
                 label=f"{ctx.drv[r]}: method spread / v")
    axf.set_yscale("log")
    axf.set_ylim(10, 2000)
    axf.set_yticks([10, 30, 100, 300, 1000])
    axf.set_yticklabels(["10", "30", "100", "300", "1000"])
    axf.set_ylabel("Time shift (ms)")
    axf.set_xlabel("Station along the shared reference line (km)")
    axf.set_title("F · Why corners are hard: a station error δσ moves a passing time by δσ / v",
                  fontsize=10.4)
    axf.legend(fontsize=FS["small"], ncol=4, loc="lower right", bbox_to_anchor=(1.0, 1.0))
    axf.grid(axis="y", which="major")
    km_axis(axf, 0, ctx.L)

    # E: zone allocation
    ax = fig.add_subplot(gs[3, :2])
    for i, r in enumerate(zsum.itertuples()):
        ax.add_patch(Rectangle((i - 0.36, -2 * sd), 0.72, 4 * sd, color="#ecebe5", lw=0))
        ax.plot([i, i], [r.min_delta_ms, r.max_delta_ms], color=INK2, lw=1.2)
        for m in METHODS:
            v = zl[(zl.zone_id == r.zone_id) & (zl.method == m)].delta_ms.iloc[0]
            c, ls, lw = METHOD_STYLE[m]
            ax.scatter([i], [v], s=44 if m == PRIMARY_METHOD else 64, color=c, zorder=4,
                       marker="o" if m == PRIMARY_METHOD else "_", linewidths=1.9)
        ind = r.status == "indicative"
        ax.text(i, 0.975, "indicative" if ind else "unresolved", ha="center", va="top",
                transform=ax.get_xaxis_transform(), fontsize=8.6,
                color=INK if ind else MUTED, fontweight="bold" if ind else "normal")
    ax.axhline(0, color=AXIS, lw=0.8)
    zmap = {z.zone_id: z for z in ctx.zones}
    ax.set_xticks(np.arange(len(zsum)))
    ax.set_xticklabels([zlab(zmap[i], "\n") for i in zsum.zone_id], fontsize=9)
    ax.set_ylabel("Zone ΔT (ms)")
    lo = min(zsum.min_delta_ms.min(), -2 * sd)
    hi = max(zsum.max_delta_ms.max(), 2 * sd)
    span = hi - lo
    ax.set_ylim(lo - 0.08 * span, hi + 0.22 * span)
    ax.set_title(f"E · Per-zone ΔT allocation (model-dependent) · grey band ± 2σε = "
                 f"± {sd:.0f} ms", fontsize=10.4)
    ax.grid(axis="y")
    ax.legend(handles=[Line2D([], [], ls="", marker="o" if m == PRIMARY_METHOD else "_",
                              ms=8, mew=1.9, color=METHOD_STYLE[m][0], label=m)
                       for m in METHODS], fontsize=FS["small"], ncol=4, loc="lower right",
              bbox_to_anchor=(1.0, 1.0))
    # G: reading guide
    ax = fig.add_subplot(gs[3, 2])
    ax.axis("off")
    bullets = [
        f"Exact: the lap gap ({cumv[-1]:+d} ms) and its split by the official sectors (A).",
        "Model-dependent: everything between the S1, S2 and finish lines. The four "
        f"registration methods differ by up to {zsum.method_spread_ms.max():.0f} ms in a "
        "single zone (E).",
        f"Below 110 km/h the four methods place the same sample {sp_q[0]:.0f}–{sp_q[1]:.0f} m "
        f"apart (median–p90): {dt_q[0] / 1e3:.2f}–{dt_q[1] / 1e3:.2f} s of passing time for "
        "one lap (F). Errors shared by both laps partly cancel in ΔT, so zone allocations "
        f"differ less (E), but steps like the {st60.largest_change_ms:.0f} ms one in D remain; "
        "M02b found 100–200 ms steps at Suzuka.",
        f"Indicative uncertainty per zone 2σε = {sd:.0f} ms (σε = "
        f"{1e3 * ctx.provenance['sigma_eps_s']:.0f} ms: "
        + ("Baku held-out SD of method D, panel C" if "Baku" in
           ctx.provenance["sigma_eps_source"] else "M02b Suzuka") + "). A zone is "
        "'indicative' only if all methods agree in sign and exceed twice that; this is not "
        "validation (no ground truth between timing lines).",
        "At Baku the Suzuka ranking of methods does not replicate: D is not better than C "
        "or E-path at withheld lines (C).",
    ]
    txt = "How to read this figure\n\n" + "\n".join(
        "\n".join(textwrap.wrap("• " + b, 66, subsequent_indent="   ")) for b in bullets)
    ax.text(0.0, 1.0, txt, fontsize=9.2, va="top", color=INK, transform=ax.transAxes,
            linespacing=1.35)
    ctx.save(fig, "m04_06_timing_limits.png")


# ------------------------------------------------------------------ M04-07 (atlas)
def fig_atlas(ctx):
    zs = ctx.zones
    ncol = 5
    nrow = int(np.ceil(len(zs) / ncol))
    W = 18.0
    body = 4.75 * nrow + 0.75
    fig, F = ctx.figure(
        W, body, f"M04-07 · Corner atlas: speed and braking through all {len(zs)} operational "
        "zones",
        ctx.pair_line() + "  ·  zones in lap order; speed (top) and brake status (strips) on "
        "registered stations (method D)",
        "Brake strips: solid = between consecutive brake-on samples, pale = state-change "
        "intervals; upper strip " + ctx.drv["A"] + ", lower strip " + ctx.drv["B"] + ". Long "
        "zones are cut 400 m after the reference exit. " + ctx.zone_note)
    gs = fig.add_gridspec(nrow * 3 - 1, ncol, height_ratios=([4, 0.6, 1.05] * nrow)[:-1],
                          left=0.04, right=0.99, top=F.by(0.4), bottom=F.by(body - 0.75),
                          hspace=0.12, wspace=0.18)
    for i, z in enumerate(zs):
        r0, c0 = 3 * (i // ncol), i % ncol
        ax = fig.add_subplot(gs[r0, c0])
        x0, x1 = z.start_m - 15, (min(z.end_m, z.exit_ref_m + 400)
                                  if np.isfinite(z.exit_ref_m) else z.end_m) + 15
        flag_bands(ax, ctx, label=True, x0=x0, x1=x1)
        for r in "AB":
            s = ctx.st[r]
            k = (s >= x0) & (s <= x1)
            o = np.argsort(s[k])
            vv = ctx.v[r][k][o]
            fin = np.isfinite(vv)
            ax.plot(s[k][o][fin], vv[fin], color=ctx.col[r], lw=1.4, ls=ctx.ls[r],
                    marker=ctx.mk[r], ms=3.0)
            su = ctx.sus[r][k][o]
            if su.any():
                ax.scatter(s[k][o][su], ctx.tel[r].speed_kmh[k][o][su], s=30,
                           facecolor="none", edgecolor=ctx.col[r], marker=ctx.mk[r], lw=1.1,
                           zorder=5)
        ax.axvline(z.apex_ref_m, color=AXIS, lw=0.9, ls=":")
        ax.set_xlim(x0, x1)
        ax.set_title(f"Zone {zlab(z)}" + (f"  (kinks {' '.join(z.kinks)})" if z.kinks else ""),
                     fontsize=11)
        ax.grid(axis="y")
        plt.setp(ax.get_xticklabels(), visible=False)
        if c0 == 0:
            ax.set_ylabel("Speed (km/h)")
        ab = fig.add_subplot(gs[r0 + 1, c0], sharex=ax)
        for k2, r in enumerate("AB"):
            y0 = 1 - k2
            for on0, on1, off0, off1 in brake_runs(ctx.st[r], ctx.tel[r].brake):
                if off1 < x0 or off0 > x1:
                    continue
                ab.add_patch(Rectangle((off0, y0 + 0.15), off1 - off0, 0.7,
                                       color=ctx.light[r], lw=0))
                ab.add_patch(Rectangle((on0, y0 + 0.15), max(on1 - on0, 2.0), 0.7,
                                       color=ctx.col[r], lw=0))
        ab.set_ylim(0, 2)
        ab.set_yticks([1.5, 0.5] if c0 == 0 else [])
        if c0 == 0:
            ab.set_yticklabels([ctx.drv["A"], ctx.drv["B"]], fontsize=8.4)
            ab.tick_params(axis="y", length=0)
        ab.spines["left"].set_visible(False)
        ab.set_xlabel("station (m)", fontsize=9)
        if np.isfinite(z.exit_ref_m) and z.end_m > x1:
            ab.text(1.0, -1.05, f"→ straight continues to {z.end_m:.0f} m",
                    transform=ab.transAxes, fontsize=FS["small"], color=MUTED, ha="right")
    fig.legend(handles=driver_handles(ctx)
               + [Line2D([], [], color=AXIS, ls=":", lw=1.2,
                         label="reference minimum-speed station")],
               loc="lower left", bbox_to_anchor=(0.04, F.by(body - 0.05)), ncol=3,
               fontsize=FS["note"])
    ctx.save(fig, "m04_07_corner_atlas.png")


PUBLISH_TABLES = [
    "zones.csv", "corner_markers.csv", "descriptors_primary.csv", "descriptor_sensitivity.csv",
    "event_comparison.csv", "official_sectors.csv", "checkpoints.csv", "zone_deltas.csv",
    "zone_delta_summary.csv", "delta_step_indicators.csv", "flag_exposure.csv", "sampling.csv",
    "calibration_summary.csv", "zone_definition_sensitivity.csv", "threshold_sensitivity.csv",
    "selected_laps.csv", "data_quality_summary.csv", "consistency_report.csv",
    "deep_dive_selection.csv", "provenance.json"]
HELDOUT_TABLES = ["baku_heldout_summary.csv", "baku_heldout_paired.csv",
                  "baku_heldout_summary.txt"]


def chapter_dir(battle: str, drivers: dict) -> Path:
    """Publication folder: the primary battle owns the chapter root; every other battle gets
    its own supplemental folder, so regenerating one comparison never overwrites another."""
    chap = ROOT / "docs" / "research" / "m04"
    if battle == PRIMARY_BATTLE:
        return chap
    return chap / "supplemental" / f"{battle.lower()}-{drivers['A'].lower()}-{drivers['B'].lower()}"


def publish(ctx):
    """Copy reviewed figures and summary tables (no per-sample telemetry) to the chapter."""
    import shutil

    dest = chapter_dir(ctx.battle, ctx.drv)
    (dest / "figures").mkdir(parents=True, exist_ok=True)
    (dest / "results").mkdir(parents=True, exist_ok=True)
    for f in sorted(ctx.fig_dir.glob("m04_*.png")):
        shutil.copy2(f, dest / "figures" / f.name)
    for f in PUBLISH_TABLES:
        shutil.copy2(ctx.dir / f, dest / "results" / f)
    if ctx.primary:      # session-level check, published once with the primary chapter
        ho = ROOT / "outputs" / "generated" / "m04" / "timing_check"
        for f in HELDOUT_TABLES:
            if (ho / f).exists():
                shutil.copy2(ho / f, dest / "results" / f)
    print("published ->", dest)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--battle", default=PRIMARY_BATTLE)
    ap.add_argument("--publish", action="store_true",
                    help="copy figures and summary tables to the battle's chapter folder")
    ap.add_argument("--only", nargs="*", default=None,
                    help="figure numbers to draw (e.g. 01 06); default all")
    args = ap.parse_args()
    ctx = Ctx(args.battle)
    rep = consistency_report(ctx.pa, ctx.zones, ctx.L)
    rep.to_csv(ctx.dir / "consistency_report.csv", index=False)
    if not rep.passed.all():
        raise SystemExit("consistency checks failed:\n" + rep[~rep.passed].to_string())
    ho_path = ROOT / "outputs" / "generated" / "m04" / "timing_check" / "baku_heldout_summary.csv"
    heldout = pd.read_csv(ho_path).set_index("method") if ho_path.exists() else None
    print(f"identity colours: A {ctx.col['A']} B {ctx.col['B']} | dE {ctx.ps.de_normal:.1f}, "
          f"min CVD dE {ctx.ps.de_cvd_min:.1f}, fallback {ctx.ps.fallback}")
    want = (lambda k: True) if not args.only else (lambda k: k in args.only)
    if want("01"):
        fig_speed_maps(ctx)
    if want("02"):
        fig_brake_accel_maps(ctx)
    if want("03"):
        fig_overlay(ctx)
    if want("04"):
        zs, why = fig_deep_dive(ctx)
        pd.DataFrame({"zone": [z.name for z in zs], "criterion": why}).to_csv(
            ctx.dir / "deep_dive_selection.csv", index=False)
    if want("05"):
        fig_summary(ctx)
    if want("06"):
        fig_timing(ctx, heldout)
    if want("07"):
        fig_atlas(ctx)
    if args.publish:
        if args.only:
            raise SystemExit("--publish requires the full figure set (omit --only)")
        publish(ctx)


if __name__ == "__main__":
    main()
