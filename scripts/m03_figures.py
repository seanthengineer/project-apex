"""M03 figures from saved outputs (no recomputation, no network).

Run from the repository root after m03_battle_discovery.py:
    python scripts/m03_figures.py
"""

from __future__ import annotations

import json
import textwrap
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Patch  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "outputs" / "generated" / "m03"

# Reference palette (dataviz skill, light mode): slots 1-3 validate all-pairs.
SURFACE, INK, INK2, MUTED = "#fcfcfb", "#0b0b0b", "#52514e", "#898781"
GRID, AXIS = "#e1e0d9", "#c3c2b7"
AHEAD, BEHIND, THIRD = "#2a78d6", "#eb6834", "#1baf7a"   # advanced / eliminated / extra
BAND_IN, BAND_OUT = "#eef4fc", "#fdf0ea"
DPI = 200

plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 9.5, "text.color": INK,
    "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.titleweight": "bold", "axes.titlesize": 10.5, "axes.titlelocation": "left",
    "axes.spines.top": False, "axes.spines.right": False, "grid.color": GRID,
    "grid.linewidth": 0.8, "legend.frameon": False,
})


def load():
    d = {n: pd.read_csv(OUT / f"{n}.csv") for n in (
        "battles", "segment_classification", "selected_laps", "lap_validity_audit",
        "segment_lap_selection", "segment_conditions", "classification_crosscheck")}
    d["prov"] = json.loads((OUT / "provenance.json").read_text(encoding="utf-8"))
    for c in ("driver_number",):
        for k in ("battles", "segment_classification", "lap_validity_audit"):
            if c in d[k]:
                d[k][c] = d[k][c].astype(str)
    return d


def fmt_time(ms):
    if pd.isna(ms):
        return "no time"
    ms = int(ms)
    return f"{ms // 60000}:{(ms % 60000) // 1000:02d}.{ms % 1000:03d}"


def local(ts, prov):
    off = pd.to_timedelta(prov["gmt_offset"])
    return pd.to_datetime(ts, utc=True, format="ISO8601") + off


def header(fig, title, subtitle):
    """Title and subtitle at fixed distances (inches) from the top edge."""
    h = fig.get_size_inches()[1]
    fig.text(0.012, 1 - 0.12 / h, title, fontsize=14, fontweight="bold", va="top")
    fig.text(0.012, 1 - 0.45 / h, subtitle, fontsize=9.5, color=INK2, va="top")


def footer(fig, prov, extra=""):
    txt = (f"Source: FIA Doc 51 Final Qualifying Classification (official times) · FastF1 "
           f"{prov['fastf1_version']} live-timing metadata (laps, race control; no car or "
           f"position telemetry) · 2026 Azerbaijan GP qualifying, Baku · real timing data, "
           f"development session · Project APEX M03")
    width = int(fig.get_size_inches()[0] * 19)  # ~characters per line at 7.4 pt
    lines = [txt] + (textwrap.wrap(extra, width) if extra else [])
    fig.text(0.012, 0.008, "\n".join(lines), fontsize=7.4, color=MUTED, va="bottom")


def save(fig, name):
    fig.savefig(OUT / name, dpi=DPI)
    plt.close(fig)
    print("saved", OUT / name)


CAT_LABEL = {"A": "A · Pole position", "B": "B · Q3 advancement boundary",
             "C": "C · Q2 advancement boundary", "supplemental": "Supplemental · P2 vs P3"}


# ------------------------------------------------------------------ M03-01 overview

