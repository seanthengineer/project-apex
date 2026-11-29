"""Figure set of one M07 battle (matplotlib, PNG). No FastF1 imports; nothing is recomputed
here that the analysis tables do not already hold, except display resampling.

Figures (file names m07_<battle>_<nn>_<name>.png):
  01 circuit speed maps       both laps' measured speed on the shared reference, and the
                              speed difference at shared stations (A minus B)
  02 lap overlay              speed, speed difference, throttle, brake and gear against
                              station, zones and official timing lines
  03 corner atlas (pages)     every zone: speed, throttle and brake with reference phases,
                              minimum-speed samples and braking brackets
  04 corner phase summary     entry, minimum and exit speed differences with the range over
                              registration methods and the single-lap verdicts
  05 event locations          braking onset, minimum-speed location and full throttle,
                              A minus B in metres, per method, with the bracket rule
  06 following straights      speed difference from the reference exit to +200 m
  07 timing                   exact official sector gaps and the model gap curves (unresolved)
  08 data quality             sampling, removed samples, registration spread, profile support
Display rules: lines are broken wherever samples were removed or two samples are more than
0.6 s apart, so no figure bridges unobserved data. Driver identity uses the official team
colours from the session's live-timing TeamColour field; measurement scales keep their own
colours (speed violet, difference diverging between the two drivers through grey).
"""

from __future__ import annotations

import textwrap
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.collections import LineCollection  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, Normalize, TwoSlopeNorm  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

from apex.comparison.analysis import (  # noqa: E402
    DOWNSTREAM_MARGIN_M,
    SPEED_RESOLUTION_KMH,
    speed_on,
)
from apex.corners.gaps import removed_between  # noqa: E402
from apex.corners.registration import (  # noqa: E402
    DEFAULT_CONFIG,
    METHODS,
    PRIMARY_METHOD,
    resample_on_stations,
    station_spread,
)
from apex.corners.style import SURFACE, pair_style, tint  # noqa: E402
from apex.corners.telemetry import suspect_samples  # noqa: E402
from apex.qualifying.classification import format_ms  # noqa: E402

INK, INK2, MUTED, GRID = "#1d1d1f", "#46464b", "#77777c", "#e4e4e0"
NEUTRAL, BAND, BRAKE = "#d4d4d0", "#f1f0eb", "#26262a"
# context (amendment A1): reported on every figure, never a limitation by itself
CONTEXT_CODES = ("red_flag_context", "red_flag_interrupted_attempt", "yellow_flag_regions",
                 "wet_conditions", "tyre_compounds_differ")
FLAG = "#a86f00"            # hatching and labels for zones affected by a flagged marshal sector


def context_lines(reasons, width: int = 190) -> list[str]:
    """Header lines stating every context note of a battle (red flags, yellow-flag regions,
    weather and compounds). A yellow flag stopped being a limitation under amendment A1, so
    without these lines it would vanish from the figures; nothing is suppressed."""
    notes = [r for r in reasons if r.code in CONTEXT_CODES]
    if not notes:
        return []
    text = "Context (reported, not a limitation): " + " | ".join(r.message for r in notes)
    return textwrap.wrap(text, width)
SPEED_CMAP = LinearSegmentedColormap.from_list(
    "speed", ["#ecebfa", "#b3a9ef", "#7462dc", "#4330b0", "#22155f"])
METHOD_STYLE = {"D": (INK, "-", 1.7), "E-path": ("#9b3fb5", (0, (5, 2)), 1.2),
                "C": ("#8a5a2b", (0, (1, 1.6)), 1.3), "B": ("#c48a00", (0, (6, 2, 1, 2)), 1.1)}
DPI = 150
W = 13.0
MAX_DT = 0.6
plt.rcParams.update({"font.family": "DejaVu Sans", "axes.edgecolor": "#b9b9b4",
                     "axes.linewidth": 0.8, "axes.labelcolor": INK2, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.titleweight": "bold", "axes.titlesize": 10.5,
                     "axes.titlelocation": "left", "font.size": 9.5,
                     "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
                     "savefig.facecolor": SURFACE})


