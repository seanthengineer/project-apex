"""M05 figures from the saved analysis bundle (no recomputation of results, no network).

Run from the repository root after m05_repeatability.py --stage analyse:
    python scripts/m05_figures.py [--publish]
Figures go to outputs/generated/m05/figures/ (scratch); --publish copies figures and the
summary tables to docs/research/m05/. Driver identity colours, measurement colour maps and
map helpers are reused from the approved M04 figure system (scripts/m04_figures.py).
"""

from __future__ import annotations

import argparse
import json
import pickle
import shutil
import textwrap
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Patch, Rectangle  # noqa: E402

import m04_figures as F4  # noqa: E402  (approved M04 helpers, constants and rcParams)
from apex.corners.registration import METHODS, PRIMARY_METHOD  # noqa: E402
from apex.corners.style import COLOUR_SOURCE, pair_style, tint  # noqa: E402
from apex.corners.telemetry import suspect_samples  # noqa: E402
from apex.corners.gaps import removed_between  # noqa: E402
from apex.repeatability.downstream import downstream_zones, speed_at  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs" / "generated" / "m05"
CHAPTER = ROOT / "docs" / "research" / "m05"
SURFACE, INK, INK2, MUTED = F4.SURFACE, F4.INK, F4.INK2, F4.MUTED
AXIS, CASING, NEUTRAL, PANEL, BAND, FS = F4.AXIS, F4.CASING, F4.NEUTRAL, F4.PANEL, F4.BAND, F4.FS
SPREAD_CMAP = LinearSegmentedColormap.from_list("spread", ["#f4f2e8", "#cfc6a0", "#968a5c",
                                                           "#5b5233", "#2c2818"])
SEG_SHADE = {"Q1": "#f6f5f1", "Q2": "#eeede7", "Q3": "#e6e4dc"}
DEEP_ZONES = ("T3", "T7", "T11–T12", "T16")         # M04 deep-dive selection (reference-based)
EXCEED_EDGE = "#1f1e1c"


class Ctx:
    def __init__(self):
        b = pickle.loads((OUT / "analysis_bundle.pkl").read_bytes())
        self.__dict__.update(b)
        self.meta = b["meta"]
        self.drivers = ("RUS", "LEC")
        self.role = {"RUS": "A", "LEC": "B"}
        teams = {d: str(self.audit[self.audit.driver == d].iloc[0].get("team", ""))
                 for d in self.drivers}
        teams = {"RUS": "Mercedes", "LEC": "Ferrari"} if not all(teams.values()) else teams
        self.team = teams
        self.ps = pair_style(teams["RUS"], teams["LEC"], 2026)
        self.col = {d: self.ps.colour[self.role[d]] for d in self.drivers}
        self.light = {d: self.ps.light[self.role[d]] for d in self.drivers}
        self.mk = {d: self.ps.marker[self.role[d]] for d in self.drivers}
        self.L = self.circuit.length
        self.grid = self.circuit.grid
        self.xy = self.circuit.display_xy(self.grid)
        self.flag_spans = []
        self.n_turns = len(self.circuit.corners)
        self.zmap = {z.zone_id: z for z in self.zones}
        self.fig_dir = OUT / "figures"
        self.fig_dir.mkdir(parents=True, exist_ok=True)
        e = self.elig.sort_values(["driver", "segment", "lap_start_s"])
        self.laps = {d: [(int(r.lap_number), r.segment) for r in e[e.driver == d].itertuples()]
                     for d in self.drivers}
        self.n = {d: len(self.laps[d]) for d in self.drivers}
        # speed on the station grid per lap and method: interpolated only between
        # time-adjacent measured samples, never across removed samples (amendment D)
        self.vg = {}
        for d in self.drivers:
            for ln, _ in self.laps[d]:
                tel = self.tels[(d, ln)]
                v = np.where(suspect_samples(tel), np.nan, tel.speed_kmh)
                ra = removed_between(tel)
                for m in METHODS:
                    self.vg[(d, ln, m)] = speed_at(self.stations[(d, ln)][m], v, self.grid,
                                                   max_dist_m=np.inf, removed_after=ra)[0]

    # ---- grid statistics
    def gmat(self, d, m=PRIMARY_METHOD):
        """Laps x grid speeds; stations where fewer than 2 laps are supported are blanked,
        so no median, spread or separation is ever drawn from a single lap (amendment D)."""
        M = np.vstack([self.vg[(d, ln, m)] for ln, _ in self.laps[d]])
        M[:, np.isfinite(M).sum(0) < 2] = np.nan
        return M

    def grid_separation(self):
        """+1 / -1 where every RUS lap is above / below every LEC lap under ALL methods."""
        out = None
        for m in METHODS:
            A, B = self.gmat("RUS", m), self.gmat("LEC", m)
            with np.errstate(all="ignore"):
                s = np.where(np.nanmin(A, 0) > np.nanmax(B, 0), 1,
                             np.where(np.nanmax(A, 0) < np.nanmin(B, 0), -1, 0))
            out = s if out is None else np.where(out == s, out, 0)
        return out

    # ---- labels and scaffold
    def cohort_line(self):
        segs = {d: ", ".join(f"{s} {sum(1 for _, x in self.laps[d] if x == s)}"
                             for s in ("Q1", "Q2", "Q3")) for d in self.drivers}
        return (f"RUS (Mercedes) {self.n['RUS']} laps ({segs['RUS']})  ·  LEC (Ferrari) "
                f"{self.n['LEC']} laps ({segs['LEC']})  ·  all SOFT  ·  eligible push laps "
                "under the pre-specified M05 protocol")

    def figure(self, W, body_in, title, subtitle, foot_extra=""):
        cond = ("Unit of replication = one lap. 'Exceeds' = every lap of one driver beyond "
                "every lap of the other under all four registration methods, stable when any "
                "single lap is removed. Yellow-coded laps (RUS 5, 25; LEC 16, 20, 22) passed "
                "the marshal-sector exposure check.")
        clines = F4.wrap(cond, W - 0.4, FS["note"])
        sub = subtitle.split("\n")
        head_in = 0.66 + 0.2 * len(sub) + 0.32 * len(clines)
        flines = self.footer_lines(W, foot_extra)
        foot_in = 0.14 + 0.15 * len(flines)
        H = head_in + body_in + foot_in
        fig = plt.figure(figsize=(W, H))
        fig.text(0.012, 1 - 0.16 / H, title, fontsize=FS["title"], fontweight="bold", va="top")
        fig.text(0.988, 1 - 0.2 / H, "M05 · Baku 2026 Q · repeated laps · development data",
                 fontsize=9.2, color=MUTED, va="top", ha="right")
        fig.text(0.012, 1 - 0.6 / H, subtitle, fontsize=FS["sub"], color=INK2, va="top",
                 linespacing=1.35)
        y = 0.6 + 0.2 * len(sub) + 0.12
        fig.text(0.012, 1 - y / H, "\n".join(clines), fontsize=FS["note"], color=INK2,
                 va="top")
        fig.text(0.012, 0.006, "\n".join(flines), fontsize=FS["foot"], color=MUTED,
                 va="bottom", linespacing=1.25)
        return fig, F4.Frame(H, head_in, foot_in)

    def footer_lines(self, W, extra=""):
        p = self.provenance
        txt = (f"Source: FastF1 {p['fastf1_version']} car and position telemetry + lap timing "
               "(Formula 1 live-timing archive) · 2026 Azerbaijan Grand Prix qualifying, Baku "
               "· REAL TELEMETRY, repeated laps of one session, development analysis, not "
               "independently validated · shared reference line, zones and registration "
               f"methods from M04 (unchanged) · driver colours: {COLOUR_SOURCE} · Project "
               "APEX M05")
        zone = (f"Z1–Z{len(self.zones)}: M04 operational analysis zones; T1–T{self.n_turns}: "
                "numbered turns.")
        return F4.wrap(txt, W - 0.3, FS["foot"]) + F4.wrap(
            (extra + " " if extra else "") + zone, W - 0.3, FS["foot"])

    def save(self, fig, name):
        fig.savefig(self.fig_dir / name, dpi=F4.DPI)
        plt.close(fig)
        print("saved", self.fig_dir / name)


def broken(s, y, ra):
    """Station and value arrays with a NaN inserted after every sample that is followed by
    removed data, so that plotted lines never join samples across a removed interval."""
    s, y = np.asarray(s, float), np.asarray(y, float)
    cut = np.flatnonzero(np.asarray(ra, bool)) + 1
    return (np.insert(s, cut, np.nan), np.insert(y, cut, np.nan))