def fig_overview(d):
    b, sel, prov = d["battles"], d["selected_laps"], d["prov"]
    fig = plt.figure(figsize=(13, 7.6))
    header(fig, "M03-01 | Decisive qualifying battles, 2026 Azerbaijan Grand Prix",
           "Three primary boundary battles and one owner-approved supplemental comparison, "
           "identified from independently ranked Q1, Q2 and Q3 official times.")
    ax = fig.add_axes([0.012, 0.07, 0.976, 0.85])
    ax.set_axis_off()
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    rows = b.reset_index(drop=True)
    h = 1 / len(rows)
    notes = {
        "C": "Antonelli was 15th in Q1 (advanced) but set no Q2 time, so he is classified "
             "P16 overall. The Q1 boundary is Q1 rank 16 vs 17: Lawson vs Bortoleto.",
        "B": "Q2 rank 10 vs 11; Colapinto's lap was driven while a yellow showed in marshal "
             "sectors 2-3 (lap stands).",
        "A": "Q3 rank 1 vs 2; both laps finished after the chequered flag, under local "
             "yellows in marshal sectors 4-5 (laps stand).",
        "supplemental": "Adjacent Q3 ranks 2-3 separated by the minimum published "
                        "resolution, 1 ms. Approved explicitly; not a primary category."}
    for i, r in rows.iterrows():
        y0 = 1 - (i + 1) * h
        primary = bool(r["primary"])
        ax.add_patch(FancyBboxPatch((0.005, y0 + 0.012), 0.99, h - 0.024,
                                    boxstyle="round,pad=0,rounding_size=0.012",
                                    fc="#ffffff", ec=GRID if primary else MUTED,
                                    ls="-" if primary else (0, (4, 3)), lw=1))
        cy = y0 + h / 2
        ax.text(0.02, cy + 0.075, CAT_LABEL[r["category"]], fontsize=11.5, fontweight="bold",
                va="center")
        ax.text(0.02, cy + 0.035, r["definition"].split(";")[0], fontsize=8.6, color=INK2,
                va="center")
        ax.text(0.02, cy + 0.005, textwrap.fill(notes[r["category"]], 78), fontsize=8.2,
                color=INK2, va="top", linespacing=1.35)
        for k, (side, col, lab) in enumerate((("a", AHEAD, "ahead"), ("b", BEHIND, "behind"))):
            x = 0.42 + 0.195 * k
            s = sel[(sel.battle_id == r["battle_id"]) & (sel.role == side.upper())].iloc[0]
            ax.add_patch(plt.Rectangle((x, cy - 0.05), 0.006, 0.12, color=col))
            ax.text(x + 0.014, cy + 0.045, f"{r[f'driver_{side}']}", fontsize=13,
                    fontweight="bold", va="center")
            ax.text(x + 0.062, cy + 0.045, f"{r[f'team_{side}']}", fontsize=8.3, color=INK2,
                    va="center")
            ax.text(x + 0.014, cy - 0.003, fmt_time(r[f"time_{side}_ms"]), fontsize=12,
                    va="center", family="monospace")
            ax.text(x + 0.014, cy - 0.04,
                    f"{lab} · {r['segment']} rank {int(r[f'rank_{side}'])} · final P"
                    f"{int(r[f'official_position_{side}'])} · FastF1 lap "
                    f"{int(s['provider_lap_number'])}", fontsize=7.8, color=INK2, va="center")
        ax.text(0.815, cy + 0.06, "official margin, T_behind − T_ahead", fontsize=7.8,
                color=INK2, va="center")
        ax.text(0.815, cy + 0.018, f"+{int(r['margin_ms']):,} ms", fontsize=20,
                fontweight="bold", va="center")
        ax.text(0.815, cy - 0.035,
                f"APEX signed ΔT = T_A − T_B = {int(r['delta_t_ms']):+d} ms\n"
                f"(A = {r['driver_a']}, B = {r['driver_b']}; negative: A faster)",
                fontsize=7.8, color=INK2, va="center", linespacing=1.3)
        ax.text(0.815, cy - 0.08, f"status: {r['status']}\nlap evidence: "
                f"{r['lap_evidence']}", fontsize=7.2, color=MUTED, va="center",
                linespacing=1.25)
    footer(fig, prov, "Two labels for one quantity: the official margin T_behind − T_ahead is "
           "positive; the APEX convention ΔT = T_A − T_B (A = higher-ranked) gives the same "
           "magnitude with a negative sign. Exact integer-ms differences of official times; they "
           "say nothing about where on the lap time was gained or lost.")
    save(fig, "m03_01_battle_overview.png")


# ------------------------------------------------------------------ M03-02 margins