# ------------------------------------------------------------------ context
class Ctx:
    def __init__(self, res, ba, ctx):
        self.res, self.ba, self.pa = res, ba, ba.pair
        self.info = ctx["info"]
        self.year = ctx["req"].year
        self.legacy = ctx["req"].legacy_m04
        self.dir = Path(res.output_dir) / "figures"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.drv = {r: res.drivers[r]["driver"] for r in ("A", "B")}
        self.team = {r: res.drivers[r]["team"] for r in ("A", "B")}
        self.lap = {r: res.drivers[r]["lap_number"] for r in ("A", "B")}
        cols = ctx["colours"]
        official = ({r: cols[self.team[r]] for r in ("A", "B")}
                    if all(self.team[r] in cols for r in ("A", "B")) else None)
        self.colour_source = ("official team colours from this session's live-timing "
                              "TeamColour field" if official else
                              "registered team colours (apex.corners.style)")
        self.ps = pair_style(self.team["A"], self.team["B"], self.year, official=official)
        self.col, self.ls, self.mk = self.ps.colour, self.ps.linestyle, self.ps.marker
        self.diff_cmap = LinearSegmentedColormap.from_list(
            "diff", [self.col["B"], tint(self.col["B"], 0.5), NEUTRAL,
                     tint(self.col["A"], 0.5), self.col["A"]])
        c = ba.circuit
        self.L, self.grid = c.length, c.grid
        self.zones = ba.zones
        self.tel = self.pa.tel
        self.st = {r: self.pa.stations[r][PRIMARY_METHOD] for r in ("A", "B")}
        self.rem = {r: (removed_between(self.tel[r]) if not self.legacy else
                        np.zeros(max(len(self.tel[r].car_t) - 1, 0), bool)) for r in "AB"}
        self.v = {r: np.where(suspect_samples(self.tel[r]), np.nan, self.tel[r].speed_kmh)
                  for r in "AB"}
        # display resampling never bridges removed data or a feed gap above the 0.6 s cadence
        # limit (Codex cycle 2, finding 6), the same support rule as the station-read tables
        hole = {r: self.rem[r] | (np.diff(self.tel[r].car_t) > MAX_DT) for r in "AB"}
        self.vg = {r: resample_on_stations(self.st[r], self.v[r], self.grid, max_gap_m=60.0,
                                           removed_after=hole[r]) for r in "AB"}
        self.xy = c.display_xy(self.grid)
        self.status = res.status
        self.limits = [x for x in res.reasons if x.severity == "limited"]
        self.context = context_lines(res.reasons)
        regions = ctx.get("flag_regions")
        self.flag_zones = ({} if regions is None or not len(regions) else
                           {int(z): "; ".join(sorted({f"{g.driver}: MS{g.sector} {g.flag}"
                                                      for g in grp.itertuples()}))
                            for z, grp in regions.groupby("zone_id")})

    def name(self, r):
        return f"{self.drv[r]} lap {self.lap[r]}"

    def pair_line(self):
        d = self.res.drivers
        return (f"{self.drv['A']} ({self.team['A']}), {self.res.segment} lap {self.lap['A']}, "
                f"{format_ms(d['A']['official_ms'])}   vs   {self.drv['B']} ({self.team['B']}), "
                f"lap {self.lap['B']}, {format_ms(d['B']['official_ms'])}   ·   official "
                f"margin {self.res.official.get('margin_ms')} ms")

    def blocks(self, r):
        """Index blocks of time-contiguous retained samples (no removed data, dt <= 0.6 s)."""
        t = self.tel[r].car_t
        cut = np.flatnonzero(self.rem[r] | (np.diff(t) > MAX_DT)) + 1
        return [b for b in np.split(np.arange(len(t)), cut) if b.size]

    # ---- scaffold
    def figure(self, body_h, title, subtitle, foot=""):
        sub = textwrap.wrap(subtitle, 175)
        lim = ("Status: " + self.status.upper() + (": " + "; ".join(
            f"{x.code}" for x in self.limits) if self.limits else ""))
        foot_txt = textwrap.wrap(
            f"Source: FastF1 {self.info.get('fastf1', '')} car and position telemetry and "
            f"official timing (Formula 1 live-timing archive), {self.year} "
            f"{self.info['event']} qualifying, {self.info['location']}. REAL TELEMETRY, one "
            "lap per driver, development analysis, not independently validated. A = higher-"
            f"ranked driver in {self.res.segment}; differences are A minus B. Driver colours: "
            f"{self.colour_source}. Project APEX M07." + (" " + foot if foot else ""), 190)
        head = 0.55 + 0.19 * len(sub) + 0.22 + 0.16 * len(self.context)
        footh = 0.12 + 0.15 * len(foot_txt)
        H = head + body_h + footh
        fig = plt.figure(figsize=(W, H))
        fig.text(0.012, 1 - 0.12 / H, title, fontsize=15, fontweight="bold", color=INK,
                 va="top")
        fig.text(0.988, 1 - 0.14 / H, f"Battle {self.res.battle} · {self.res.title}",
                 fontsize=9.2, color=MUTED, va="top", ha="right")
        fig.text(0.012, 1 - 0.5 / H, "\n".join(sub), fontsize=10, color=INK2, va="top",
                 linespacing=1.35)
        fig.text(0.012, 1 - (0.52 + 0.19 * len(sub)) / H, lim, fontsize=8.6,
                 color="#8a5a00" if self.limits else "#2e6b3a", va="top")
        if self.context:
            fig.text(0.012, 1 - (0.52 + 0.19 * len(sub) + 0.2) / H, "\n".join(self.context),
                     fontsize=8.0, color=FLAG, va="top", linespacing=1.3)
        fig.text(0.012, 0.006, "\n".join(foot_txt), fontsize=7.9, color=MUTED, va="bottom",
                 linespacing=1.25)
        top = 1 - head / H
        bottom = footh / H + 0.035
        return fig, top, bottom

    def save(self, fig, name):
        p = self.dir / f"m07_{self.res.battle}_{name}.png"
        fig.savefig(p, dpi=DPI)
        plt.close(fig)
        return p

    def driver_handles(self):
        return [Line2D([], [], color=self.col[r], ls=self.ls[r], marker=self.mk[r], ms=5,
                       lw=1.8, label=self.name(r)) for r in "AB"]


def _zone_bands(ax, c, ymin=0, ymax=1, labels=True, x0=None, x1=None, km=True):
    f = 1e-3 if km else 1.0
    for z in c.zones:
        if x0 is not None and (z.end_m < x0 or z.start_m > x1):
            continue
        if z.zone_id % 2 == 0:
            ax.axvspan(z.start_m * f, z.end_m * f, color=BAND, zorder=0, lw=0)
        flagged = z.zone_id in c.flag_zones
        if flagged:             # a flagged marshal sector overlaps this zone: not like-for-like
            ax.axvspan(z.start_m * f, z.end_m * f, facecolor="none", edgecolor=FLAG,
                       hatch="////", lw=0, alpha=0.45, zorder=0.5)
        if labels:
            ax.text((z.start_m + z.end_m) / 2 * f, 1.0,
                    f"Z{z.zone_id}" + (" flag" if flagged else ""),
                    transform=ax.get_xaxis_transform(), ha="center", va="bottom",
                    fontsize=7.6, color=FLAG if flagged else MUTED)