def driver_handles(ctx, ms=6.5, line=True):
    return [Line2D([], [], color=ctx.col[d], lw=1.8 if line else 0, marker=ctx.mk[d], ms=ms,
                   label=f"{d} ({ctx.team[d]}) · n = {ctx.n[d]} laps") for d in ctx.drivers]


def box(fig, F, d0, h, text, W, fs=10.2):
    fig.patches.append(FancyBboxPatch((0.008, F.by(d0 + h)), 0.984, h / F.H,
                                      transform=fig.transFigure, fc=PANEL, ec="none",
                                      boxstyle="round,pad=0,rounding_size=0.005", zorder=-5))
    fig.text(0.016, F.by(d0 + 0.1), "\n".join(F4.wrap(text, W - 0.6, fs)), fontsize=fs,
             color=INK, va="top", linespacing=1.3)


def verdict_lookup(ctx):
    v = ctx.verdicts
    return {(r.zone_id, r.descriptor): r for r in v.itertuples()}


# ------------------------------------------------------------------ M05-01
def fig_audit(ctx):
    W = 17.0
    fig, F = ctx.figure(
        W, 8.4, "M05-01 · Dataset and comparability audit: which laps can be compared",
        ctx.cohort_line(),
        "Rules R1–R8 and the feasibility thresholds were fixed in docs/research/m05/"
        "protocol.md before any corner descriptor of these laps was computed. Lap times are "
        "official (FastF1 lap timing). Excluded laps keep every failing reason in "
        "results/lap_audit.csv. Hollow markers: excluded laps with their first failing rule "
        "(R1 missing time · R2 deleted / not IsAccurate · R3 pit in/out · R4 slower than 103 % "
        "of own best · R5 exposed to a yellow · R6 telemetry · R7 incident · R8 compound); "
        "▽ along the top: in/out, cool-down or no-time laps, off scale.")
    a = ctx.audit.copy()
    t0 = a.lap_start_s.min()
    a["t_min"] = (a.lap_start_s - t0) / 60.0
    a["lt_s"] = pd.to_numeric(a.lap_time_ms, errors="coerce").astype(float) / 1000.0
    feas = ctx.meta["feasibility"]
    box(fig, F, 0.0, 0.55, f"Feasibility outcome {feas['outcome']} (pre-specified "
        "thresholds): suitable for a repeatability study. Each driver has ≥ 5 eligible laps, "
        f"and all three segments ({', '.join(feas['common_segments'])}) hold ≥ 2 laps of "
        "each driver. The outcome is the same at push-pace limits of 102 % and 105 %. But Q1 → Q3 track "
        "evolution (about −25 ms per minute for both drivers) means the segments are not "
        "condition-equivalent, so every result is also checked within each segment.", W)
    gs = fig.add_gridspec(2, 2, width_ratios=[2.25, 1], height_ratios=[1, 1], left=0.055,
                          right=0.985, top=F.by(1.0), bottom=F.by(7.9), hspace=0.32,
                          wspace=0.16)
    seg_span = a.dropna(subset=["t_min"]).groupby("segment").t_min.agg(["min", "max"])
    for k, d in enumerate(ctx.drivers):
        ax = fig.add_subplot(gs[k, 0])
        for s, r in seg_span.iterrows():
            ax.axvspan(r["min"] - 0.8, r["max"] + 2.2, color=SEG_SHADE.get(s, BAND), lw=0)
            if k == 0:
                ax.text(0.5 * (r["min"] + r["max"]), 1.02, s, transform=ax.get_xaxis_transform(),
                        ha="center", va="bottom", fontsize=10, fontweight="bold", color=INK2)
        g = a[a.driver == d]
        best = g.loc[g.eligible, "lt_s"].min()
        ax.axhline(best * 1.03, color=INK2, lw=0.9, ls=(0, (4, 2)))
        ax.text(0.997, best * 1.03 + 0.1, "103 % of own best lap (R4)",
                transform=ax.get_yaxis_transform(), fontsize=FS["small"], color=INK2,
                va="bottom", ha="right")
        top = 108.6
        for r in g.itertuples():
            if not np.isfinite(r.t_min):
                continue
            y = min(r.lt_s, top) if np.isfinite(r.lt_s) else top
            clipped = (not np.isfinite(r.lt_s)) or r.lt_s > top
            if r.eligible:
                ax.scatter([r.t_min], [y], s=70, marker=ctx.mk[d], color=ctx.col[d], zorder=4,
                           edgecolor=SURFACE, lw=0.8)
                ax.annotate(f"L{r.lap_number}", (r.t_min, y), xytext=(0, -11),
                            textcoords="offset points", ha="center", va="top",
                            fontsize=FS["small"], color=INK)
            else:
                code = (r.reasons.split(";")[0].split(" ")[0] if r.reasons else "")
                ax.scatter([r.t_min], [y], s=46, marker="v" if clipped else ctx.mk[d],
                           facecolor=SURFACE, edgecolor=MUTED, lw=1.1, zorder=3)
                if not clipped:
                    ax.annotate(f"L{r.lap_number} {code}", (r.t_min, y), xytext=(0, 7),
                                textcoords="offset points", ha="center", va="bottom",
                                fontsize=7.8, color=MUTED)
        ax.set_ylim(102.0, top + 0.35)
        ax.set_ylabel(f"{d} lap time (s)")
        ax.grid(axis="y")
        ax.set_title(f"{d} ({ctx.team[d]}) · {ctx.n[d]} eligible laps", loc="left",
                     fontsize=11.5, pad=20 if k == 0 else 8)
        F4.heading_rule(ax, ctx.col[d], y=1.0)
        if k == 1:
            ax.set_xlabel("Session time from the first lap (min)")
    # counts by segment and reason
    ax = fig.add_subplot(gs[0, 1])
    segs = ["Q1", "Q2", "Q3"]
    x = np.arange(len(segs))
    for j, d in enumerate(ctx.drivers):
        c = [sum(1 for _, s in ctx.laps[d] if s == seg) for seg in segs]
        ax.bar(x + (j - 0.5) * 0.36, c, width=0.34, color=ctx.col[d], label=d)
        for xi, ci in zip(x, c):
            ax.text(xi + (j - 0.5) * 0.36, ci + 0.05, str(ci), ha="center", va="bottom",
                    fontsize=9)
    ax.set_xticks(x)
    ax.set_xticklabels(segs)
    ax.set_ylim(0, 4.2)
    ax.set_ylabel("Eligible laps")
    ax.set_title("Eligible laps per segment (all SOFT)", fontsize=10.4)
    ax.legend(fontsize=FS["small"], loc="upper left")
    ax.grid(axis="y")
    ax = fig.add_subplot(gs[1, 1])
    e = ctx.elig.sort_values(["driver", "lap_start_s"]).copy()
    u = ctx.unreliable
    inl = u[(u.station_D >= 0) & (u.station_D <= ctx.L)]
    cnt = inl.groupby(["driver", "lap_number"]).size()
    e["removed"] = [int(cnt.get((r.driver, r.lap_number), 0)) for r in e.itertuples()]
    for d in ctx.drivers:
        g = e[e.driver == d]
        ax.scatter(g.max_car_gap_s, g.removed, s=70, marker=ctx.mk[d],
                   color=ctx.col[d], edgecolor=SURFACE, lw=0.8, label=d, zorder=3)
        for r in g.itertuples():
            ax.annotate(f"{r.lap_number}", (r.max_car_gap_s, r.removed), xytext=(5, 2),
                        textcoords="offset points", fontsize=7.8, color=INK2)
    top = max(6, int(e.removed.max()) + 2)
    ax.axvline(1.5, color=INK2, lw=0.9, ls=(0, (4, 2)))
    ax.text(1.49, top - 0.8, "R6 limit 1.5 s", ha="right", fontsize=FS["small"], color=INK2)
    ax.set_xlim(0.85, 1.6)
    ax.set_ylim(-0.6, top)
    ax.set_xlabel("Largest car-sample gap inside the lap (s)")
    ax.set_ylabel("Unreliable car samples removed\n(stale or frozen feed)")
    ax.set_title("Telemetry quality of the eligible laps", fontsize=10.4)
    ax.grid(True)
    ctx.save(fig, "m05_01_dataset_audit.png")