def fig_margins(d):
    b, prov = d["battles"], d["prov"]
    order = ["supplemental", "B", "C", "A"]
    b = b.set_index("category").loc[order].reset_index()
    labels = [f"{CAT_LABEL[c]}\n{a} vs {z}" for c, a, z in zip(b.category, b.driver_a,
                                                               b.driver_b)]
    m = b.margin_ms.astype(int).to_numpy()
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.0),
                                   gridspec_kw=dict(width_ratios=[1.45, 1], wspace=0.08))
    fig.subplots_adjust(left=0.2, right=0.98, top=0.8, bottom=0.17)
    header(fig, "M03-02 | Official margins span three orders of magnitude",
           "Same four margins, two honest linear scales: full range (left) and a "
           "0-10 ms zoom (right). Bars beyond the zoom range are cut and marked.")
    y = np.arange(len(m))
    cols = [THIRD if c == "supplemental" else AHEAD for c in b.category]
    for ax, lim in ((ax1, 900), (ax2, 10)):
        ax.barh(y, np.minimum(m, lim), height=0.5, color=cols, zorder=3)
        ax.set_xlim(0, lim)
        ax.grid(axis="x", zorder=0)
        ax.set_yticks(y, labels if ax is ax1 else [""] * len(y))
        ax.tick_params(axis="y", length=0)
        for yi, v in zip(y, m):
            if v <= lim:
                ax.text(min(v, lim) + lim * 0.012, yi, f"{v} ms", va="center", fontsize=9.5,
                        fontweight="bold")
            else:
                ax.text(lim * 0.985, yi, f"{v} ms  →", va="center", ha="right", fontsize=9,
                        color="#ffffff", fontweight="bold", zorder=4)
    ax1.set_xlabel("Official margin, T_behind − T_ahead (ms) · linear, 0-900 ms")
    ax2.set_xlabel("Zoom: linear, 0-10 ms (bars cut at 10 ms)")
    ax2.axvspan(0, 1, color=GRID, zorder=1)
    ax2.text(1.2, 0.5, "← grey band: 1 ms, the published\n    timing resolution", fontsize=8,
             color=INK2, va="center")
    ax1.set_title("Full scale", fontsize=10)
    ax2.set_title("Zoomed scale (same data)", fontsize=10)
    footer(fig, prov, "Primary battles in blue; owner-approved supplemental comparison in aqua. "
           "Official whole-lap margins are exact to 1 ms; they are not local (sub-lap) time "
           "differences and carry no alignment uncertainty.")
    save(fig, "m03_02_margin_comparison.png")


# ------------------------------------------------------------------ M03-03 ladders