def _timing_lines(ax, c, km=True):
    f = 1e-3 if km else 1.0
    for s, lab in ((c.ba.circuit.lines.s1, "S1"), (c.ba.circuit.lines.s2, "S2")):
        ax.axvline(s * f, color="#9a9a96", lw=0.9, ls=(0, (3, 2)), zorder=1)


def _clean_ax(ax, grid_y=True):
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    if grid_y:
        ax.grid(axis="y", color=GRID, lw=0.6)
    ax.set_axisbelow(True)


# ------------------------------------------------------------------ 01 maps
def _track(ax, c, values, cmap, norm, lw=4.6):
    pts = c.xy
    segs = np.stack([pts[:-1], pts[1:]], axis=1)
    val = 0.5 * (values[:-1] + values[1:])
    ok = np.isfinite(val)
    ax.add_collection(LineCollection(segs, colors="#c9c9c4", linewidths=lw + 3.2, zorder=1,
                                     capstyle="round"))
    ax.add_collection(LineCollection(segs[~ok], colors="#ffffff", linewidths=lw * 0.6,
                                     zorder=2))
    lc = LineCollection(segs[ok], cmap=cmap, norm=norm, linewidths=lw, zorder=3,
                        capstyle="round")
    lc.set_array(val[ok])
    ax.add_collection(lc)
    ax.set_aspect("equal")
    pad = 0.06 * np.ptp(pts, axis=0).max()
    ax.set_xlim(pts[:, 0].min() - pad, pts[:, 0].max() + pad)
    ax.set_ylim(pts[:, 1].min() - pad, pts[:, 1].max() + pad)
    ax.axis("off")
    return lc