# ------------------------------------------------------------------ M05-02
def fig_repeat_maps(ctx):
    W = 17.0
    fig, F = ctx.figure(
        W, 6.0, "M05-02 · Full-circuit repeatability: where each driver varies, and where "
        "they differ beyond it",
        ctx.cohort_line() + "\nSpeed per lap placed on the shared reference (method D) and "
        "compared station by station; maps do not show racing lines",
        "Within-driver spread = standard deviation of the interpolated speed across a "
        "driver's laps at the same station (n = 8 and 7 laps; a descriptive scale, not a "
        "population estimate). Right: median(RUS) − median(LEC); full colour only where every "
        "supported RUS lap is beyond every supported LEC lap (or the reverse) under all four "
        "registration methods (≥ 2 supported laps per driver; speeds never interpolated across "
        "removed samples); grey track = overlapping or unsupported.")
    top, mh = 0.62, 3.85
    F4.group_box(fig, 0.006, 0.630, F.by(5.75), F.by(0.04),
                 "WITHIN-DRIVER VARIABILITY · speed spread across laps, one shared scale")
    F4.group_box(fig, 0.642, 0.994, F.by(5.75), F.by(0.04),
                 "BETWEEN-DRIVER DIFFERENCE · median RUS − median LEC")
    sd = {d: np.nanstd(ctx.gmat(d), axis=0, ddof=1) for d in ctx.drivers}
    norm = plt.Normalize(0, 12)
    lc = None
    for k, d in enumerate(ctx.drivers):
        ax = fig.add_axes([0.014 + 0.308 * k, F.by(top + mh), 0.300, F.by(top) - F.by(top + mh)])
        F4.track_casing(ax, ctx)
        lc = F4.colored_track(ax, ctx, np.clip(sd[d], 0, 12), SPREAD_CMAP, norm, lw=5.5)
        F4.corner_labels(ax, ctx)
        F4.finish_map(ax, ctx)
        ax.set_title(f"{d} ({ctx.team[d]}) · {ctx.n[d]} laps", loc="left", fontsize=11.5,
                     pad=9)
        F4.heading_rule(ax, ctx.col[d])
        q = np.nanpercentile(sd[d], [50, 90])
        ax.text(0.0, -0.015, f"Median spread {q[0]:.1f} km/h, 90th percentile {q[1]:.1f} km/h"
                "\nlargest where speed changes fastest: braking and corner exits",
                transform=ax.transAxes, fontsize=FS["note"], color=INK2, va="top",
                linespacing=1.35)
    cax = fig.add_axes([0.07, F.by(5.25), 0.50, 0.13 / F.H])
    cb = fig.colorbar(lc, cax=cax, orientation="horizontal", extend="max")
    cb.set_label("Within-driver speed spread (km/h, SD across laps, interpolated)",
                 fontsize=FS["note"], color=INK2)
    cb.outline.set_visible(False)
    ax = fig.add_axes([0.650, F.by(top + mh), 0.338, F.by(top) - F.by(top + mh)])
    dv = np.nanmedian(ctx.gmat("RUS"), 0) - np.nanmedian(ctx.gmat("LEC"), 0)
    sep = ctx.grid_separation()
    lim = 12.0
    dn = TwoSlopeNorm(vcenter=0.0, vmin=-lim, vmax=lim)
    cmap = LinearSegmentedColormap.from_list("d", [ctx.col["LEC"], tint(ctx.col["LEC"], 0.55),
                                                   NEUTRAL, tint(ctx.col["RUS"], 0.55),
                                                   ctx.col["RUS"]])
    F4.track_casing(ax, ctx)
    lc2 = F4.colored_track(ax, ctx, np.where(sep != 0, np.clip(dv, -lim, lim), np.nan), cmap,
                           dn, lw=7.5, z=4)
    F4.corner_labels(ax, ctx)
    F4.finish_map(ax, ctx)
    ax.set_title("Δv where the laps separate", loc="left", fontsize=11.5, pad=9)
    frac = np.mean(sep != 0) * 100
    ax.text(0.0, -0.015, f"Separated over {frac:.0f} % of the lap (RUS higher "
            f"{np.mean(sep > 0) * 100:.0f} %, LEC higher {np.mean(sep < 0) * 100:.0f} %);"
            "\nelsewhere drawn pale: the laps overlap", transform=ax.transAxes,
            fontsize=FS["note"], color=INK2, va="top", linespacing=1.35)
    cax = fig.add_axes([0.672, F.by(5.25), 0.296, 0.13 / F.H])
    cb = fig.colorbar(lc2, cax=cax, orientation="horizontal")
    cb.set_label("Δv (km/h)", fontsize=FS["note"], color=INK2)
    cb.outline.set_visible(False)
    cax.text(0.0, -2.2, "◀ LEC faster", transform=cax.transAxes, ha="left", va="top",
             fontsize=FS["note"], fontweight="bold")
    cax.text(1.0, -2.2, "RUS faster ▶", transform=cax.transAxes, ha="right", va="top",
             fontsize=FS["note"], fontweight="bold")
    ctx.save(fig, "m05_02_repeatability_maps.png")


# ------------------------------------------------------------------ M05-03
def fig_overlay(ctx):
    W = 17.0
    nl = ctx.n["RUS"] + ctx.n["LEC"]
    fig, F = ctx.figure(
        W, 12.6, "M05-03 · Multi-lap telemetry overlay: every eligible lap on one station axis",
        ctx.cohort_line() + "\nx: registered station (method D) on the shared reference, km "
        "from the finish line",
        "Thin lines: individual laps (consecutive measured samples joined linearly; lines are "
        "broken where samples were removed); thick: driver median at each station. Δ panel: "
        "difference of medians, with the band ± one pooled within-driver SD; bars above it "
        "mark stretches where the laps separate under all four methods. Brake: one row per "
        "lap, solid = between consecutive brake-on samples, never across removed samples. "
        "Grey × = car samples removed as unreliable (frozen feed: identical speed, RPM and gear "
        "on consecutive samples, plus the sample after; all channels unknown). They include "
        "the brake = True readings at 100 % throttle on four RUS laps before T3, which are data "
        "artefacts, not braking. Corrected 26 Nov 2026: registration uses the cleaned laps.")
    hs = [3.0, 1.25, 1.5, 0.22 * nl, 1.0]
    gs = fig.add_gridspec(len(hs), 1, height_ratios=hs, left=0.07, right=0.985,
                          top=F.by(0.55), bottom=F.by(12.05), hspace=0.12)
    axs = [fig.add_subplot(gs[i]) for i in range(len(hs))]
    for a in axs[1:]:
        a.sharex(axs[0])
    g = ctx.grid
    ax = axs[0]
    F4.zone_bands(ax, ctx, labels=True, y=1.01)
    F4.timing_lines(ax, ctx, labels=True)
    for d in ctx.drivers:
        M = ctx.gmat(d)
        for row in M:
            ax.plot(g, row, color=ctx.col[d], lw=0.6, alpha=0.45, zorder=2)
        ax.plot(g, np.nanmedian(M, 0), color=ctx.col[d], lw=2.0, zorder=3)
    ax.set_ylabel("Speed (km/h)")
    ax.legend(handles=driver_handles(ctx), loc="lower left", ncol=2)
    ax.grid(axis="y")
    ax = axs[1]
    F4.zone_bands(ax, ctx, labels=False)
    A, B = ctx.gmat("RUS"), ctx.gmat("LEC")
    dv = np.nanmedian(A, 0) - np.nanmedian(B, 0)
    nA, nB = np.isfinite(A).sum(0), np.isfinite(B).sum(0)        # support per station
    with np.errstate(all="ignore"):
        sw = np.sqrt(((nA - 1) * np.nanvar(A, 0, ddof=1) + (nB - 1) * np.nanvar(B, 0, ddof=1))
                     / (nA + nB - 2))
    ax.fill_between(g, dv - sw, dv + sw, color="#e6e5df", lw=0, label="± pooled within-driver SD")
    ax.plot(g, dv, color=INK, lw=1.2, label="median RUS − median LEC")
    ax.axhline(0, color=AXIS, lw=0.8)
    sep = ctx.grid_separation()
    for sgn, d in ((1, "RUS"), (-1, "LEC")):
        ax.fill_between(g, 27, 33, where=sep == sgn, color=ctx.col[d], lw=0,
                        label=f"laps separate, {d} faster")
    ax.set_ylim(-30, 34)
    ax.set_ylabel("Δv (km/h)")
    ax.legend(loc="lower left", ncol=4, fontsize=FS["small"])
    ax.grid(axis="y")
    ax = axs[2]
    F4.zone_bands(ax, ctx, labels=False)
    for d in ctx.drivers:
        for ln, _ in ctx.laps[d]:
            tel = ctx.tels[(d, ln)]
            s = ctx.stations[(d, ln)][PRIMARY_METHOD]
            th = np.where(tel.throttle_valid, tel.throttle_pct, np.nan)
            ax.plot(*broken(s, th, removed_between(tel)), color=ctx.col[d], lw=0.7, alpha=0.5)
    ux = ctx.unreliable
    ax.scatter(ux.station_D, np.full(len(ux), -2.5), marker="x", s=12, color=MUTED, lw=0.9,
               zorder=4)
    ax.set_ylabel("Throttle (%)")
    ax.set_ylim(-5, 105)
    ax.grid(axis="y")
    ax = axs[3]
    F4.zone_bands(ax, ctx, labels=False)
    rows, labels = [], []
    for d in ctx.drivers:
        for ln, seg in ctx.laps[d]:
            rows.append((d, ln))
            labels.append(f"{d} L{ln} {seg}")
    for i, (d, ln) in enumerate(rows):
        y0 = len(rows) - 1 - i
        st_l, tel_l = ctx.stations[(d, ln)][PRIMARY_METHOD], ctx.tels[(d, ln)]
        cut = np.flatnonzero(removed_between(tel_l)) + 1
        for blk in np.split(np.arange(len(st_l)), cut):     # never across removed samples
            if blk.size < 2:
                continue
            for on0, on1, off0, off1 in F4.brake_runs(st_l[blk], tel_l.brake[blk]):
                ax.add_patch(Rectangle((off0, y0 + 0.15), off1 - off0, 0.7,
                                       color=ctx.light[d], lw=0))
                ax.add_patch(Rectangle((on0, y0 + 0.15), max(on1 - on0, 3.0), 0.7,
                                       color=ctx.col[d], lw=0))
        ur = ctx.unreliable[(ctx.unreliable.driver == d) & (ctx.unreliable.lap_number == ln)]
        ax.scatter(ur.station_D, np.full(len(ur), y0 + 0.5), marker="x", s=16, color=MUTED,
                   lw=1.0, zorder=5)
    ax.set_ylim(0, len(rows))
    ax.set_yticks(np.arange(len(rows)) + 0.5)
    ax.set_yticklabels(labels[::-1], fontsize=7.6)
    ax.tick_params(axis="y", length=0)
    ax.set_ylabel("Brake\n(on/off)")
    ax.legend(handles=[Line2D([], [], ls="", marker="x", ms=6, mew=1.0, color=MUTED,
                              label="unreliable car sample removed (frozen feed): speed, "
                                    "throttle and brake unknown")],
              loc="lower right", bbox_to_anchor=(1.0, 1.0), fontsize=FS["small"])
    ax = axs[4]
    F4.zone_bands(ax, ctx, labels=False)
    for d in ctx.drivers:
        for ln, _ in ctx.laps[d]:
            s = ctx.stations[(d, ln)][PRIMARY_METHOD]
            tl = ctx.tels[(d, ln)]
            ax.step(*broken(s, tl.gear, removed_between(tl)), where="post", color=ctx.col[d],
                    lw=0.7, alpha=0.5)
    ax.set_ylabel("Gear")
    ax.set_yticks(range(1, 9))
    ax.set_ylim(0.5, 8.5)
    ax.grid(axis="y")
    ax.set_xlabel("Station along the shared reference line (km)")
    for a in axs[:-1]:
        plt.setp(a.get_xticklabels(), visible=False)
    axs[0].set_xlim(-30, ctx.L + 30)
    F4.km_axis(axs[-1], 0, ctx.L)
    ctx.save(fig, "m05_03_multilap_overlay.png")