def fig_ladders(d):
    sc, b, prov = d["segment_classification"], d["battles"], d["prov"]
    fig, axes = plt.subplots(1, 3, figsize=(14, 9.4),
                             gridspec_kw=dict(width_ratios=[1, 1, 1], wspace=0.42))
    fig.subplots_adjust(left=0.06, right=0.985, top=0.87, bottom=0.21)
    header(fig, "M03-03 | Q1, Q2 and Q3 classification ladders, each ranked on its own times",
           "Dots: gap to the segment's fastest official time. Blue advanced (Q3: classified "
           "1-10), orange eliminated; ringed drivers are battle participants (exact times shown "
           "for them only).")
    battle_keys = set()
    for _, r in b.iterrows():
        battle_keys |= {(r.segment, r.driver_a), (r.segment, r.driver_b)}
    for ax, seg in zip(axes, ("Q1", "Q2", "Q3")):
        s_all = sc[sc.segment == seg].sort_values("segment_rank")
        s = s_all[s_all.timed.astype(bool)]
        untimed = s_all[~s_all.timed.astype(bool)]
        best = s.time_ms.min()
        n = len(s)
        yy = n - s.segment_rank.to_numpy()
        gap = ((s.time_ms - best) / 1000).to_numpy(dtype=float)
        span = max(gap.max(), 0.5)
        adv = (s.outcome != "eliminated").to_numpy()
        n_adv = int((s_all.outcome != "eliminated").sum())
        if (s_all.outcome == "eliminated").any():
            cut = n - n_adv - 0.5
            ax.axhspan(cut, n, color=BAND_IN, zorder=0)
            ax.axhspan(-1, cut, color=BAND_OUT, zorder=0)
            ax.axhline(cut, color=INK, lw=1.2, ls=(0, (5, 3)), zorder=2)
        ax.scatter(gap, yy, s=46, c=np.where(adv, AHEAD, BEHIND), zorder=3, ec=SURFACE, lw=1.2)
        for g, yv, r in zip(gap, yy, s.itertuples()):
            ring = (seg, r.driver) in battle_keys
            ax.text(-0.02 * span, yv, f"{int(r.segment_rank):>2}  {r.driver}", ha="right",
                    va="center", fontsize=8.6, family="monospace",
                    fontweight="bold" if ring else "normal")
            if ring:
                ax.scatter([g], [yv], s=150, facecolor="none", ec=INK, lw=1.3, zorder=4)
                ax.text(g + 0.055 * span, yv, fmt_time(r.time_ms), fontsize=7.6, va="center",
                        color=INK)
        for k, r in enumerate(untimed.itertuples()):
            ax.text(0.0, -0.12 - 0.06 * k,
                    f"No {seg} time (not on the gap axis):\n{seg} rank {int(r.segment_rank)} "
                    f"{r.driver}, did not run; classified P{int(r.official_position)}",
                    transform=ax.transAxes, fontsize=7.8, color=INK2, va="top",
                    bbox=dict(boxstyle="round,pad=0.3", fc="#f3f3f0", ec=AXIS, lw=0.8))
        if seg == "Q1":
            a = s[s.driver == "ANT"].iloc[0]
            ax.annotate("ANT: 15th in Q1, final P16\n(no Q2 time). Not the Q1 boundary.",
                        xy=((a.time_ms - best) / 1000 + 0.15, n - a.segment_rank),
                        xytext=(2.75, n - a.segment_rank + 1.6), fontsize=7.6, color=INK2,
                        va="center", arrowprops=dict(arrowstyle="-", color=MUTED, lw=0.8))
        ax.set_ylim(-1, n)
        ax.set_yticks([])
        ax.spines["left"].set_visible(False)
        ax.set_xlim(-0.02 * span, span * 1.2)
        ax.set_xlabel(f"Gap to fastest {seg} time (s)")
        ax.grid(axis="x", zorder=0)
        cut_txt = (f"top {n_adv} advance (dashed line)"
                   if (s_all.outcome == "eliminated").any() else "final order")
        ax.set_title(f"{seg} · {len(s_all)} participants\n{cut_txt}", pad=10)
    footer(fig, prov, "Segment rank is computed from that segment's official times only; the "
           "final classification position is never used as a substitute. Drivers without a time "
           "are listed below the axis, never plotted as a zero gap. Exact times are printed only "
           "for battle drivers; the full official classification is not reproduced. Identical "
           "times (none occurred): first set ranks ahead, 2026 F1 Sporting Regulations Sec. B "
           "Iss. 08 Art. B2.4.3(a)(iv).")
    save(fig, "m03_03_classification_ladders.png")


# ------------------------------------------------------------------ M03-04 boundaries