def _flag_marks(ax, c):
    """Outline, under the track, the zones a flagged marshal sector overlaps (amendment A1)."""
    for zid in c.flag_zones:
        z = next((z for z in c.zones if z.zone_id == zid), None)
        if z is None:
            continue
        sel = (c.grid >= z.start_m) & (c.grid <= z.end_m)
        pts = c.xy[sel]
        if len(pts) < 2:
            continue
        ax.plot(pts[:, 0], pts[:, 1], color=FLAG, lw=11, alpha=0.35, solid_capstyle="round",
                zorder=0.5)
        # turn labels sit outside the track (_corner_labels); flag labels go inside
        mid = pts[len(pts) // 2]
        d = c.xy.mean(axis=0) - mid
        q = mid + d / (np.hypot(*d) + 1e-9) * 0.06 * np.ptp(c.xy, axis=0).max()
        ax.text(q[0], q[1], f"Z{zid} flag", fontsize=7.4, color=FLAG, ha="center",
                va="center", zorder=7)


def _corner_labels(ax, c, every=1):
    cm = c.ba.circuit.corners
    if not len(cm) or "station_m" not in cm:
        return
    pts = c.xy
    ctr = pts.mean(axis=0)
    span = np.ptp(pts, axis=0).max()
    placed = [c.ba.circuit.display_xy(np.array([0.0]))[0]]     # keep clear of start/finish
    for i, r in enumerate(cm.itertuples()):
        if i % every:
            continue
        p = c.ba.circuit.display_xy(np.array([r.station_m]))[0]
        d = p - ctr
        d = d / (np.hypot(*d) + 1e-9)
        q = p + d * 0.045 * span
        if any(np.hypot(*(q - x)) < 0.03 * span for x in placed):
            continue                    # tight complexes: label only the first turn shown
        placed.append(q)
        ax.text(q[0], q[1], r.label, fontsize=7.2, color=INK2, ha="center", va="center",
                zorder=6)


def _finish(ax, c):
    p = c.ba.circuit.display_xy(np.array([0.0, 8.0]))
    ax.plot(*p[0], marker="s", color=INK, ms=5, zorder=7)
    ax.annotate("start / finish", p[0], xytext=(4, -11), textcoords="offset points",
                fontsize=7.4, color=INK)


def fig_maps(c: Ctx):
    span = np.ptp(c.xy, axis=0)
    aspect = float(span[0] / max(span[1], 1.0))
    body = min(5.6, max(2.6, 0.31 * W / aspect * 1.12 + 0.9))
    fig, top, bottom = c.figure(
        body, "Circuit speed maps",
        f"{c.pair_line()}. Measured speed of each lap placed on the shared circuit reference "
        "(method D registration), and the speed difference where both laps have supported "
        "samples. White gaps: no supported sample (removed or unobserved data are never "
        "bridged).",
        "The reference line is a shared track reference built from other teams' laps, not "
        "a measured racing line; the speed difference at a shared station is registration-"
        "dependent.")
    lo = np.nanmin([np.nanmin(c.vg[r]) for r in "AB"])
    hi = np.nanmax([np.nanmax(c.vg[r]) for r in "AB"])
    norm = Normalize(lo, hi)
    dv = c.vg["A"] - c.vg["B"]
    m = max(5.0, float(np.nanpercentile(np.abs(dv), 98)))
    dnorm = TwoSlopeNorm(0.0, -m, m)
    axs = [fig.add_axes([0.01 + 0.33 * i, bottom + 0.09, 0.31, top - bottom - 0.13])
           for i in range(3)]
    for ax, r in zip(axs[:2], "AB"):
        lc = _track(ax, c, c.vg[r], SPEED_CMAP, norm)
        _flag_marks(ax, c)
        _corner_labels(ax, c)
        _finish(ax, c)
        ax.set_title(f"{c.name(r)} · measured speed", color=c.col[r], loc="left")
    cb = fig.add_axes([0.06, bottom + 0.025, 0.55, 0.018])
    fig.colorbar(lc, cax=cb, orientation="horizontal").set_label("speed (km/h), shared scale",
                                                                  fontsize=8.6)
    lc2 = _track(axs[2], c, dv, c.diff_cmap, dnorm)
    _flag_marks(axs[2], c)
    _corner_labels(axs[2], c)
    _finish(axs[2], c)
    axs[2].set_title(f"Speed difference {c.drv['A']} minus {c.drv['B']}", loc="left")
    cb2 = fig.add_axes([0.70, bottom + 0.025, 0.27, 0.018])
    fig.colorbar(lc2, cax=cb2, orientation="horizontal").set_label(
        f"km/h (+: {c.drv['A']} faster at that station; −: {c.drv['B']} faster)", fontsize=8.6)
    return c.save(fig, "01_circuit_speed_maps")


# ------------------------------------------------------------------ 02 overlay
def _plot_blocks(ax, c, r, x, y, *, km=True, **kw):
    f = 1e-3 if km else 1.0
    first = True
    for b in c.blocks(r):
        xx, yy = x[b], y[b]
        ok = np.isfinite(xx) & np.isfinite(yy)
        ax.plot(xx[ok] * f, yy[ok], color=c.col[r], ls=c.ls[r],
                label=c.name(r) if first else None, **kw)
        first = False


def _brake_strip(ax, c, r, x, y0, h, km=True, x0=None, x1=None):
    f = 1e-3 if km else 1.0
    br = np.asarray(c.tel[r].brake, bool)
    for b in c.blocks(r):
        for i, j in zip(b[:-1], b[1:]):
            if br[i] and np.isfinite(x[i]) and np.isfinite(x[j]):
                ax.add_patch(plt.Rectangle((x[i] * f, y0), (x[j] - x[i]) * f, h, color=BRAKE,
                                           lw=0, zorder=3))
    ax.add_patch(plt.Rectangle((0, y0), 1, h, transform=ax.get_yaxis_transform(),
                               color=tint(c.col[r], 0.8), lw=0, zorder=1))


def fig_overlay(c: Ctx):
    fig, top, bottom = c.figure(
        8.6, "Full-lap overlay",
        f"{c.pair_line()}. Measured channels against station (method D). Speed, throttle and "
        "gear are measured car-feed values; the speed difference is read at shared stations "
        "and is registration-dependent. Brake is an on/off status, not pressure.",
        "Shaded bands: data-defined corner zones Z1, Z2, ... (bounded by maxima of other teams' "
        "median speed profile). Dashed lines: official S1 and S2 timing lines. Ticks under the "
        "speed panel: removed unreliable samples (never bridged). Large speed differences in "
        "braking zones mostly show where each driver brakes and how the two laps are aligned "
        "there, not a sustained speed advantage.")
    gs = fig.add_gridspec(5, 1, left=0.06, right=0.985, top=top - 0.03, bottom=bottom + 0.02,
                          height_ratios=[3.2, 1.6, 1.6, 0.9, 1.3], hspace=0.12)
    ax = [fig.add_subplot(gs[i]) for i in range(5)]
    for a in ax[1:]:
        a.sharex(ax[0])
    for r in "AB":
        _plot_blocks(ax[0], c, r, c.st[r], c.v[r], lw=1.3)
        th = np.where(c.tel[r].throttle_valid, c.tel[r].throttle_pct, np.nan)
        _plot_blocks(ax[2], c, r, c.st[r], th, lw=1.1)
        _plot_blocks(ax[4], c, r, c.st[r], c.tel[r].gear.astype(float), lw=1.1,
                     drawstyle="steps-post")
        raw = c.ba.raw[r]
        mask = c.ba.masks[r]
        if mask.any():
            from apex.corners.registration import stations_at
            s_rm = stations_at(c.pa.tracks[r][PRIMARY_METHOD], raw.car_t[mask] + DEFAULT_CONFIG.lag)
            ax[0].plot(s_rm * 1e-3, np.full(s_rm.shape, 0.02), "|", color=c.col[r], ms=7,
                       transform=ax[0].get_xaxis_transform(), clip_on=False)
    dv = c.vg["A"] - c.vg["B"]
    ax[1].axhspan(-SPEED_RESOLUTION_KMH, SPEED_RESOLUTION_KMH, color=GRID, lw=0)
    ax[1].fill_between(c.grid * 1e-3, 0, dv, where=dv >= 0, color=tint(c.col["A"], 0.35),
                       lw=0, interpolate=True)
    ax[1].fill_between(c.grid * 1e-3, 0, dv, where=dv < 0, color=tint(c.col["B"], 0.35),
                       lw=0, interpolate=True)
    ax[1].plot(c.grid * 1e-3, dv, color=INK2, lw=0.7)
    _brake_strip(ax[3], c, "A", c.st["A"], 0.55, 0.38)
    _brake_strip(ax[3], c, "B", c.st["B"], 0.07, 0.38)
    ax[3].set_ylim(0, 1)
    ax[3].set_yticks([0.26, 0.74], [c.drv["B"], c.drv["A"]])
    for a in ax:
        _zone_bands(a, c, labels=a is ax[0])
        _timing_lines(a, c)
        _clean_ax(a, grid_y=a is not ax[3])
    for a in ax[:-1]:
        plt.setp(a.get_xticklabels(), visible=False)
    ax[0].set_ylabel("speed (km/h)")
    ax[1].set_ylabel(f"Δ speed\n{c.drv['A']}−{c.drv['B']}")
    ax[2].set_ylabel("throttle (%)")
    ax[2].set_ylim(-5, 105)
    ax[3].set_ylabel("brake")
    ax[4].set_ylabel("gear")
    ax[4].set_xlabel("station along the reference lap (km; finish line = 0)")
    ax[0].set_xlim(0, c.L * 1e-3)
    ax[0].legend(handles=c.driver_handles(), loc="lower left", frameon=False, ncol=2,
                 fontsize=8.6)
    return c.save(fig, "02_lap_overlay")


# ------------------------------------------------------------------ 03 atlas pages
def fig_atlas(c: Ctx, per_page: int = 6):
    out = []
    D = c.pa.descriptors
    D = D[D.method == PRIMARY_METHOD].set_index(["role", "zone_id"])
    pages = [c.zones[i:i + per_page] for i in range(0, len(c.zones), per_page)]
    for pi, zs in enumerate(pages, start=1):
        rows = int(np.ceil(len(zs) / 3))
        fig, top, bottom = c.figure(
            3.45 * rows, f"Corner atlas ({pi} of {len(pages)}): zones Z{zs[0].zone_id} to "
                         f"Z{zs[-1].zone_id}",
            f"{c.pair_line()}. Each panel is one data-defined zone: measured speed (top), "
            "throttle and brake status (bottom) against station. Grey lines: reference entry "
            "(median deceleration onset of other teams' laps), minimum-speed station and exit "
            "(median full-throttle station). Markers: each lap's lowest sampled speed. Bars: "
            "brake-on brackets between samples.",
            "Minimum-speed locations are speed-profile minima, not surveyed apexes. Stations are "
            "registration-dependent (method D shown).")
        gs = fig.add_gridspec(rows * 2, 3, left=0.05, right=0.99, top=top - 0.035,
                              bottom=bottom + 0.01, height_ratios=[2.6, 1.0] * rows,
                              hspace=0.55, wspace=0.16)
        for k, z in enumerate(zs):
            i, j = divmod(k, 3)
            a1 = fig.add_subplot(gs[2 * i, j])
            a2 = fig.add_subplot(gs[2 * i + 1, j], sharex=a1)
            for r in "AB":
                st = c.st[r]
                sel = (st >= z.start_m - 20) & (st <= z.end_m + 20)
                for b in c.blocks(r):
                    bb = b[sel[b]]
                    if bb.size:
                        a1.plot(st[bb], c.v[r][bb], color=c.col[r], ls=c.ls[r], lw=1.3)
                        th = np.where(c.tel[r].throttle_valid, c.tel[r].throttle_pct, np.nan)
                        a2.plot(st[bb], th[bb], color=c.col[r], ls=c.ls[r], lw=1.0)
                if (r, z.zone_id) in D.index:
                    d = D.loc[(r, z.zone_id)]
                    if np.isfinite(d.get("min_speed_m", np.nan)):
                        a1.plot(d["min_speed_m"], d["min_speed_kmh"], marker=c.mk[r], ms=6,
                                mfc=c.col[r], mec="white", zorder=5)
                    lo, hi = d.get("brake_on_lo_m", np.nan), d.get("brake_on_hi_m", np.nan)
                    y = 107 if r == "A" else 113
                    if np.isfinite(lo) and np.isfinite(hi):
                        a2.plot([lo, hi], [y, y], color=c.col[r], lw=3.2, solid_capstyle="butt")
                br = np.asarray(c.tel[r].brake, bool)
                for b in c.blocks(r):
                    for p, q in zip(b[:-1], b[1:]):
                        if br[p] and sel[p] and np.isfinite(st[p]) and np.isfinite(st[q]):
                            a2.fill_between([st[p], st[q]], -8 if r == "A" else -17,
                                            -1 if r == "A" else -10, color=c.col[r],
                                            alpha=0.85, lw=0)
            for x in (z.entry_ref_m, z.apex_ref_m, z.exit_ref_m):
                if np.isfinite(x):
                    for a in (a1, a2):
                        a.axvline(x, color="#a5a5a0", lw=0.8, ls=(0, (2, 2)), zorder=0)
            a1.set_xlim(z.start_m, z.end_m)
            a2.set_ylim(-20, 118)
            a2.set_yticks([0, 50, 100])
            a1.set_title(f"{zlabel(z)} · ref. minimum {z.v_min_ref_kmh:.0f} km/h",
                         fontsize=9.4)
            if z.zone_id in c.flag_zones:       # not like-for-like: say so in the panel
                a1.text(0.0, 1.17, "flagged: " + c.flag_zones[z.zone_id],
                        transform=a1.transAxes, fontsize=7.4, color=FLAG, va="bottom")
                _zone_bands(a1, c, labels=False, x0=z.start_m, x1=z.end_m, km=False)
            _clean_ax(a1)
            _clean_ax(a2)
            plt.setp(a1.get_xticklabels(), visible=False)
            if j == 0:
                a1.set_ylabel("speed (km/h)")
                a2.set_ylabel("thr. % / brake")
            a2.set_xlabel("station (m)", fontsize=8.4)
        fig.legend(handles=c.driver_handles() + [Patch(color=INK2, label="brake on (strip)")],
                   loc="upper right", bbox_to_anchor=(0.99, top + 0.03), ncol=3,
                   frameon=False, fontsize=8.4)
        out.append(c.save(fig, f"03_corner_atlas_p{pi}"))
    return out


# ------------------------------------------------------------------ 04 / 05 summaries
def zlabel(z) -> str:
    """'Z3 · T8-T12', or 'Z3' alone when no corner markers name the zone."""
    name = (z.name or "").strip()
    return f"Z{z.zone_id}" + (f" · {name}" if name and name != f"Z{z.zone_id}" else "")


SHORT = {"A higher": "{A} higher", "B higher": "{B} higher", "A later": "{A} later",
         "A earlier": "{A} earlier", "within resolution": "within res.",
         "method-dependent": "method-dep.", "unresolved": "unresolved",
         "unsupported": "unsupported"}


VERDICT_ON = {"A higher", "B higher", "A later", "A earlier"}


def _range_plot(ax, c, sub, ylab, resolution=None):
    zid = sub.zone_id.to_numpy()
    y = np.arange(len(sub))[::-1]
    ax.axvline(0, color=INK2, lw=0.8)
    for yy, r in zip(y, sub.itertuples()):
        if resolution is not None:
            res = getattr(r, "resolution", np.nan)
            res = resolution if not np.isfinite(res) else res
            ax.add_patch(plt.Rectangle((-res, yy - 0.35), 2 * res, 0.7, color=GRID, lw=0,
                                       zorder=0))
        lo, hi = r.delta_min, r.delta_max
        if np.isfinite(lo) and np.isfinite(hi):
            ax.plot([lo, hi], [yy, yy], color="#9a9a96", lw=2.4, solid_capstyle="round")
        d = r.delta
        if np.isfinite(d):
            filled = r.verdict in VERDICT_ON
            col = c.col["A"] if d > 0 else c.col["B"]
            ax.plot(d, yy, "o", ms=6.5, mfc=col if filled else "white", mec=col, mew=1.5)
        ax.text(1.02, yy, SHORT.get(r.verdict, r.verdict).format(A=c.drv["A"], B=c.drv["B"]),
                transform=ax.get_yaxis_transform(), fontsize=7.4,
                color=INK2 if r.verdict in VERDICT_ON else MUTED, va="center")
    ax.set_yticks(y, [f"Z{z}" for z in zid])
    ax.set_ylim(-0.6, len(sub) - 0.4)
    ax.set_xlabel(ylab)
    _clean_ax(ax, grid_y=False)
    ax.grid(axis="x", color=GRID, lw=0.6)


def fig_phase_summary(c: Ctx):
    cl = c.ba.corner_long
    qs = [("entry", "approach speed at reference entry", "Entry: speed at reference entry"),
          ("cornering", "minimum sampled speed", "Cornering: lowest sampled speed"),
          ("exit", "speed at reference exit", "Exit: speed at reference exit")]
    fig, top, bottom = c.figure(
        0.32 * len(c.zones) + 1.3, "Entry, minimum and exit speed by corner",
        f"{c.pair_line()}. Dots: difference {c.drv['A']} minus {c.drv['B']} (method D); grey "
        "bar: range over the four registration methods; grey band: that row's resolution (2 km/h, plus "
        "both laps' between-sample indicators for the minimum). A filled dot clears the single-"
        "lap rule (every method supported, same sign, beyond the resolution).",
        "One lap per driver: a difference here is an observation about these two laps, not a "
        "repeatable trait. Station-read speeds (entry, exit) depend on registration; the lowest "
        "sampled speed is a measured sample value.")
    w = 0.235
    for k, (ph, q, title) in enumerate(qs):
        ax = fig.add_axes([0.045 + k * 0.33, bottom + 0.06, w, top - bottom - 0.12])
        sub = cl[(cl.phase == ph) & (cl.quantity == q)].sort_values("zone_id")
        _range_plot(ax, c, sub, "km/h (A minus B)", resolution=SPEED_RESOLUTION_KMH)
        ax.set_title(title, fontsize=10)
    return c.save(fig, "04_corner_phase_summary")


def fig_events(c: Ctx):
    cl = c.ba.corner_long
    qs = [("braking onset (brake on)", "Braking onset"),
          ("minimum-speed location", "Minimum-speed location"),
          ("full throttle", "Full throttle")]
    fig, top, bottom = c.figure(
        0.32 * len(c.zones) + 1.3, "Where events happen: braking, minimum speed, full throttle",
        f"{c.pair_line()}. Dots: station difference {c.drv['A']} minus {c.drv['B']} in metres "
        f"(method D; + means {c.drv['A']}'s event is later along the lap); grey bar: range over "
        "the four registration methods. A filled dot means the two event brackets (between car "
        "samples) are disjoint under every method in the same direction (M04 rule).",
        "Event locations are brackets between samples about 0.25 s apart, placed by a "
        "registration model; 'unresolved' means the brackets overlap under some method.")
    for k, (q, title) in enumerate(qs):
        ax = fig.add_axes([0.045 + k * 0.33, bottom + 0.06, 0.235, top - bottom - 0.12])
        sub = cl[cl.quantity == q].sort_values("zone_id")
        _range_plot(ax, c, sub, "metres (A minus B)")
        ax.set_title(title, fontsize=10)
    return c.save(fig, "05_event_locations")


# ------------------------------------------------------------------ 06 downstream
def fig_downstream(c: Ctx):
    pr = c.ba.downstream_profiles
    if not len(pr):
        return None
    zs = [z for z in c.zones if z.zone_id in set(pr.zone_id)]
    n = len(zs)
    cols = min(3, n)
    rows = int(np.ceil(n / cols))
    fig, top, bottom = c.figure(
        2.5 * rows, "Following straights: speed difference after corner exit",
        f"{c.pair_line()}. Speed difference {c.drv['A']} minus {c.drv['B']} from the reference "
        "exit (median full-throttle station of other teams' laps) along the following straight. "
        "Black line: method D; grey band: range over methods; gaps: no supported sample pair "
        "(removed data or a feed gap above 0.6 s). Dots at +0, +50, +100 and +200 m: filled "
        "when the single-lap rule is met.",
        "Zones qualify when the reference straight after the exit is at least 300 m; stations "
        f"closer than {DOWNSTREAM_MARGIN_M:.0f} m to the next zone are not used.")
    gs = fig.add_gridspec(rows, cols, left=0.06, right=0.98, top=top - 0.03,
                          bottom=bottom + 0.03, hspace=0.55, wspace=0.18)
    ds = c.ba.downstream
    for k, z in enumerate(zs):
        ax = fig.add_subplot(gs[k // cols, k % cols])
        d_end = max(0.0, (z.end_m - DOWNSTREAM_MARGIN_M) - z.exit_ref_m)
        d = np.arange(0.0, min(d_end, 400.0) + 1e-9, 10.0)
        per = []
        for m in METHODS:
            va, _ = speed_on(c.tel["A"], c.pa.stations["A"][m], z.exit_ref_m + d,
                             None if c.legacy else c.ba.gaps)
            vb, _ = speed_on(c.tel["B"], c.pa.stations["B"][m], z.exit_ref_m + d,
                             None if c.legacy else c.ba.gaps)
            per.append(va - vb)
        per = np.array(per)
        ax.axhspan(-SPEED_RESOLUTION_KMH, SPEED_RESOLUTION_KMH, color=GRID, lw=0)
        ax.axhline(0, color=INK2, lw=0.8)
        with np.errstate(all="ignore"):
            ax.fill_between(d, np.nanmin(per, 0), np.nanmax(per, 0), color="#c9c9c4", lw=0,
                            where=np.all(np.isfinite(per), 0))
        ax.plot(d, per[METHODS.index(PRIMARY_METHOD)], color=INK, lw=1.4)
        for r in ds[ds.zone_id == z.zone_id].itertuples():
            filled = r.verdict in VERDICT_ON
            col = c.col["A"] if r.delta_kmh > 0 else c.col["B"]
            if np.isfinite(r.delta_kmh):
                ax.plot(r.d_m, r.delta_kmh, "o", ms=6, mfc=col if filled else "white", mec=col,
                        mew=1.4, zorder=5)
        prof = pr[pr.zone_id == z.zone_id].iloc[0]
        ax.set_title(f"{zlabel(z)} · profile: {prof.classification}", fontsize=9.4)
        ax.set_xlabel("metres after reference exit")
        if k % cols == 0:
            ax.set_ylabel("Δ speed (km/h)")
        _clean_ax(ax)
    return c.save(fig, "06_following_straights")


# ------------------------------------------------------------------ 07 timing
def fig_timing(c: Ctx):
    pa = c.pa
    o = pa.official
    cov = c.ba.coverage
    short = (cov[(cov.missing_start_m > 0) | (cov.missing_end_m > 0)]
             if cov is not None and len(cov) else None)
    if short is not None and len(short):
        cut = float(short.covers_to_m.min())
        partial = (" Partial coverage: " + "; ".join(
            f"{r.lap} method {r.method} ends {r.missing_end_m:.0f} m before the finish line"
            for r in short.itertuples()) + ". Those curves stop where reliable telemetry ends "
            "(hatched); nothing is extrapolated, and a method without the finish has no value "
            "there.")
    else:
        cut, partial = None, ""
    fig, top, bottom = c.figure(
        5.6, "Official sector gaps (exact) and model gap curves (unresolved)",
        f"{c.pair_line()}. Left: exact official sector and lap differences from the timing "
        f"feed ({c.drv['A']} minus {c.drv['B']}; negative = {c.drv['A']} faster). Right: the "
        "cumulative gap reconstructed by each registration method. Method D passes through the "
        "official gaps at the timing lines it covers by construction; the other methods can "
        "miss them by tens of milliseconds (checkpoints.csv)." + partial,
        "Between timing lines the curves are model estimates. They are not resolved: the only "
        "error evidence is measured at timing lines, one line at a time, and M06's timing-label "
        "question (R0) is open. Do not read a corner time loss from these curves.")
    a1 = fig.add_axes([0.06, bottom + 0.07, 0.25, top - bottom - 0.14])
    lab = list(o.segment)
    vals = o.delta_ms.to_numpy(float)
    cols_ = [c.col["A"] if v < 0 else c.col["B"] for v in vals]
    a1.barh(range(len(vals))[::-1], vals, color=cols_, height=0.55)
    for i, v in zip(range(len(vals))[::-1], vals):
        a1.text(v, i, f" {v:+.0f} ms ", va="center", ha="left" if v >= 0 else "right",
                fontsize=8.6, color=INK)
    a1.set_yticks(range(len(vals))[::-1], lab)
    a1.axvline(0, color=INK2, lw=0.8)
    a1.set_xlabel("ms (A minus B), exact")
    span = max(abs(vals).max() * 1.6, 20)
    a1.set_xlim(-span, span)
    _clean_ax(a1, grid_y=False)
    a1.set_title("Official timing (exact)")
    a2 = fig.add_axes([0.38, bottom + 0.07, 0.6, top - bottom - 0.14])
    g = pa.curves["grid"]
    for m in METHODS:
        col, ls, lw = METHOD_STYLE[m]
        a2.plot(g * 1e-3, 1e3 * pa.curves[m], color=col, ls=ls, lw=lw, label=f"method {m}")
    cum = o.set_index("segment")["cumulative_delta_ms"]
    pts = [(c.ba.circuit.lines.s1, cum["S1"]), (c.ba.circuit.lines.s2, cum["S2"]),
           (c.L, cum["S3"])]
    a2.plot([p[0] * 1e-3 for p in pts], [p[1] for p in pts], "D", color=INK, ms=6,
            mfc="white", mew=1.6, zorder=6, label="official cumulative gap (exact)")
    a2.axhline(0, color=INK2, lw=0.7)
    if cut is not None:
        a2.axvspan(cut * 1e-3, c.L * 1e-3, facecolor="none", edgecolor=INK2, hatch="////",
                   lw=0, zorder=3)
        a2.axvline(cut * 1e-3, color=INK2, lw=0.9, ls=":", zorder=3)
        a2.annotate("reliable telemetry ends", (cut * 1e-3, 0.02),
                    xycoords=("data", "axes fraction"), xytext=(-4, 0),
                    textcoords="offset points", ha="right", fontsize=7.6, color=INK2)
    _zone_bands(a2, c)
    _timing_lines(a2, c)
    _clean_ax(a2)
    a2.set_xlim(0, c.L * 1e-3)
    a2.set_xlabel("station (km)")
    a2.set_ylabel("cumulative gap A minus B (ms), model")
    a2.legend(loc="best", frameon=False, fontsize=8.2, ncol=2)
    a2.set_title("Model gap curves (estimates between timing lines; unresolved)")
    return c.save(fig, "07_timing")


# ------------------------------------------------------------------ 08 data quality
def fig_quality(c: Ctx):
    fig, top, bottom = c.figure(
        6.6, "Data quality and registration diagnostics",
        f"{c.pair_line()}. (a) Spacing of retained car samples inside each timed lap. (b) Where "
        "unreliable samples were removed (frozen feed frames and stale repeats). (c) Spread of "
        "each sample's station across the four registration methods. (d) Number of other "
        "teams' laps supporting the reference speed profile, and the checks behind the status.",
        "Diagnostics describe this pair and this calibration set only; they are not an error "
        "bound for corner timing.")
    h = (top - bottom - 0.17) / 2
    a = fig.add_axes([0.06, bottom + h + 0.15, 0.4, h])
    for r in "AB":
        t = c.tel[r].car_t
        an = c.tel[r].raw.anchors
        tt = t[(t >= an.t_start) & (t <= an.t_end)]
        a.hist(np.diff(tt), bins=np.arange(0, 1.6, 0.04), histtype="step", color=c.col[r],
               ls=c.ls[r], lw=1.4, label=c.name(r))
    a.axvline(MAX_DT, color=MUTED, lw=0.8, ls=(0, (3, 2)))
    a.text(MAX_DT, 0.98, " 0.6 s cadence limit", transform=a.get_xaxis_transform(),
           fontsize=7.8, color=MUTED, va="top")
    a.set_yscale("log")
    a.set_xlabel("interval between retained car samples (s)")
    a.set_ylabel("count")
    a.set_title("(a) Sampling")
    a.legend(frameon=False, fontsize=8)
    _clean_ax(a)
    b = fig.add_axes([0.55, bottom + h + 0.15, 0.43, h])
    from apex.corners.registration import stations_at
    for k, r in enumerate("AB"):
        raw, mask = c.ba.raw[r], c.ba.masks[r]
        s_rm = stations_at(c.pa.tracks[r][PRIMARY_METHOD], raw.car_t[mask] + DEFAULT_CONFIG.lag) \
            if mask.any() else np.array([])
        b.plot(s_rm * 1e-3, np.full(s_rm.shape, k), "|", color=c.col[r], ms=14, mew=1.6)
        b.text(c.L * 1e-3, k, f"  {int(mask.sum())} removed", va="center", fontsize=8,
               color=INK2)
    b.set_yticks([0, 1], [c.name("A"), c.name("B")])
    b.set_ylim(-0.7, 1.7)
    b.set_xlim(0, c.L * 1e-3 * 1.12)
    _zone_bands(b, c)
    b.set_xlabel("station (km)")
    b.set_title("(b) Removed unreliable samples")
    _clean_ax(b, grid_y=False)
    cc = fig.add_axes([0.06, bottom + 0.05, 0.4, h])
    for r in "AB":
        sp = station_spread(c.pa.tracks[r], c.tel[r])
        cc.plot(c.st[r] * 1e-3, sp, ".", ms=2.2, color=c.col[r], label=c.name(r))
    cc.set_xlabel("station (km)")
    cc.set_ylabel("max minus min station (m)")
    cc.set_title("(c) Registration spread across methods")
    cc.set_xlim(0, c.L * 1e-3)
    _zone_bands(cc, c, labels=False)
    _clean_ax(cc)
    d = fig.add_axes([0.55, bottom + 0.05, 0.43, h])
    circ = c.ba.circuit
    d.fill_between(circ.grid * 1e-3, 0, circ.profile_n, color="#b3a9ef", lw=0, step="mid")
    d.axhline(3, color=MUTED, lw=0.8, ls=(0, (3, 2)))
    d.set_xlim(0, c.L * 1e-3)
    d.set_xlabel("station (km)")
    d.set_ylabel("calibration laps")
    d.set_title("(d) Reference-profile support and checks")
    _clean_ax(d)
    cons = c.ba.consistency
    lines = [f"{'pass' if p else 'FAIL'}: {ch}" for ch, p in zip(cons.check, cons.passed)]
    chk = c.ba.reference_check
    lines.append(f"reference {chk['reference_length_m']:.1f} m vs median path "
                 f"{chk['median_path_length_m']:.1f} m (ratio {chk['length_ratio']:.4f})")
    d.text(0.99, 0.04, "\n".join(textwrap.shorten(x, 70) for x in lines[:9]),
           transform=d.transAxes, ha="right", va="bottom", fontsize=6.9, color=INK2,
           bbox=dict(fc=SURFACE, ec=GRID, lw=0.6, alpha=0.92))
    return c.save(fig, "08_data_quality")


def draw_battle(res, ba, ctx) -> list[Path]:
    c = Ctx(res, ba, ctx)
    out = [fig_maps(c), fig_overlay(c)]
    out += fig_atlas(c)
    out += [fig_phase_summary(c), fig_events(c)]
    p = fig_downstream(c)
    if p is not None:
        out.append(p)
    out += [fig_timing(c), fig_quality(c)]
    return out