# ------------------------------------------------------------------ helpers for 04 / 05
def zone_window_traces(ax, ctx, z, x0, x1, *, mark_min=True):
    for d in ctx.drivers:
        for ln, _ in ctx.laps[d]:
            tel = ctx.tels[(d, ln)]
            s = ctx.stations[(d, ln)][PRIMARY_METHOD]
            v = np.where(suspect_samples(tel), np.nan, tel.speed_kmh)
            v = np.where((s >= x0 - 40) & (s <= x1 + 40), v, np.nan)
            # time order, broken at removed samples (never joined across a gap)
            ax.plot(*broken(s, v, removed_between(tel)), color=ctx.col[d], lw=0.8,
                    alpha=0.6, marker=ctx.mk[d], ms=2.2)
    ax.set_xlim(x0, x1)
    ax.grid(axis="y")


def bracket_rows(ax, ctx, z, event, x0, x1):
    desc = ctx.desc[(ctx.desc.method == PRIMARY_METHOD) & (ctx.desc.zone_id == z.zone_id)]
    rows = [(d, ln) for d in ctx.drivers for ln, _ in ctx.laps[d]]
    for i, (d, ln) in enumerate(rows):
        r = desc[(desc.driver == d) & (desc.lap_number == ln)]
        if r.empty:
            continue
        lo, hi = r.iloc[0][f"{event}_lo_m"], r.iloc[0][f"{event}_hi_m"]
        y = len(rows) - 1 - i
        if np.isfinite(lo) and np.isfinite(hi):
            ax.add_patch(Rectangle((lo, y + 0.18), max(hi - lo, 1.5), 0.64, color=ctx.col[d],
                                   lw=0, alpha=0.85))
    ax.set_ylim(0, len(rows))
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.set_xlim(x0, x1)


def strip_panel(ax, ctx, values_by, title, *, verdict_key, unit, ref=None, brackets=False,
                show_zone_labels=False, fmt="+.0f"):
    """values_by: zone_id -> driver -> list of (value, lo, hi, segment)."""
    zs = ctx.zones
    ys = np.arange(len(zs))[::-1]
    vl = verdict_lookup(ctx)
    seg_off = {"Q1": -0.07, "Q2": 0.0, "Q3": 0.07}
    for yi, z in zip(ys, zs):
        ax.axhspan(yi - 0.5, yi + 0.5, color=BAND if yi % 2 else SURFACE, lw=0)
        vb = values_by.get(z.zone_id, {})
        for d in ctx.drivers:
            off = 0.2 if d == "RUS" else -0.2
            vals = vb.get(d, [])
            for (v, lo, hi, seg) in vals:
                if not np.isfinite(v):
                    continue
                y = yi + off + seg_off.get(seg, 0)
                if brackets and np.isfinite(lo) and np.isfinite(hi):
                    ax.plot([lo, hi], [y, y], color=ctx.col[d], lw=2.4, alpha=0.45,
                            solid_capstyle="butt")
                ax.scatter([v], [y], s=24, marker=ctx.mk[d], color=ctx.col[d], lw=0, zorder=3)
            fin = [v for v, *_ in vals if np.isfinite(v)]
            if fin:
                ax.plot([np.median(fin)] * 2, [yi + off - 0.17, yi + off + 0.17], color=INK,
                        lw=1.6, zorder=4)
        r = vl.get((z.zone_id, verdict_key))
        if r is not None and np.isfinite(getattr(r, "delta", np.nan)):
            ex = r.verdict == "exceeds"
            ax.text(1.0, yi, f"{r.delta:{fmt}}{'*' if ex else ''}",
                    transform=ax.get_yaxis_transform(), ha="right", va="center",
                    fontsize=9.6 if ex else 8.6, fontweight="bold" if ex else "normal",
                    color=INK if ex else MUTED)
    ax.set_ylim(-0.6, len(zs) - 0.4)
    lo_x, hi_x = ax.get_xlim()
    ax.set_xlim(lo_x, hi_x + 0.2 * (hi_x - lo_x))
    ax.set_yticks(ys)
    ax.set_yticklabels([F4.zlab(z) for z in zs] if show_zone_labels else [], fontsize=9.2)
    ax.tick_params(axis="y", length=0)
    ax.set_title(title, fontsize=10.2, loc="left")
    ax.grid(axis="x")
    if ref is not None:
        ax.axvline(ref, color=AXIS, lw=0.9)
    ax.text(1.0, 1.003, f"Δ RUS−LEC ({unit})", transform=ax.transAxes, fontsize=FS["small"],
            color=MUTED, ha="right", va="bottom")


def collect(ctx, col, *, rel=None, lo_col=None, hi_col=None):
    d = ctx.desc[ctx.desc.method == PRIMARY_METHOD]
    out = {}
    for r in d.itertuples(index=False):
        rr = r._asdict()
        z = ctx.zmap[rr["zone_id"]]
        base = 0.0 if rel is None else getattr(z, rel)
        v = rr[col] - base if np.isfinite(rr[col]) else np.nan
        lo = rr[lo_col] - base if lo_col else np.nan
        hi = rr[hi_col] - base if hi_col else np.nan
        out.setdefault(rr["zone_id"], {}).setdefault(rr["driver"], []).append(
            (v, lo, hi, rr["segment"]))
    return out