def fig_boundaries(d):
    sc, b, prov = d["segment_classification"], d["battles"], d["prov"]
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.8), gridspec_kw=dict(wspace=0.3))
    fig.subplots_adjust(left=0.07, right=0.98, top=0.8, bottom=0.19)
    header(fig, "M03-04 | The two advancement boundaries and their neighbours",
           "Official segment time relative to the last advancing driver (ms). Negative = faster "
           "than the cut; the dashed line is the advancement boundary.")
    for ax, cat in zip(axes, ("C", "B")):
        r = b[b.category == cat].iloc[0]
        seg = r.segment
        s = sc[(sc.segment == seg) & sc.timed.astype(bool)].sort_values("segment_rank")
        ra = int(r.rank_a)
        w = s[(s.segment_rank >= ra - 4) & (s.segment_rank <= ra + 5)]
        ref = int(r.time_a_ms)
        x = (w.time_ms.astype(int) - ref).to_numpy()
        yv = (ra + 5) - w.segment_rank.to_numpy()
        adv = (w.outcome == "advanced").to_numpy()
        ax.axhspan(yv[adv].min() - 0.5, yv.max() + 0.6, color=BAND_IN, zorder=0)
        ax.axhspan(yv.min() - 0.6, yv[adv].min() - 0.5, color=BAND_OUT, zorder=0)
        ax.axhline(yv[adv].min() - 0.5, color=INK, lw=1.3, ls=(0, (5, 3)), zorder=2)
        ax.hlines(yv, 0, x, color=np.where(adv, AHEAD, BEHIND), lw=2, zorder=3)
        ax.scatter(x, yv, c=np.where(adv, AHEAD, BEHIND), s=60, zorder=4, ec=SURFACE, lw=1.2)
        ax.axvline(0, color=AXIS, lw=1, zorder=1)
        for xi, yi, rw in zip(x, yv, w.itertuples()):
            battle = rw.driver in (r.driver_a, r.driver_b)
            label = (f"{rw.driver} {fmt_time(rw.time_ms)} ({xi:+d} ms)" if battle
                     else f"{rw.driver} ({xi:+d} ms)")
            ax.annotate(label, xy=(xi, yi), xytext=(9 if xi >= 0 else -9, 0),
                        textcoords="offset points", ha="left" if xi >= 0 else "right",
                        va="center", fontsize=8.4, fontweight="bold" if battle else "normal")
        ax.set_yticks(yv, [f"{seg} rank {int(k)}" for k in w.segment_rank])
        ax.tick_params(axis="y", length=0)
        lo, hi = x.min(), x.max()
        ax.set_xlim(lo - 0.45 * (hi - lo), hi + 0.45 * (hi - lo))
        nxt = {"Q1": "Q2", "Q2": "Q3"}[seg]
        ax.set_title(f"{seg} → {nxt} boundary: {r.driver_a} (rank {ra}) vs {r.driver_b} "
                     f"(rank {ra + 1}) · margin {int(r.margin_ms)} ms", fontsize=10)
        ax.set_xlabel(f"Official {seg} time − {r.driver_a}'s {fmt_time(ref)} (ms)")
        ax.text(0.99, 0.97, f"advance to {nxt}", transform=ax.transAxes, ha="right",
                va="top", fontsize=8.5, color=AHEAD, fontweight="bold")
        ax.text(0.99, 0.03, "eliminated", transform=ax.transAxes, ha="right", va="bottom",
                fontsize=8.5, color=BEHIND, fontweight="bold")
        ax.grid(axis="x", zorder=0)
    footer(fig, prov, "Neighbourhoods: Q1 ranks 12-21 of 22; Q2 ranks 6-15 of 16 (ANT, Q2 rank "
           "16, set no Q2 time and is not plotted). Bold: the two battle drivers, with their "
           "exact official times; neighbours are shown by rank and exact relative gap only.")
    save(fig, "m03_04_advancement_boundaries.png")


# ------------------------------------------------------------------ M03-05 lap evidence

def _lap_notes(r) -> str:
    notes = []
    flags = str(r.rc_flags_during_lap) if isinstance(r.rc_flags_during_lap, str) else ""
    for kind in ("YELLOW", "DOUBLE YELLOW"):
        ms = sorted({int(x.rsplit(" ", 1)[1]) for x in flags.split("; ")
                     if x.startswith(f"{kind} IN TRACK SECTOR")})
        if ms:
            notes.append(f"{kind.lower()} MS {', '.join(map(str, ms))}")
    if "CHEQUERED" in flags:
        notes.append("ended after flag")
    if isinstance(r.steward_incidents_during_lap, str) and r.steward_incidents_during_lap:
        notes.append("STEWARDS: yellow-flag infringement noted → no further action")
    return textwrap.fill("; ".join(notes) or "none", 47)


def fig_lap_evidence(d):
    sel, aud, prov = d["selected_laps"], d["lap_validity_audit"], d["prov"]
    seg_sel, cond = d["segment_lap_selection"], d["segment_conditions"]
    fig = plt.figure(figsize=(12, 14.6))
    header(fig, "M03-05 | Which laps decided the battles, and the evidence that they count",
           "Each official segment time is matched to exactly one undeleted FastF1 lap by exact "
           "lap time; the FIA time of day then cross-checks the lap identification.")
    gs = fig.add_gridspec(3, 2, height_ratios=[1.0, 0.62, 1.25], width_ratios=[1, 1.15],
                          left=0.075, right=0.985, top=0.905, bottom=0.09, hspace=0.42,
                          wspace=0.22)
    ax = fig.add_subplot(gs[0, :])
    order = ["RUS", "LEC", "PIA", "COL", "BEA", "LAW", "BOR"]
    drivers = list(dict.fromkeys(sel.driver))
    drivers = [x for x in order if x in drivers] + [x for x in drivers if x not in order]
    aud = aud.copy()
    aud["end_local"] = local(aud.end_utc, prov)
    for _, c in cond.iterrows():
        a, z = local(c.start_utc, prov), local(c.end_utc, prov)
        ax.axvspan(a, z, color=["#f3f3f0", SURFACE][int(c.segment[-1]) % 2], zorder=0)
        ax.text(a + pd.Timedelta(30, unit="s"), len(drivers) - 0.35, c.segment, fontsize=10,
                fontweight="bold", color=INK2)
    for i, drv in enumerate(drivers):
        yv = len(drivers) - 1 - i
        L = aud[(aud.driver == drv) & aud.lap_time_ms.notna()]
        best = L.groupby("segment").lap_time_ms.transform("min")
        push = L.lap_time_ms <= 1.07 * best
        ok = L.valid.astype(bool)
        ax.scatter(L.end_local[push & ok], [yv] * int((push & ok).sum()), s=24, color=MUTED,
                   zorder=3)
        ax.scatter(L.end_local[~push & ok], [yv] * int((~push & ok).sum()), s=11,
                   facecolor="none", ec=AXIS, zorder=2)
        ax.scatter(L.end_local[~ok], [yv] * int((~ok).sum()), marker="x", s=44, color=INK,
                   zorder=3, lw=1.3)
        for _, s in sel[sel.driver == drv].drop_duplicates("provider_lap_number").iterrows():
            t = local(s.lap_end_utc, prov)
            col = AHEAD if (s.role == "A" or s.driver == "LEC") else BEHIND
            ax.scatter([t], [yv], marker="*", s=260, color=col, ec=INK, lw=0.6, zorder=5)
            ax.text(t + pd.Timedelta(25, unit="s"), yv + 0.24,
                    f"lap {int(s.provider_lap_number)} · {s.official_time}", fontsize=8.6)
    ax.set_yticks(range(len(drivers)), drivers[::-1])
    ax.tick_params(axis="y", length=0, labelsize=10)
    ax.set_ylim(-0.6, len(drivers) - 0.1)
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%H:%M", tz=None))
    ax.set_xlabel("Lap completion, circuit local time (UTC+4), 25 Sep 2026")
    ax.grid(axis="x", zorder=0)
    ax.set_title("Lap timeline for the seven battle drivers", pad=34)
    ax.legend(handles=[
        Line2D([], [], marker="*", ls="", ms=13, mfc=AHEAD, mec=INK,
               label="selected lap (blue ahead, orange behind)"),
        Line2D([], [], marker="o", ls="", ms=5, color=MUTED,
               label="valid lap ≤107% of driver's segment best"),
        Line2D([], [], marker="o", ls="", ms=4, mfc="none", mec=AXIS,
               label="valid slower lap (out / cool-down / in)"),
        Line2D([], [], marker="x", ls="", ms=6, color=INK,
               label="deleted (race control or FastF1)")],
        loc="lower left", fontsize=8.4, ncol=2, bbox_to_anchor=(0, 1.0))

    axh = fig.add_subplot(gs[1, 0])
    off = seg_sel.set_time_offset_s.dropna()
    axh.hist(off, bins=np.arange(0, 2.01, 0.1), color=AHEAD, ec=SURFACE, zorder=3)
    axh.axvspan(-2, 2, color=BAND_IN, zorder=0)
    axh.set_xlim(-2.2, 2.2)
    axh.set_xlabel("FastF1 lap end − FIA time of day (s); shaded: ±2 s acceptance")
    axh.set_ylabel("Official segment times")
    axh.set_title(f"Lap identification check: all {len(off)} official times", fontsize=10.5)
    axh.grid(axis="y", zorder=0)

    axx = fig.add_subplot(gs[1, 1])
    axx.set_axis_off()
    axx.text(0, 1, textwrap.fill(
        f"What the offsets show. Each FIA time of day falls {off.min():.2f}–{off.max():.2f} s "
        f"(mean {off.mean():.2f} s) before the end of the matched FastF1 lap, inside the ±2 s "
        "acceptance window, so the matched lap is the one that set the official time.", 62)
        + "\n\n" + textwrap.fill(
        "What they do not show. They do not establish millisecond synchronisation between the "
        "official and telemetry clocks: FIA times of day are printed to the whole second, and "
        "without telemetry the FastF1 session clock is anchored to race-control events only to "
        f"about ±1 s ({prov['session_clock_anchor_pairs']} anchors, spread "
        f"{prov['session_clock_anchor_spread_s']:.3f} s). Official lap times themselves are "
        "exact; only clock placement is approximate.", 62),
        va="top", fontsize=9.2, color=INK, linespacing=1.4)

    axt = fig.add_subplot(gs[2, :])
    axt.set_axis_off()
    t = sel.drop_duplicates(["driver", "segment", "provider_lap_number"]).copy()
    t["battles"] = t.driver.map(sel.groupby("driver").category.apply(
        lambda s: "+".join("S" if c == "supplemental" else c for c in dict.fromkeys(s))))
    cols = ["Driver\n(battle)", "Segment\n· lap", "Official\ntime", "FIA time of day →\n"
            "lap end (Δ s)", "Deleted?\nRC / FastF1", "Track\nstatus", "Tyre",
            "Race-control & steward notes during the lap\n(MS = marshal sector; flag = "
            "chequered flag)"]
    cells = []
    for _, r in t.iterrows():
        cells.append([f"{r.driver} ({r.battles})",
                      f"{r.segment} · {int(r.provider_lap_number)}", r.official_time,
                      f"{local(r.official_set_utc, prov).strftime('%H:%M:%S')} → "
                      f"{local(r.lap_end_utc, prov).strftime('%H:%M:%S')}\n"
                      f"({r.set_time_offset_s:+.2f} s)",
                      f"{'yes' if r.rc_deleted else 'no'} / "
                      f"{'yes' if r.provider_deleted else 'no'}",
                      r.track_status_decoded.replace(", ", ",\n"),
                      f"{r.compound.title()}\n{int(r.tyre_life_laps)} laps", _lap_notes(r)])
    tb = axt.table(cellText=cells, colLabels=cols, loc="upper center", cellLoc="left",
                   colLoc="left", colWidths=[0.1, 0.085, 0.095, 0.17, 0.095, 0.075, 0.07,
                                             0.31])
    tb.auto_set_font_size(False)
    tb.set_fontsize(9.6)
    tb.scale(1, 3.15)
    for (i, j), c in tb.get_celld().items():
        c.set_edgecolor(GRID)
        c.set_facecolor("#ffffff" if i else "#f3f3f0")
        if i == 0:
            c.set_text_props(fontweight="bold", color=INK2)
    p = prov
    axt.set_title(textwrap.fill(
        f"Selected-lap evidence ({len(t)} laps; LEC's Q3 lap serves battles A and S). "
        f"Classification {p['classification_fields_agreeing']}/"
        f"{p['classification_fields_compared']} fields agree with FIA Doc 51; race-control "
        f"deletions matched by incident time {p['rc_deletions_matched']}/"
        f"{p['rc_deletion_messages']}; laps deleted by race control but not flagged by FastF1: "
        f"{p['laps_with_validity_conflict']} (none selected or classification-relevant).", 120),
        fontsize=9.6, loc="left", pad=10)
    footer(fig, prov, "FastF1 lap numbers are provider numbering: race-control messages number "
           "the same laps one higher in this session. Track status 'yellow' can refer to any "
           "part of the circuit; marshal sectors are not timing sectors. A text version of the "
           "evidence table is in the M03 gallery README.")
    save(fig, "m03_05_lap_selection_evidence.png")