def deep_columns(ctx, fig, gs, row0, phase):
    zs = [z for z in ctx.zones if z.name in DEEP_ZONES]
    for j, z in enumerate(zs):
        if phase == "entry":
            x0 = z.start_m - 10 if z.name != "T16" else z.start_m - 10
            x1 = z.apex_ref_m + 70
            ev = "brake_on"
        else:
            x0 = z.apex_ref_m - 40
            x1 = min(z.end_m, z.exit_ref_m + 220)
            ev = "full_throttle"
        ax = fig.add_subplot(gs[row0, j])
        zone_window_traces(ax, ctx, z, x0, x1)
        for name, (a, b) in z.phases.items():
            if b > a and name in (("approach", "entry") if phase == "entry" else
                                  ("exit", "straight")):
                ax.axvspan(max(a, x0), min(b, x1), color="#f1f0eb", lw=0, zorder=0)
                if min(b, x1) - max(a, x0) > 0.12 * (x1 - x0):
                    ax.text(0.5 * (max(a, x0) + min(b, x1)), 1.0, name, fontsize=FS["small"],
                            color=MUTED, ha="center", va="bottom",
                            transform=ax.get_xaxis_transform())
        ax.set_title(f"Zone {F4.zlab(z)}", loc="left", fontsize=11.5, pad=16)
        if j == 0:
            ax.set_ylabel("Speed (km/h)")
        plt.setp(ax.get_xticklabels(), visible=False)
        ab = fig.add_subplot(gs[row0 + 1, j], sharex=ax)
        bracket_rows(ab, ctx, z, ev, x0, x1)
        ab.set_xlabel("Station (m)")
        if j == 0:
            ab.text(-0.01, 0.5, ("final brake on" if ev == "brake_on" else "full throttle")
                    + "\none row per lap", transform=ab.transAxes, ha="right", va="center",
                    fontsize=FS["small"], color=INK2)


# ------------------------------------------------------------------ M05-04
def fig_entry(ctx):
    W = 19.0
    vl = verdict_lookup(ctx)
    ent = [r for r in ctx.verdicts.itertuples() if r.verdict == "exceeds"
           and r.objective in ("1 entry", "2 cornering")]
    n_tested = sum(1 for r in ctx.verdicts.itertuples()
                   if r.verdict in ("exceeds", "overlapping")
                   and r.objective in ("1 entry", "2 cornering"))
    msg = ("Main message: on every lap the highest sampled speed before detected deceleration "
           "is higher for LEC into T1 (lap start) and for RUS into T2 and T15; the sampled "
           "minimum speeds overlap, as do braking points. "
           f"{len(ent)} of {n_tested} entry and cornering contrasts exceed within-driver "
           "variation; RUS is in 3rd gear at the T16 minimum on every lap, LEC in 2nd.")
    fig, F = ctx.figure(
        W, 13.4, "M05-04 · Corner entry, braking and minimum speed: repeatability across laps",
        ctx.cohort_line(),
        "Top: the four M04 deep-dive zones (chosen from reference properties only), every "
        "eligible lap. Bottom: all ten zones; one marker per lap (within each driver, Q1 → Q3 "
        "from bottom to top), black tick = driver median, bars = sampling brackets (long bars: widened across removed or long-gap data, 26 Nov correction; their midpoints and Δ are not point estimates). Bold Δ "
        "with * = exceeds within-driver variation; grey Δ = overlapping. Minimum-speed "
        "location is a cornering reference, not a surveyed apex.")
    box(fig, F, 0.0, 0.55, msg, W)
    gs = fig.add_gridspec(4, 4, height_ratios=[2.2, 1.1, 0.35, 4.6], left=0.06, right=0.99,
                          top=F.by(1.2), bottom=F.by(12.85), hspace=0.18, wspace=0.17)
    deep_columns(ctx, fig, gs, 0, "entry")
    sub = gs[3, :].subgridspec(1, 4, wspace=0.12)
    panels = [
        (collect(ctx, "brake_on_m", rel="entry_ref_m", lo_col="brake_on_lo_m",
                 hi_col="brake_on_hi_m"), "Final brake on\n(m from zone reference entry)",
         "brake_on", "m", 0.0, True),
        (collect(ctx, "entry_speed_max_kmh"), "Approach: highest sampled speed\nbefore "
         "deceleration (km/h)", "entry_speed_max_kmh", "km/h", None, False),
        (collect(ctx, "min_speed_kmh"), "Lowest sampled speed\n(km/h)", "min_speed_kmh",
         "km/h", None, False),
        (collect(ctx, "gear_at_min"), "Gear at the lowest-speed sample", "gear_at_min",
         "gear", None, False),
    ]
    for j, (vals, title, key, unit, ref, br) in enumerate(panels):
        ax = fig.add_subplot(sub[0, j])
        strip_panel(ax, ctx, vals, title, verdict_key=key, unit=unit, ref=ref, brackets=br,
                    show_zone_labels=(j == 0))
    _ = vl
    fig.legend(handles=driver_handles(ctx, line=False) + [
        Line2D([], [], color=INK, lw=1.6, label="driver median"),
        Line2D([], [], color=INK2, lw=2.4, alpha=0.45, label="sampling bracket")],
        loc="lower left", bbox_to_anchor=(0.06, F.by(13.35)), ncol=4, fontsize=FS["note"])
    ctx.save(fig, "m05_04_entry_braking_minimum.png")


# ------------------------------------------------------------------ M05-05
def fig_exit(ctx):
    W = 19.0
    lo = ctx.line_offsets_summary
    c_s2 = lo[(lo.method == "C") & (lo.line == "S2")].set_index("driver").median_m
    msg = ("Main message: exit events (brake release, throttle pickup, full throttle) overlap "
           "between the drivers in every zone. Exit speeds read at the common reference "
           "station lean towards LEC in 9 of 9 zones but separate in none under all methods, "
           "and the registration-free exit acceleration shows no consistent difference: the "
           "lean is unresolved.")
    fig, F = ctx.figure(
        W, 13.4, "M05-05 · Corner exit: throttle recovery, exit speed and acceleration across "
        "laps", ctx.cohort_line(),
        "Bars = sampling brackets; long bars are widened across removed or long-gap data (26 Nov correction), so their midpoints and Δ are not point estimates. "
        "Exit speed is interpolated at each zone's common reference exit (station-dependent). "
        "Exit acceleration = (v(t_min + 1 s) − v_min) / 1 s from measured samples in time, "
        "independent of station registration. Method C (position only) places LEC "
        f"{c_s2.get('LEC', np.nan):.1f} m and RUS {c_s2.get('RUS', np.nan):.1f} m past the "
        "official S2 line (medians): station offsets of a few metres differ between drivers, "
        "and at 140 km/h under full acceleration 1 m ≈ 1 km/h.")
    box(fig, F, 0.0, 0.55, msg, W)
    gs = fig.add_gridspec(4, 4, height_ratios=[2.2, 1.1, 0.35, 4.6], left=0.06, right=0.99,
                          top=F.by(1.2), bottom=F.by(12.85), hspace=0.18, wspace=0.17)
    deep_columns(ctx, fig, gs, 0, "exit")
    sub = gs[3, :].subgridspec(1, 4, wspace=0.12)
    panels = [
        (collect(ctx, "pickup_m", rel="exit_ref_m", lo_col="pickup_lo_m", hi_col="pickup_hi_m"),
         "Throttle pickup\n(m from zone reference exit)", "pickup", "m", 0.0, True),
        (collect(ctx, "full_throttle_m", rel="exit_ref_m", lo_col="full_throttle_lo_m",
                 hi_col="full_throttle_hi_m"), "Full throttle\n(m from zone reference exit)",
         "full_throttle", "m", 0.0, True),
        (collect(ctx, "exit_ref_speed_kmh"), "Speed at zone reference exit\n(km/h, "
         "interpolated, station-dependent)", "exit_ref_speed_kmh", "km/h", None, False),
        (collect(ctx, "exit_accel_ms2"), "Exit acceleration, 1 s after the minimum\n(m/s², "
         "time-based, registration-free)", "exit_accel_ms2", "m/s²", None, False),
    ]
    for j, (vals, title, key, unit, ref, br) in enumerate(panels):
        ax = fig.add_subplot(sub[0, j])
        strip_panel(ax, ctx, vals, title, verdict_key=key, unit=unit, ref=ref, brackets=br,
                    show_zone_labels=(j == 0), fmt="+.1f" if unit == "m/s²" else "+.0f")
    fig.legend(handles=driver_handles(ctx, line=False) + [
        Line2D([], [], color=INK, lw=1.6, label="driver median"),
        Line2D([], [], color=INK2, lw=2.4, alpha=0.45, label="sampling bracket")],
        loc="lower left", bbox_to_anchor=(0.06, F.by(13.35)), ncol=4, fontsize=FS["note"])
    ctx.save(fig, "m05_05_corner_exit.png")


# ------------------------------------------------------------------ M05-06
def fig_downstream(ctx):
    zs = downstream_zones(ctx.zones)
    n = len(zs)
    W = 19.0
    ds = ctx.downstream[ctx.downstream.method == PRIMARY_METHOD]
    prof = ctx.profiles.set_index("zone_id")
    dver = ctx.dverdicts
    words = {"persists": "exit difference persists", "fades": "exit difference fades",
             "emerges": "difference emerges downstream", "reverses": "difference reverses",
             "unresolved": "no separated difference", "persists-intermittent":
             "persists with gaps", "exit-unsupported": "exit station unsupported",
             "unsupported": "no supported station"}
    msg = ("Main message (corrected 26 Nov 2026): no difference separates at the reference "
           "exits. After T16 every RUS lap is faster at +400 m under all four methods (the gap "
           "emerges between exit and +400 m; cause not identified). After T11–T12 RUS's feed is "
           "frozen at +50–100 m (grey ticks; unsupported) and +200 m no longer separates under "
           "all four methods (B overlaps). After T2 the laps overlap.")
    fig, F = ctx.figure(
        W, 14.2, "M05-06 · From corner exit to the following straight: does a speed difference "
        "persist?", ctx.cohort_line(),
        "Zones qualify only from reference geometry: straight phase (reference exit → zone end) "
        "≥ 300 m. Distance d is measured from the zone's common reference exit; speeds are "
        "interpolated only between time-adjacent measured samples, never across removed "
        "samples, and none farther than 60 m from a sample. Markers at the pre-set stations "
        "d = 0, 50, 100, 200, 400, 800 m: filled = the laps separate under all four methods; "
        "hollow = overlap; grey × = unsupported (fewer than two supported laps per driver "
        "under some method). Bottom: exit speed against speed at a later station, one point per "
        "lap. Persistence is not proof of causation; straight-line speed also depends on "
        "power-unit energy deployment and drag, which are not observed.")
    box(fig, F, 0.0, 0.55, msg, W)
    gs = fig.add_gridspec(4, n, height_ratios=[1.0, 2.6, 1.6, 2.2], left=0.05, right=0.99,
                          top=F.by(1.55), bottom=F.by(13.75), hspace=0.42, wspace=0.18)
    for j, z in enumerate(zs):
        g = ds[ds.zone_id == z.zone_id]
        dmax = g.d_m.max()
        ax = fig.add_subplot(gs[0, j])
        xy = ctx.circuit.display_xy()
        ax.plot(*np.vstack([xy, xy[:1]]).T, color=CASING, lw=2.5)
        m = (ctx.grid >= z.exit_ref_m) & (ctx.grid <= z.exit_ref_m + dmax)
        ax.plot(ctx.xy[m, 0], ctx.xy[m, 1], color=INK, lw=3.4)
        p = ctx.circuit.display_xy(np.array([z.exit_ref_m]))[0]
        ax.scatter([p[0]], [p[1]], s=30, color=INK, zorder=5)
        ax.set_aspect("equal")
        ax.axis("off")
        cls = prof.loc[z.zone_id, "classification"] if z.zone_id in prof.index else "–"
        ax.set_title(f"Zone {F4.zlab(z)} → straight", loc="left", fontsize=12, pad=17)
        ax.text(0, 1.01, f"Classification: {words.get(cls, cls)}", transform=ax.transAxes,
                fontsize=FS["note"], color=INK, va="bottom", fontweight="bold")
        # speed vs distance, every lap
        ax = fig.add_subplot(gs[1, j])
        for d in ctx.drivers:
            meds = []
            for ln, _ in ctx.laps[d]:
                h = g[(g.driver == d) & (g.lap_number == ln)].sort_values("d_m")
                ax.plot(h.d_m, h.speed_kmh, color=ctx.col[d], lw=0.8, alpha=0.55)
                meds.append(h.speed_kmh.to_numpy())
            gg = g[(g.driver == d)].groupby("d_m").speed_kmh
            dd = gg.median().where(gg.count() >= 2)       # never a "median" of one lap
            ax.plot(dd.index, dd.values, color=ctx.col[d], lw=2.2)
        ax.set_xlim(-0.05 * dmax, 1.03 * dmax)
        ur = ctx.unreliable
        dd_u = ur.station_D - z.exit_ref_m
        sel = (dd_u >= 0) & (dd_u <= dmax)
        for d in ctx.drivers:
            k = sel & (ur.driver == d)
            ax.scatter(dd_u[k], np.full(int(k.sum()), 0.03 if d == "RUS" else 0.07),
                       transform=ax.get_xaxis_transform(), marker="|", s=60, color=MUTED,
                       lw=1.2, zorder=4)
        if sel.any():
            ax.text(0.99, 0.10, "| removed unreliable samples (frozen feed)",
                    transform=ax.transAxes, ha="right", fontsize=FS["small"], color=MUTED)
        ax.grid(axis="y")
        if j == 0:
            ax.set_ylabel("Speed (km/h)")
        plt.setp(ax.get_xticklabels(), visible=False)
        # delta profile
        ax2 = fig.add_subplot(gs[2, j], sharex=ax)
        A = g[g.driver == "RUS"].pivot_table(index="lap_number", columns="d_m", values="speed_kmh")
        B = g[g.driver == "LEC"].pivot_table(index="lap_number", columns="d_m", values="speed_kmh")
        dmed = (A.median() - B.median()).where((A.count() >= 2) & (B.count() >= 2))
        nA, nB = A.count(), B.count()                       # support per station
        sw = np.sqrt(((nA - 1) * A.var() + (nB - 1) * B.var()) / (nA + nB - 2))
        ax2.fill_between(dmed.index, dmed - sw, dmed + sw, color="#e6e5df", lw=0)
        ax2.plot(dmed.index, dmed.values, color=INK, lw=1.4)
        ax2.axhline(0, color=AXIS, lw=0.8)
        v = dver[dver.zone_id == z.zone_id]
        for r in v.itertuples():
            if r.verdict not in ("exceeds", "overlapping"):
                ax2.scatter([r.d_m], [0.0], s=60, marker="x", color=MUTED, lw=1.4, zorder=4)
                ax2.annotate("unsupported", (r.d_m, 0.0), xytext=(0, -10),
                             textcoords="offset points", ha="center", va="top",
                             fontsize=7.6, color=MUTED)
                continue
            ex = r.verdict == "exceeds"
            colr = ctx.col["RUS"] if r.delta > 0 else ctx.col["LEC"]
            ax2.scatter([r.d_m], [r.delta], s=70, marker="o", zorder=4,
                        facecolor=colr if ex else SURFACE, edgecolor=colr, lw=1.6)
            ax2.annotate(f"{r.delta:+.1f}", (r.d_m, r.delta), xytext=(0, 9 if r.delta >= 0
                                                                       else -9),
                         textcoords="offset points", ha="center",
                         va="bottom" if r.delta >= 0 else "top", fontsize=8.4,
                         fontweight="bold" if ex else "normal", color=INK if ex else MUTED)
        lim = max(10.0, float(np.nanmax(np.abs(dmed.values) + sw.values)) * 1.25)
        ax2.set_ylim(-lim, lim)
        ax2.grid(axis="y")
        ax2.set_xlabel("Distance after the zone reference exit (m)")
        if j == 0:
            ax2.set_ylabel("Δv RUS − LEC\n(km/h)")
        ax2.text(0.99, 0.95, "RUS faster ▲", transform=ax2.transAxes, ha="right", va="top",
                 fontsize=FS["small"], color=INK2)
        ax2.text(0.99, 0.05, "LEC faster ▼", transform=ax2.transAxes, ha="right",
                 va="bottom", fontsize=FS["small"], color=INK2)
        # association: exit speed vs speed at the furthest separated / far summary station
        ax3 = fig.add_subplot(gs[3, j])
        far = prof.loc[z.zone_id, "last_separated_d_m"] if z.zone_id in prof.index else np.nan
        d_star = far if np.isfinite(far) else 200.0
        if d_star not in A.columns:
            d_star = A.columns[A.columns <= d_star].max()
        asc = ctx.assoc[(ctx.assoc.zone_id == z.zone_id) & (ctx.assoc.d_m == d_star)]
        rho_txt = []
        for d, M in (("RUS", A), ("LEC", B)):
            ax3.scatter(M[0.0], M[d_star], s=60, marker=ctx.mk[d], color=ctx.col[d],
                        edgecolor=SURFACE, lw=0.8, zorder=3)
            rr = asc[asc.driver == d]
            rho = rr.spearman_exit_vs_speed.iloc[0] if len(rr) else np.nan
            rho_txt.append(f"{d} ρ = {rho:+.2f} (n = {len(M)})")
        ax3.set_xlabel("Speed at the reference exit, d = 0 (km/h)")
        if j == 0:
            ax3.set_ylabel("Speed at d* (km/h)")
        ax3.set_title(f"Exit speed vs speed at d* = {d_star:.0f} m, one point per lap\n"
                      f"Spearman {' · '.join(rho_txt)}", fontsize=10.2, loc="left")
        ax3.grid(True)
    fig.legend(handles=driver_handles(ctx) + [
        Line2D([], [], color=INK, lw=1.4, label="median RUS − median LEC"),
        Patch(color="#e6e5df", label="± pooled within-driver SD"),
        Line2D([], [], ls="", marker="o", ms=8, mfc=INK2, mec=INK2,
               label="filled: separated, all methods"),
        Line2D([], [], ls="", marker="o", ms=8, mfc=SURFACE, mec=INK2, label="hollow: overlap"),
        Line2D([], [], ls="", marker="x", ms=7, mew=1.4, color=MUTED, label="unsupported")],
        loc="upper left", bbox_to_anchor=(0.05, F.by(0.6)), ncol=6, fontsize=FS["note"])
    ctx.save(fig, "m05_06_exit_to_straight.png")