# ------------------------------------------------------------------ M03-06 gap context

def fig_gaps(d):
    sc, b, prov = d["segment_classification"], d["battles"], d["prov"]
    fig, ax = plt.subplots(figsize=(13, 5.4))
    fig.subplots_adjust(left=0.08, right=0.98, top=0.8, bottom=0.2)
    header(fig, "M03-06 | How unusual are the battle margins? Adjacent-rank gaps within each "
           "segment", "Every gap between consecutive timed drivers in Q1 (21 gaps), Q2 (14) and "
           "Q3 (9). Official timing differences, not estimated corner-time differences.")
    keys = {}
    for _, r in b.iterrows():
        keys[(r.segment, int(r.rank_b))] = ("S" if r.category == "supplemental"
                                            else r.category)
    segs = ["Q3", "Q2", "Q1"]
    rng = np.random.default_rng(3)
    for k, seg in enumerate(segs):
        s = sc[(sc.segment == seg) & sc.gap_to_previous_ms.notna()]
        g = s.gap_to_previous_ms.astype(int).to_numpy()
        jitter = rng.uniform(-0.12, 0.12, len(g))
        hl = np.array([(seg, int(rk)) in keys for rk in s.segment_rank])
        ax.scatter(np.maximum(g[~hl], 0.7), k + jitter[~hl], s=34, color=MUTED, alpha=0.8,
                   zorder=3, ec=SURFACE, lw=0.8)
        ax.scatter(np.maximum(g[hl], 0.7), np.full(hl.sum(), k), s=120, color=AHEAD, zorder=4,
                   ec=INK, lw=0.8)
        med = np.median(g)
        ax.plot([med, med], [k - 0.3, k + 0.3], color=INK2, lw=1.5, zorder=2)
        ax.text(med, k + 0.33, f"median {med:g} ms", fontsize=7.6, color=INK2,
                ha="center", va="bottom")
        for rk, gv, drv in zip(s.segment_rank[hl], g[hl], s.driver[hl]):
            prev = s[s.segment_rank == rk - 1]
            pd_ = sc[(sc.segment == seg) & (sc.segment_rank == rk - 1)].driver.iloc[0] \
                if prev.empty else prev.driver.iloc[0]
            ax.annotate(f"{keys[(seg, int(rk))]}: {pd_}–{drv} {gv} ms\n(ranks {int(rk) - 1}–"
                        f"{int(rk)})", xy=(max(gv, 0.7), k), xytext=(0, -26),
                        textcoords="offset points", ha="center", va="top", fontsize=7.8,
                        fontweight="bold")
        pct = [(g <= gv).mean() for gv in g[hl]]
        ax.text(1.0, k, "  " + ", ".join(f"{keys[(seg, int(rk))]}: {p:.0%} of gaps ≤ it"
                                          for rk, p in zip(s.segment_rank[hl], pct)),
                transform=ax.get_yaxis_transform(), fontsize=7.5, color=INK2, va="center")
    ax.set_xscale("log")
    ax.set_xlim(0.5, 2000)
    ax.set_xticks([1, 2, 5, 10, 20, 50, 100, 200, 500, 1000],
                  ["1", "2", "5", "10", "20", "50", "100", "200", "500", "1000"])
    ax.set_yticks(range(3), segs)
    ax.set_ylim(-0.75, 2.6)
    ax.set_xlabel("Gap to the next-faster driver in the same segment (ms, log scale; 1 ms "
                  "= timing resolution)")
    ax.grid(axis="x", zorder=0)
    ax.legend(handles=[Patch(color=AHEAD, label="battle gap (A, B, C, S = supplemental)"),
                       Patch(color=MUTED, label="other adjacent gaps")], loc="upper left",
              fontsize=8)
    fig.subplots_adjust(right=0.8)
    footer(fig, prov, "Log scale chosen because gaps span 1-1000 ms; it compresses large gaps. "
           "One session only: these are descriptive context, not a distribution estimate for "
           "other events.")
    save(fig, "m03_06_gap_context.png")


def main():
    d = load()
    fig_overview(d)
    fig_margins(d)
    fig_ladders(d)
    fig_boundaries(d)
    fig_lap_evidence(d)
    fig_gaps(d)


if __name__ == "__main__":
    main()