# ------------------------------------------------------------------ M05-07
def fig_summary(ctx):
    W = 18.0
    fig, F = ctx.figure(
        W, 14.6, "M05-07 · Integrated corner analysis: what repeats, what differs, and what "
        "lap time can and cannot show", ctx.cohort_line(),
        "Five research objectives from corner entry to lap time. A: verdict for every "
        "descriptor and zone (lap = unit; separation under all four methods). B: exact "
        "official sector times per lap. C: model-dependent zone times: median difference with "
        "its range over methods against the pre-specified bound. D: registration evidence "
        "observable at the official lines.")
    v = ctx.verdicts
    order = [("1 entry", ["approach_ref_speed_kmh", "entry_speed_max_kmh", "lift", "brake_on",
                          "decel_onset", "speed_drop_kmh", "peak_decel_g"]),
             ("2 cornering", ["min_speed_kmh", "min_speed", "gear_at_min"]),
             ("3 exit", ["brake_off", "pickup", "full_throttle", "exit_ref_speed_kmh",
                         "exit_accel_ms2"]),
             ("4 downstream", ["end_speed_kmh"])]
    nice = {"approach_ref_speed_kmh": "speed at reference entry (km/h)",
            "entry_speed_max_kmh": "approach speed, max (km/h)", "lift": "final lift (m)",
            "brake_on": "final brake on (m)", "decel_onset": "deceleration onset (m)",
            "speed_drop_kmh": "speed drop to minimum (km/h)",
            "peak_decel_g": "peak deceleration (g)", "min_speed_kmh": "lowest speed (km/h)",
            "min_speed": "lowest-speed location (m)", "gear_at_min": "gear at minimum",
            "brake_off": "brake release (m)", "pickup": "throttle pickup (m)",
            "full_throttle": "full throttle (m)",
            "exit_ref_speed_kmh": "speed at reference exit (km/h)",
            "exit_accel_ms2": "exit acceleration (m/s²)",
            "end_speed_kmh": "speed at zone end (km/h)"}
    one_dp = {"peak_decel_g", "exit_accel_ms2"}
    rows = [(o, d) for o, ds in order for d in ds]
    gs = fig.add_gridspec(3, 3, height_ratios=[5.6, 3.2, 3.4], width_ratios=[1.25, 1, 1],
                          left=0.15, right=0.985, top=F.by(0.55), bottom=F.by(14.1),
                          hspace=0.42, wspace=0.28)
    ax = fig.add_subplot(gs[0, :])
    zs = ctx.zones
    vlk = {(r.zone_id, r.descriptor): r for r in v.itertuples()}
    for i, (obj, dsc) in enumerate(rows):
        y = len(rows) - 1 - i
        for j, z in enumerate(zs):
            r = vlk.get((z.zone_id, dsc))
            if r is None or r.verdict in ("too few laps", "unsupported"):
                fc, txt, tc = SURFACE, "–", MUTED
            elif r.verdict == "exceeds":
                drv = "RUS" if r.direction > 0 else "LEC"
                fc, tc = ctx.col[drv], SURFACE
                txt = f"{r.delta:+.1f}" if dsc in one_dp else f"{r.delta:+.0f}"
            else:
                fc, tc = "#efeee9", MUTED
                txt = ((f"{r.delta:+.1f}" if dsc in one_dp else f"{r.delta:+.0f}")
                       if np.isfinite(r.delta) else "")
            ax.add_patch(Rectangle((j + 0.04, y + 0.06), 0.92, 0.88, color=fc, lw=0))
            ax.text(j + 0.5, y + 0.5, txt, ha="center", va="center", fontsize=8.2, color=tc,
                    fontweight="bold" if tc == SURFACE else "normal")
        ax.text(-0.15, y + 0.5, nice[dsc], ha="right", va="center", fontsize=8.8, color=INK)
    bounds = np.cumsum([len(ds) for _, ds in order])
    for b, (obj, ds) in zip(bounds, order):
        ax.axhline(len(rows) - b, color=INK2, lw=0.8)
        ax.text(-1.95, len(rows) - b + len(ds) / 2, obj.split(" ", 1)[1].upper(), rotation=90,
                ha="center", va="center", fontsize=9.2, fontweight="bold", color=INK2)
    ax.set_xlim(-0.02, len(zs) + 0.02)
    ax.set_ylim(0, len(rows))
    ax.set_xticks(np.arange(len(zs)) + 0.5)
    ax.set_xticklabels([F4.zlab(z, "\n") for z in zs], fontsize=9)
    ax.xaxis.tick_top()
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_title("A · Within- vs between-driver verdicts (Δ = median RUS − median LEC; "
                 "positive = RUS higher / later)", fontsize=10.4, pad=34)
    ax.legend(handles=[Patch(color=ctx.col["RUS"], label="exceeds: RUS higher / later"),
                       Patch(color=ctx.col["LEC"], label="exceeds: LEC higher / later"),
                       Patch(color="#efeee9", label="overlapping (Δ shown grey)"),
                       Patch(facecolor=SURFACE, edgecolor=AXIS,
                             label="– unsupported / too few laps")],
              loc="upper right", bbox_to_anchor=(1.0, 1.15), ncol=4, fontsize=FS["small"])
    # B: exact sectors
    ax = fig.add_subplot(gs[1, 0])
    sec = ctx.sectors
    qs = ["sector1_ms", "sector2_ms", "sector3_ms"]
    for k, q in enumerate(qs):
        allv = sec[q].median()
        for d in ctx.drivers:
            g = sec[sec.driver == d]
            x = k + (0.18 if d == "RUS" else -0.18)
            jit = {"Q1": -0.06, "Q2": 0.0, "Q3": 0.06}
            ax.scatter([x + jit.get(s, 0) for s in g.segment], (g[q] - allv) / 1000.0, s=34,
                       marker=ctx.mk[d], color=ctx.col[d], lw=0, zorder=3)
            ax.plot([x - 0.12, x + 0.12], [np.median(g[q] - allv) / 1000.0] * 2, color=INK,
                    lw=1.6)
        sv = ctx.sector_verdicts.set_index("descriptor").loc[q]
        ax.text(k, 1.02, f"Δ {sv.delta:+.0f} ms\n{sv.verdict}", ha="center", va="bottom",
                transform=ax.get_xaxis_transform(), fontsize=8.6,
                color=INK if sv.verdict == "exceeds" else MUTED)
    ax.set_xticks(range(3))
    ax.set_xticklabels(["Sector 1", "Sector 2", "Sector 3"])
    ax.set_ylabel("Sector time − pooled median (s)")
    ax.axhline(0, color=AXIS, lw=0.8)
    ax.grid(axis="y")
    ax.set_title("B · Exact official sector times per lap (Q1 → Q3 left to right)",
                 fontsize=10.4, pad=30)
    # C: zone times
    ax = fig.add_subplot(gs[1, 1:])
    zsum = ctx.zone_summary
    thr = float(zsum.threshold_ms.iloc[0])
    x = np.arange(len(zsum))
    ax.axhspan(-thr, thr, color="#efeee9", lw=0)
    ax.vlines(x, zsum.delta_min_ms, zsum.delta_max_ms, color=INK2, lw=1.6)
    ax.scatter(x, zsum.delta_D_ms, s=46, color=INK, zorder=3)
    for xi, r in zip(x, zsum.itertuples()):
        ax.text(xi, 0.97, "bounded" if r.status.startswith("supported") else "unresolved",
                transform=ax.get_xaxis_transform(), ha="center", va="top", fontsize=8.2,
                color=MUTED)
    ax.axhline(0, color=AXIS, lw=0.8)
    ax.set_xticks(x)
    ax.set_xticklabels([F4.zlab(ctx.zmap[i], "\n") for i in zsum.zone_id], fontsize=8.6)
    ax.set_ylabel("Zone-time Δ, median RUS − LEC (ms)")
    lo_ = min(zsum.delta_min_ms.min(), -thr) * 1.3
    hi_ = max(zsum.delta_max_ms.max(), thr) * 1.6
    ax.set_ylim(lo_, hi_)
    ax.set_title(f"C · Model-dependent zone times: D (dot), range over 4 methods (bar); grey "
                 f"band ± {thr:.0f} ms bound", fontsize=10.4)
    ax.grid(axis="y")
    # D: registration evidence at the lines
    ax = fig.add_subplot(gs[2, 0])
    lo = ctx.line_offsets
    meths = ["B", "C"]
    ys = 0
    labels = []
    for m in meths:
        for line in ("S1", "S2"):
            for d in ctx.drivers:
                g = lo[(lo.method == m) & (lo.line == line) & (lo.driver == d)]
                ax.scatter(g.offset_m, [ys] * len(g), s=30, marker=ctx.mk[d], color=ctx.col[d],
                           lw=0, alpha=0.85)
                ax.plot([g.offset_m.median()] * 2, [ys - 0.3, ys + 0.3], color=INK, lw=1.6)
                labels.append(f"{m} at {line} · {d}")
                ys += 1
    ax.set_yticks(range(ys))
    ax.set_yticklabels(labels, fontsize=8.4)
    ax.invert_yaxis()
    ax.axvline(0, color=AXIS, lw=0.9)
    ax.set_xlabel("Registered station − official line station (m)")
    ax.set_title("D · Registration error observable at the official lines\n(methods not "
                 "anchored there; D and E-path ≈ 0 by construction)", fontsize=10.4)
    ax.grid(axis="x")
    # E: five objectives text
    ax = fig.add_subplot(gs[2, 1:])
    ax.axis("off")
    ex = v[v.verdict == "exceeds"]
    nex = {o: int((ex.objective == o).sum()) for o, _ in order}
    tot = {o: int(((v.objective == o) & v.verdict.isin(["exceeds", "overlapping"])).sum())
           for o, _ in order}
    prof = ctx.profiles
    txt = [
        "E · The five objectives: what the repeated laps support",
        "",
        f"1 Entry: {nex['1 entry']}/{tot['1 entry']} contrasts exceed within-driver variation "
        "— highest sampled speeds before detected deceleration (LEC into T1; RUS into T2 and "
        "T15). Braking points and sampled minima overlap.",
        f"2 Cornering: {nex['2 cornering']}/{tot['2 cornering']} — only gear choice at the "
        "T16 minimum (RUS 3rd, LEC 2nd on every lap). M04's pole-lap minimum-speed gaps "
        "(T16, T5–T6) are not repeatable.",
        f"3 Exit: {nex['3 exit']}/{tot['3 exit']} — exit events and exit speeds overlap; a "
        "station-dependent exit-speed lean to LEC is not corroborated by time-based "
        "acceleration.",
        "4 Downstream: " + "; ".join(f"{r.zone} {r.classification}" for r in prof.itertuples())
        + f" (zone-end speed: {nex['4 downstream']}/{tot['4 downstream']} zones separate).",
        "5 Lap time: exact sector distributions overlap; all 10 zone allocations unresolved. "
        "No time gain is attributed to any corner.",
        "Corrected 26 Nov 2026 (independent audit): registration from cleaned laps; no "
        "interpolation across removed samples. Agreement of the four methods is a sensitivity "
        "check, not four confirmations.",
    ]
    ax.text(0.0, 1.0, "\n".join("\n".join(textwrap.wrap(t, 92, subsequent_indent="   "))
                               if t else "" for t in txt), va="top", fontsize=9.3,
            transform=ax.transAxes, linespacing=1.35)
    ctx.save(fig, "m05_07_integrated_summary.png")


PUBLISH_TABLES = [
    "lap_audit.csv", "cohort_counts.csv", "feasibility_sensitivity.csv", "feasibility.json",
    "verdicts.csv", "contrasts_all_methods.csv", "event_method_spread.csv",
    "downstream_verdicts.csv", "downstream_profiles.csv", "downstream_association.csv",
    "downstream_contrasts_all_methods.csv", "sector_verdicts.csv",
    "sector_verdicts_evolution_adjusted.csv", "track_evolution.csv", "zone_time_summary.csv",
    "zone_time_contrasts.csv", "method_offsets.csv", "method_offsets_by_driver.csv",
    "line_offsets_summary.csv", "m04_lap_in_distribution.csv", "analysis_meta.json",
    "unreliable_samples.csv"]
CORRECTION_TABLES = [   # amendment D (26 Nov 2026): audit evidence and sensitivity checks
    "removal_audit.csv", "registration_change_f1.csv", "gap_audit.csv",
    "bridge_band_summary.csv", "bridge_banded_verdicts.csv", "station_perturbation_sweep.csv",
    "station_perturbation_breaks.csv", "downstream_bracket_cap_sensitivity.csv",
    "verdicts_flagged_laps_excluded.csv", "event_support_summary.csv",
    "original_vs_corrected_long.csv"]


def publish(ctx):
    (CHAPTER / "figures").mkdir(parents=True, exist_ok=True)
    (CHAPTER / "results").mkdir(parents=True, exist_ok=True)
    for f in sorted(ctx.fig_dir.glob("m05_*.png")):
        shutil.copy2(f, CHAPTER / "figures" / f.name)
    for f in PUBLISH_TABLES:
        src = OUT / f
        if f == "lap_audit.csv":
            a = pd.read_csv(src)
            a.drop(columns=[c for c in ("start_utc", "end_utc") if c in a]).to_csv(
                CHAPTER / "results" / f, index=False)
        else:
            shutil.copy2(src, CHAPTER / "results" / f)
    corr = CHAPTER / "results" / "correction"
    corr.mkdir(parents=True, exist_ok=True)
    for f in CORRECTION_TABLES:
        shutil.copy2(OUT / f, corr / f)
    base = pd.read_csv(OUT / "gap_audit_baseline.csv")      # summary only (13k windows)
    base["dt_bin_s"] = pd.cut(base.dt_s, [0.5, 1.0, 1.5, 2.5], right=False).astype(str)
    (base.groupby("dt_bin_s").residual_D_m
     .agg(n="size", median_m="median", sd_m="std",
          p95_abs_m=lambda x: x.abs().quantile(0.95)).reset_index()
     .to_csv(corr / "gap_audit_baseline_summary.csv", index=False))
    print("published ->", CHAPTER)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--publish", action="store_true")
    ap.add_argument("--only", nargs="*", default=None)
    args = ap.parse_args()
    feas = json.loads((OUT / "feasibility.json").read_text())
    if feas["outcome"] == "C":
        raise SystemExit("feasibility gate failed: no M05 study figures are drawn")
    ctx = Ctx()
    want = (lambda k: True) if not args.only else (lambda k: k in args.only)
    for k, f in (("01", fig_audit), ("02", fig_repeat_maps), ("03", fig_overlay),
                 ("04", fig_entry), ("05", fig_exit), ("06", fig_downstream),
                 ("07", fig_summary)):
        if want(k):
            f(ctx)
    if args.publish:
        if args.only:
            raise SystemExit("--publish requires the full figure set")
        publish(ctx)


if __name__ == "__main__":
    main()
