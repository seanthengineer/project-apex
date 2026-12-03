"""M09.5C research figures (real telemetry, development analysis).

Battle-level figures A to E use the battle fixed by amendment M09-A1 rule A1.5 (battle A of
the first panel slot, in ledger order, that was analysed and has a cohort); figure C uses the
zone with the largest reference speed drop. Panel-level figures F and G show every session,
battle and use, including limited and unsupported ones.

    python scripts/m09_figures.py          # after m09_panel.py --stage analyse / hypotheses

Built on the M07 figure context (apex.comparison.figures.Ctx: header, caption, team colours,
gap-aware traces). Nothing is recomputed that the M09 tables already hold, except display
resampling, which never bridges removed samples or feed gaps above 0.6 s.
"""

from __future__ import annotations

import json
import pickle
import sys
import textwrap
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import m09_panel as panel  # noqa: E402

from apex.comparison import figures as f7  # noqa: E402
from apex.comparison.figures import (  # noqa: E402
    GRID,
    INK,
    INK2,
    MUTED,
    Ctx,
    _clean_ax,
    _corner_labels,
    _finish,
    _track,
    _zone_bands,
)
from apex.corner_analysis.phases import QUANTITY  # noqa: E402
from apex.corners.registration import METHODS, resample_on_stations  # noqa: E402

plt = f7.plt
FIG = ROOT / "docs" / "research" / "m09" / "figures"
ELIG_COL = {"supported": "#2e6b3a", "conditional": "#8fbf6a", "exploratory": "#e0b84d",
            "prohibited": "#b5483c", "not applicable": "#c9c9c4"}
# alignment outcomes (not eligibility): a blue scale, so they cannot be read as the
# eligibility greens of Figure F (Codex cycle 1, D2)
COMP_COL = {"robust": "#2f5f98", "alignment_sensitive": "#9dbbdc",
            "within_resolution": "#d4d4cf", "reversed": "#7a4f8f", "unsupported": "#ffffff"}
# Recorded gate eligibilities that make a deciding-lap direction Measured, or a repeated-lap
# separation Supported, under publication policy v2.0 (engineering/publication-policy.md).
GATED = ("supported", "conditional")
from m09_manifest import protocol_label  # noqa: E402  (amendments read from the freeze records)

VERSION = protocol_label().removeprefix("M09 ")
UNIT_TXT = {"km/h": "km/h", "gear": "gear", "m": "m"}
FOOT = ("REAL TELEMETRY (FastF1, Formula 1 live-timing archive), development analysis, not "
        "independently validated. Corner and zone time differences are not findings and are "
        "not shown. A minimum-speed location is not a geometric apex. Brake is a binary status "
        f"and throttle is not torque. Project APEX M09 ({VERSION}).")


class M09Ctx(Ctx):
    """M07 context with the M09 caption and output folder."""

    def __init__(self, res, ba, ctx, sid):
        super().__init__(res, ba, dict(ctx, flag_regions=res.tables.get("flag_regions")))
        self.sid = sid
        self.dir = FIG
        self.dir.mkdir(parents=True, exist_ok=True)

    def figure(self, body_h, title, subtitle, foot="", scope: str | None = None):
        """M07 scaffold; the footer names M09 and, for cohort figures, the lap scope."""
        fig, top, bottom = super().figure(body_h, title, subtitle, foot)
        for t in fig.texts:
            if t.get_text().startswith("Source:"):
                s = " ".join(t.get_text().split())
                s = s.replace("Project APEX M07.", f"Project APEX M09 ({VERSION}).")
                if scope:
                    s = s.replace("one lap per driver", scope)
                t.set_text("\n".join(textwrap.wrap(s, 190)))
        return fig, top, bottom

    def _analysed(self, sid, b) -> dict:
        s = json.loads((panel.RES / "sessions" / sid / "summary.json").read_text())
        return (s["battles"][b].get("cohort") or {}).get("analysed_laps") or {}

    def cohort_scope(self, sid, b) -> str:
        n = self._analysed(sid, b)
        return ("every eligible lap of both drivers (" + ", ".join(
            f"{d} {k}" for d, k in n.items()) + " laps)")

    def cohort_laps(self, sid, b) -> dict:
        """Analysed cohort laps per role (A, B)."""
        n = self._analysed(sid, b)
        return {r: int(n.get(self.drv[r], 0)) for r in "AB"}

    def driver_keys(self):
        """Legend handles naming the drivers only (cohort figures)."""
        from matplotlib.lines import Line2D
        return [Line2D([], [], color=self.col[r], lw=6, label=self.drv[r]) for r in "AB"]

    def save(self, fig, name):
        p = self.dir / f"m09_{name}.png"
        fig.savefig(p, dpi=f7.DPI)
        record_text(fig, name)
        plt.close(fig)
        return p


def plain(body_h, title, subtitle, foot=FOOT):
    """Header and caption for panel-level figures."""
    sub = textwrap.wrap(subtitle, 175)
    ft = textwrap.wrap(foot, 190)
    head = 0.55 + 0.19 * len(sub)
    footh = 0.12 + 0.15 * len(ft)
    H = head + body_h + footh
    fig = plt.figure(figsize=(f7.W, H))
    fig.text(0.012, 1 - 0.12 / H, title, fontsize=15, fontweight="bold", color=INK, va="top")
    fig.text(0.012, 1 - 0.5 / H, "\n".join(sub), fontsize=10, color=INK2, va="top",
             linespacing=1.35)
    fig.text(0.012, 0.006, "\n".join(ft), fontsize=7.9, color=MUTED, va="bottom",
             linespacing=1.25)
    return fig, 1 - head / H, footh / H + 0.035


# Every rendered string of every figure, written beside the PNGs as figure_text.json so the
# publication language scan (scripts/m09_wording.py) reads exactly what a reader sees:
# titles, captions, footers, axis labels, legends, annotations and tick labels.
TEXTS: dict[str, list[str]] = {}


def drawn_tick_labels(axis) -> list[str]:
    """Tick labels the drawn axis shows: only ticks inside the view interval are drawn, so a
    tick location outside it (or a pooled tick object with stale text) is not read."""
    lo, hi = sorted(axis.get_view_interval())
    tol = 1e-10 * max(abs(hi - lo), 1.0)
    out = []
    for locs, ticks in ((axis.get_majorticklocs(), axis.get_major_ticks),
                        (axis.get_minorticklocs(), axis.get_minor_ticks)):
        for loc, tick in zip(locs, ticks(len(locs))):
            if lo - tol <= loc <= hi + tol:
                out += [t.get_text() for t in (tick.label1, tick.label2)
                        if t.get_visible() and t.get_text().strip()]
    return out


def record_text(fig, name):
    """Record the visible text of a drawn figure. Tick labels are only set when the figure is
    drawn, and pooled tick objects can hold stale text, so ticks are read from each visible
    axis after drawing (inside its view interval) and every other text object is read
    directly, skipping text that belongs to an invisible axes (review cycle 3 and the closure
    audit, F.3)."""
    from matplotlib.axis import Tick
    from matplotlib.text import Text
    fig.canvas.draw()
    pooled = {id(x) for t in fig.findobj(Tick) for x in (t.label1, t.label2)}
    out = [t.get_text() for t in fig.findobj(Text)
           if id(t) not in pooled and t.get_visible() and t.get_text().strip()
           and (t.axes is None or t.axes.get_visible())]
    for ax in fig.axes:
        if not (ax.get_visible() and ax.axison):
            continue
        for axis in (ax.xaxis, ax.yaxis):
            if axis.get_visible():
                out += drawn_tick_labels(axis)
    TEXTS[f"m09_{name}"] = out


def save(fig, name):
    FIG.mkdir(parents=True, exist_ok=True)
    p = FIG / f"m09_{name}.png"
    fig.savefig(p, dpi=f7.DPI)
    record_text(fig, name)
    plt.close(fig)
    return p


# ------------------------------------------------------------------ selection (A1.5)
def sessions() -> list[tuple[str, str]]:
    st = panel.load_state()
    return [(s, d["session"]) for s, d in st["slots"].items() if d.get("session")]


def table(sid, b, name):
    p = panel.GEN / sid / "tables" / b / f"{name}.csv"
    return pd.read_csv(p) if p.exists() else pd.DataFrame()


def showcase():
    for slot, sid in sessions():
        if len(table(sid, "A", "phase_laps")) and len(table(sid, "A", "cohort_verdicts")):
            return slot, sid
    for slot, sid in sessions():
        if len(table(sid, "A", "phase_laps")):
            return slot, sid
    return None


# ------------------------------------------------------------------ A: full circuit
def method_grid(c: M09Ctx, ps, b):
    """Speed of both laps on the reference grid under every method (display resampling)."""
    out = {}
    for r in "AB":
        key = (c.drv[r], int(c.lap[r]))
        st = ps.stations(b, key)
        hole = c.rem[r] | (np.diff(c.tel[r].car_t) > f7.MAX_DT)
        out[r] = {m: resample_on_stations(st[m], c.v[r], c.grid, max_gap_m=60.0,
                                          removed_after=hole) for m in METHODS}
    return np.array([out["A"][m] - out["B"][m] for m in METHODS])


def fig_a(c: M09Ctx, ps, b, tag):
    dv = method_grid(c, ps, b)
    fin = np.all(np.isfinite(dv), axis=0)
    lo, hi = np.nanmin(dv, axis=0), np.nanmax(dv, axis=0)
    robust = fin & ((lo >= 2.0) | (hi <= -2.0))
    d0 = dv[METHODS.index("D")]
    shown = np.where(robust, d0, np.nan)
    fig, top, bottom = c.figure(
        6.2, "Where the two laps differ in speed, and where the alignment can tell",
        f"{c.pair_line()}. Left: speed difference (method D) on the shared circuit reference. "
        "Centre: only display stations where all four registration methods give a speed for "
        "both laps and agree on a difference of at least 2 km/h in the same direction. Below: "
        "the difference along the lap with the range over the four methods.",
        "The reference line is built from other teams' laps; it is not a measured racing line. "
        "Speed differences at a shared station depend on the registration; the band shows that "
        "dependence. The maps resample the laps on a display grid: they are descriptive and "
        "not gate-qualified measurements (Figure C gives the qualified values). White on the "
        "centre map: a method without a speed, a difference under 2 km/h, or directions that "
        "differ between methods.")
    m = max(5.0, float(np.nanpercentile(np.abs(d0), 98)))
    norm = f7.TwoSlopeNorm(0.0, -m, m)
    h = top - bottom
    axs = [fig.add_axes([0.01 + 0.34 * i, bottom + 0.42 * h, 0.32, 0.56 * h])
           for i in range(2)]
    lc = None
    for ax, val, ttl in ((axs[0], d0, f"Speed difference {c.drv['A']} minus {c.drv['B']} "
                          "(method D)"),
                         (axs[1], shown, "Method-robust display differences only")):
        lc = _track(ax, c, val, c.diff_cmap, norm)
        _corner_labels(ax, c)
        _finish(ax, c)
        ax.set_title(ttl, loc="left", fontsize=9.6)
    cb = fig.add_axes([0.72, bottom + 0.62 * h, 0.24, 0.02])
    fig.colorbar(lc, cax=cb, orientation="horizontal").set_label(
        f"km/h (+: {c.drv['A']} faster; -: {c.drv['B']} faster)", fontsize=8.4)
    share = float(np.mean(robust[fin])) if fin.any() else 0.0
    fig.text(0.72, bottom + 0.9 * h, f"{share:.0%} of display stations with a speed under\n"
             "all four methods are method-robust\n(|dv| >= 2 km/h, one direction)",
             fontsize=9, color=INK2, va="top")
    ax = fig.add_axes([0.06, bottom + 0.05 * h, 0.91, 0.31 * h])
    km = c.grid / 1e3
    ax.fill_between(km, lo, hi, color="#d9d6ee", lw=0, label="range over B, C, D, E-path")
    ax.plot(km, d0, color=INK, lw=1.0, label="method D")
    ax.axhline(0, color=MUTED, lw=0.8)
    for s in (-2, 2):
        ax.axhline(s, color=MUTED, lw=0.6, ls=":")
    _zone_bands(ax, c)
    ax.set_xlim(0, c.L / 1e3)
    ax.set_xlabel("reference distance (km)")
    ax.set_ylabel("speed difference (km/h)")
    ax.legend(loc="lower right", fontsize=8, frameon=False, ncol=2)
    _clean_ax(ax)
    return c.save(fig, f"{tag}_A_full_circuit")


# ------------------------------------------------------------------ B: synchronized traces
def fig_b(c: M09Ctx, ps, b, tag):
    fig, top, bottom = c.figure(
        7.6, "Synchronized telemetry of the deciding laps",
        f"{c.pair_line()}. Speed, throttle, brake status and gear against the shared reference "
        "distance (method D registration); the speed-difference band spans the four methods.",
        "Lines break wherever samples were removed or two samples are more than 0.6 s apart; "
        "nothing is drawn across unobserved data.")
    dv = method_grid(c, ps, b)
    h = top - bottom
    hs = [0.36, 0.2, 0.15, 0.08, 0.13]
    y = top
    axs = []
    for hh in hs:
        y -= hh * h
        axs.append(fig.add_axes([0.06, y + 0.012, 0.91, hh * h - 0.02],
                                sharex=axs[0] if axs else None))
    for r in "AB":
        st = c.st[r] / 1e3
        tel = c.tel[r]
        for blk in c.blocks(r):
            kw = dict(color=c.col[r], ls=c.ls[r], lw=1.3)
            axs[0].plot(st[blk], c.v[r][blk], **kw)
            axs[2].plot(st[blk], tel.throttle_pct[blk], **kw)
            axs[3].step(st[blk], tel.brake[blk].astype(float) + (0.0 if r == "A" else 1.2),
                        where="post", **kw)
            axs[4].step(st[blk], tel.gear[blk], where="post", **kw)
    km = c.grid / 1e3
    axs[1].fill_between(km, np.nanmin(dv, 0), np.nanmax(dv, 0), color="#d9d6ee", lw=0)
    axs[1].plot(km, dv[METHODS.index("D")], color=INK, lw=0.9)
    axs[1].axhline(0, color=MUTED, lw=0.7)
    labels = ["speed (km/h)", "difference A-B (km/h)", "throttle (%)", "brake", "gear"]
    for ax, lab in zip(axs, labels):
        ax.set_ylabel(lab, fontsize=8.6)
        _zone_bands(ax, c, labels=ax is axs[0])
        _clean_ax(ax)
    axs[3].set_yticks([0.5, 1.7], [c.drv["A"], c.drv["B"]], fontsize=7.4)
    from matplotlib.ticker import MaxNLocator
    axs[4].yaxis.set_major_locator(MaxNLocator(integer=True, nbins=4))
    axs[0].legend(handles=c.driver_handles(), loc="lower left", fontsize=8, frameon=False)
    axs[-1].set_xlabel("reference distance (km)")
    axs[0].set_xlim(0, c.L / 1e3)
    for ax in axs[:-1]:
        plt.setp(ax.get_xticklabels(), visible=False)
    return c.save(fig, f"{tag}_B_synchronized_telemetry")


# ------------------------------------------------------------------ C: corner anatomy
EVENTS = (("lift", "final lift"), ("brake_on", "brake on"), ("decel_onset", "deceleration"),
          ("min_speed", "minimum-speed location"), ("pickup", "throttle pickup"),
          ("full_throttle", "full throttle"))


def fig_c(c: M09Ctx, laps, pair, tag):
    z = max(c.zones, key=lambda z: z.v_start_ref_kmh - z.v_min_ref_kmh)
    x1 = (z.exit_ref_m if np.isfinite(z.exit_ref_m) else z.end_m) + 250
    x0, x1 = z.start_m - 60, min(z.end_m, x1)
    fig, top, bottom = c.figure(
        7.4, f"Corner-phase anatomy of Z{z.zone_id}"
        + (f" ({z.name})" if z.name and z.name != f"Z{z.zone_id}" else "")
        + ": the largest reference speed drop",
        f"{c.pair_line()}. Speed, throttle and brake through the zone; below, every event "
        "located under each registration method as its sampling bracket (the event happened "
        "somewhere inside the bar; four bars per driver, top to bottom: B, C, D (solid), "
        "E-path). Right: every A-minus-B comparison of the two deciding laps with its evidence "
        "level. Measured: all four methods agree on the direction (value from method D) or "
        "that no difference exceeds the resolution; Exploratory: the direction holds under "
        "some methods only or the methods disagree (read the sign with that caveat); "
        "Unavailable: the measurement failed its checks or no method gives a paired value, "
        "and it is withheld. The bracketed "
        "envelope spans every method's sampling bracket, so it combines sampling and "
        "registration-method sensitivity; it is not a statistical interval. One lap per "
        "driver: repetition is in Figure E.",
        "Brackets lie between retained samples; bars that differ between methods show "
        "registration uncertainty, not a different driving event. The minimum-speed location "
        "is not a geometric apex.")
    h = top - bottom
    ax = fig.add_axes([0.13, bottom + 0.55 * h, 0.49, 0.43 * h])
    ax2 = fig.add_axes([0.13, bottom + 0.40 * h, 0.49, 0.13 * h], sharex=ax)
    ax3 = fig.add_axes([0.13, bottom + 0.02 * h, 0.49, 0.36 * h], sharex=ax)
    for r in "AB":
        st, tel = c.st[r], c.tel[r]
        for blk in c.blocks(r):
            sel = blk[(st[blk] >= x0) & (st[blk] <= x1)]
            if sel.size < 2:
                continue
            ax.plot(st[sel], c.v[r][sel], color=c.col[r], ls=c.ls[r], lw=1.5)
            ax2.plot(st[sel], tel.throttle_pct[sel], color=c.col[r], ls=c.ls[r], lw=1.1)
            ax2.fill_between(st[sel], 0, tel.brake[sel] * 100, step="post",
                             color=c.col[r], alpha=0.12, lw=0)
    for ref, lab in ((z.entry_ref_m, "reference entry"), (z.exit_ref_m, "reference exit")):
        if np.isfinite(ref):
            for a in (ax, ax2, ax3):
                a.axvline(ref, color=MUTED, lw=0.8, ls="--")
            ax.text(ref, 1.0, f" {lab}", fontsize=7.6, color=MUTED, va="top",
                    transform=ax.get_xaxis_transform())
    lz = laps[laps.zone_id == z.zone_id].set_index(["role", "quantity"])
    yt, yl = [], []
    for i, (q, lab) in enumerate(EVENTS):
        for r in "AB":
            yy = i + (-0.18 if r == "A" else 0.18)
            if (r, q) not in lz.index:
                continue
            row = lz.loc[(r, q)]
            for k, m in enumerate(METHODS):
                lo, hi = row.get(f"low_{m}"), row.get(f"high_{m}")
                if pd.notna(lo) and pd.notna(hi):
                    off = (k - 1.5) * 0.055
                    ax3.plot([lo, hi], [yy + off] * 2, color=c.col[r], lw=2.0,
                             alpha=0.95 if m == "D" else 0.4, solid_capstyle="butt")
        yt.append(i)
        yl.append(lab)
    ax3.set_yticks(yt, yl, fontsize=8.2)
    ax3.set_ylim(len(EVENTS) - 0.5, -0.5)
    ax.set_ylabel("speed (km/h)")
    ax2.set_ylabel("throttle %\n(brake shaded)", fontsize=8)
    ax3.set_xlabel("reference distance (m)")
    ax.set_xlim(x0, x1)
    ax.legend(handles=c.driver_handles(), fontsize=8, frameon=False, loc="lower left")
    for a in (ax, ax2, ax3):
        _clean_ax(a)
    for a in (ax, ax2):
        plt.setp(a.get_xticklabels(), visible=False)
    pz = pair[(pair.zone_id == z.zone_id) & (pair.observation == "measured")]
    pz = pz.rename(columns=lambda col: col.replace("-", "_"))  # delta_E-path -> attribute
    tx = fig.add_axes([0.64, bottom + 0.02 * h, 0.35, 0.96 * h])
    tx.axis("off")
    tx.text(0, 1, "quantity: A-B [envelope over every method's sampling\n   bracket]; evidence "
            "level (policy v2.0) / alignment outcome", fontsize=7.8, fontweight="bold",
            color=INK, va="top")
    for i, r in enumerate(pz.itertuples()):
        level, dd = deciding_lap_entry(r)
        # the minimum sampled speed is the difference of the sampled minima, not a method value
        lab = (f"{r.label} (sampled minima)" if r.quantity == "min_speed_kmh" else r.label)
        tx.text(0, 0.93 - i * 0.068, f"{lab}: {dd}\n   "
                f"{level} / {r.comparison.replace('_', ' ')}", fontsize=7.2,
                color=LEVEL_INK[level], va="top")
    return c.save(fig, f"{tag}_C_corner_anatomy_Z{z.zone_id}")


# Publication policy v2.0 (engineering/publication-policy.md, section 3): the evidence level of a
# deciding-lap comparison, read from the frozen gate record without changing it.
LEVEL_INK = {"Measured": INK, "Exploratory": INK2, "Unavailable": MUTED}


# Every recorded A-minus-B value of a phase_pair row ("delta_E-path" read as "delta_E_path").
DELTA_FIELDS = ("delta", "delta_low", "delta_high", "delta_B", "delta_C", "delta_D",
                "delta_E_path")


def has_paired_value(r) -> bool:
    """True if any registration method gives a paired A-minus-B value for the row."""
    return any(pd.notna(getattr(r, k, np.nan)) for k in DELTA_FIELDS)


def deciding_lap_level(comparison: str, eligibility: str, measurement_status: str,
                       has_value: bool = True) -> str:
    """Measured, Exploratory or Unavailable for one deciding-lap A-minus-B comparison.

    Unavailable  a lap's measurement is disqualified (it failed a required check), or no
                 registration method gives a paired value (release review B1)
    Measured     all four registration methods agree: on a direction (robust, at least
                 conditional) or that no difference exceeds the resolution (within resolution)
    Exploratory  the direction holds under some methods only, a method lacks a value, the
                 methods give opposite directions, or the gate left the row exploratory"""
    if measurement_status == "disqualified" or not has_value:
        return "Unavailable"
    if comparison == "within_resolution" or (comparison == "robust" and eligibility in GATED):
        return "Measured"
    return "Exploratory"


def deciding_lap_entry(r) -> tuple[str, str]:
    """(level, text) for a Figure C row. A signed envelope is printed only where it is a
    measured or exploratory difference; a difference within resolution states no direction."""
    paired = has_paired_value(r)
    level = deciding_lap_level(r.comparison, r.eligibility, r.measurement_status, paired)
    if level == "Unavailable":
        return level, ("withheld (measurement failed its checks)" if paired
                       or r.measurement_status == "disqualified"
                       else "withheld (no paired value under any method)")
    has = pd.notna(r.delta_low) and pd.notna(r.delta_high)
    rng = f"[{r.delta_low:+.1f}, {r.delta_high:+.1f}]" if has else ""
    if r.comparison == "within_resolution":
        res = QUANTITY[r.quantity].resolution if r.quantity in QUANTITY else 0.0
        if has and r.delta_low <= 0 <= r.delta_high:
            return level, f"no resolved difference {rng} {r.unit}"
        return level, f"no difference beyond the {res:g} {r.unit} resolution"
    if r.comparison == "robust" and level == "Measured":
        return level, (f"{r.delta:+.1f} {r.unit} {rng}" if pd.notna(r.delta)
                       else f"{rng} {r.unit}")
    if r.comparison == "reversed":
        return level, f"direction differs between methods {rng} {r.unit}"
    why = {"alignment_sensitive": "resolved under some methods only",
           "unsupported": "a method has no value"}.get(r.comparison, "gate: exploratory")
    return level, f"{rng} {r.unit} ({why})".strip()


# ------------------------------------------------------------------ D: exit to straight
# Downstream cohort contrasts carry no eligibility determination (they are H3 inputs and
# descriptive profiles, counted as "not applicable" in evidence_counts.csv). Under publication
# policy v2.0 a separation under all four methods is an Exploratory repeated observation from
# one session: the marker takes the higher driver's colour and is labelled Exploratory. Review
# cycle 3 (F.2) had withheld the direction under the earlier policy; the closure audit
# confirmed that version, and its history is kept in report section 9.
D_MARKER = {
    "exceeds": (dict(marker="o", s=46, edgecolors=INK, linewidths=0.8),
                "Exploratory: laps separate under all four methods (higher driver's colour; "
                "circle A, square B)"),
    "overlapping": (dict(marker="o", s=42, facecolors="none", edgecolors=INK2),
                    "not separated"),
    "not_judged": (dict(marker="x", s=30, color=MUTED), "not judged"),
}


def downstream_marker(verdict, direction=0, col=None) -> dict:
    """Scatter style for a downstream cohort contrast: a separation takes the colour and role
    marker of the higher driver (A circle for direction > 0, B square for direction < 0), so
    team-mates with similar colours stay distinguishable; anything else is neutral."""
    st = dict(D_MARKER.get(verdict, D_MARKER["not_judged"])[0])
    if verdict == "exceeds":
        role = "A" if direction > 0 else "B" if direction < 0 else None
        st["facecolors"] = (col or {}).get(role, INK) if role else INK
        st["marker"] = "s" if role == "B" else "o"
    return st


def fig_d(c: M09Ctx, sid, b, tag):
    from matplotlib.lines import Line2D
    long = table(sid, b, "downstream_cohort_long")
    ver = table(sid, b, "downstream_cohort_verdicts")
    prof = table(sid, b, "downstream_cohort_profiles")
    if not len(long):
        return None
    zs = sorted(long.zone_id.unique())
    far = int(long.d_m.max())             # the plotted station range, not the protocol maximum
    fig, top, bottom = c.figure(
        5.1, "From corner exit onto the following straight",
        f"{c.pair_line()}. Speed at the reference exit and at stations up to +{far} m after it "
        "(where the straight is long enough), method D, every eligible lap of both drivers in "
        "this one session (thin) and the deciding laps (thick). Markers above each panel: "
        "whether the two drivers' laps separate at that station under all four methods (M05 "
        "rule); panel titles: the M05 profile class of the straight.",
        "Filled marker in a driver's colour: the laps separate under every method and that "
        "driver is higher (Exploratory under publication policy v2.0: a repeated observation in "
        "one session, from station reads that were not passed through the evidence gate); "
        "open: not separated; cross: not judged. Laps share runs, tyre sets and session time, "
        "so a separation is a descriptive repeat, not a p-value. Straight segments only join "
        "the discrete station reads. A higher downstream speed is an observation, not evidence "
        "that the corner exit caused it.", scope=c.cohort_scope(sid, b))
    h = top - bottom
    w = 0.9 / len(zs)
    dk = {r: (c.drv[r], int(c.lap[r])) for r in "AB"}
    for i, zid in enumerate(zs):
        ax = fig.add_axes([0.06 + i * w, bottom + 0.2 * h, w - 0.04, 0.66 * h])
        g = long[(long.zone_id == zid) & (long.method == "D")]
        for (drv, lap), q in g.groupby(["driver", "lap_number"]):
            r = "A" if drv == c.drv["A"] else "B"
            deciding = (drv, int(lap)) == dk[r]
            q = q.sort_values("d_m")
            ax.plot(q.d_m, q.speed_kmh, color=c.col[r], lw=2.4 if deciding else 0.7,
                    alpha=1 if deciding else 0.5, ls=c.ls[r] if deciding else "-")
        v = ver[ver.zone_id == zid] if len(ver) else ver
        for r in v.itertuples():
            ax.scatter([r.d_m], [1.04], transform=ax.get_xaxis_transform(), clip_on=False,
                       **downstream_marker(r.verdict, r.direction, c.col))
        cls = (prof[prof.zone_id == zid].classification.iloc[0]
               if len(prof) and (prof.zone_id == zid).any() else "n/a")
        zname = g.zone.iloc[0] if len(g) else ""
        nm = f" ({zname})" if isinstance(zname, str) and zname and zname != f"Z{zid}" else ""
        ax.set_title(f"Z{zid}{nm}: profile {cls}", fontsize=9.2, pad=14)
        ax.set_xlabel("metres after reference exit")
        if i == 0:
            ax.set_ylabel("speed (km/h)")
            ax.legend(handles=c.driver_handles(), fontsize=8, frameon=False, loc="lower right")
        _clean_ax(ax)
    # the separation key is drawn neutral; its colour in the panels is the higher driver's
    keys = [Line2D([], [], ls="none", label=lab, marker=st["marker"], ms=st["s"] ** 0.5,
                   markerfacecolor=st.get("facecolors", st.get("color", INK2)),
                   markeredgecolor=st.get("edgecolors", st.get("color")))
            for st, lab in D_MARKER.values()]
    fig.legend(handles=keys, loc="lower center", ncol=3, fontsize=7.8, frameon=False,
               bbox_to_anchor=(0.5, bottom - 0.01), title="markers: cohort contrast at a "
               "station (one session)", title_fontsize=7.6)
    return c.save(fig, f"{tag}_D_exit_to_straight")


# ------------------------------------------------------------------ E: repeated laps
def fig_e(c: M09Ctx, sid, b, tag):
    ver = table(sid, b, "cohort_verdicts")
    if not len(ver):
        return None
    desc = sorted(ver.descriptor.unique())
    zs = sorted(ver.zone_id.unique())
    n = c.cohort_laps(sid, b)
    fig, top, bottom = c.figure(
        5.8, "Repeated laps: which differences hold across the drivers' eligible laps",
        f"{c.pair_line()}. Each cell compares the two drivers' eligible laps in this session "
        "that have a usable value (M05 rules, M09 gate): coloured when the lap values separate "
        "under all four registration methods and the gate makes the contrast at least "
        "conditional (colour of the higher driver; value = median A-B), dark grey (sep.) when "
        "they separate without that eligibility, light grey when they overlap, white (n/j) "
        "when not judged. Units: km/h for speeds, gears for gear, reference metres for "
        "locations. Square brackets: laps used, A v B, where a lap has no usable value; round "
        "brackets: laps excluded by the evidence gate.",
        "Laps share runs, tyre sets and session time: separation is a descriptive repeat, not a "
        "p-value, and each contrast is at most conditional (one session).",
        scope=c.cohort_scope(sid, b))
    h = top - bottom
    ax = fig.add_axes([0.2, bottom + 0.08 * h, 0.77, 0.84 * h])
    for i, zid in enumerate(zs):
        for j, d in enumerate(desc):
            r = ver[(ver.zone_id == zid) & (ver.descriptor == d)]
            if not len(r):
                continue
            r = r.iloc[0]
            gated = r.verdict == "exceeds" and r.get("eligibility") in GATED
            if gated:
                col = c.col["A"] if r.direction > 0 else c.col["B"]
                txt = f"{r.delta:+.1f} {UNIT_TXT.get(QUANTITY[d].unit, QUANTITY[d].unit)}"
            elif r.verdict == "exceeds":
                col, txt = INK2, "sep."
            elif r.verdict == "overlapping":
                col, txt = GRID, ""
            else:
                col, txt = "#ffffff", "n/j"
            ax.add_patch(plt.Rectangle((i, j), 0.96, 0.92, facecolor=col, edgecolor=GRID,
                                       lw=0.4))
            used = (int(r.n_a), int(r.n_b)) if pd.notna(r.get("n_a")) and pd.notna(
                r.get("n_b")) else None
            few = used is not None and (used[0] < n["A"] or used[1] < n["B"])
            ex = int(r.get("laps_excluded", 0) or 0)
            ax.text(i + 0.48, j + 0.46, (txt + (f" [{used[0]} v {used[1]}]" if few else "")
                                         + (f" ({ex})" if ex else "")).strip(),
                    ha="center", va="center", fontsize=6.6,
                    color="#ffffff" if r.verdict == "exceeds" else MUTED)
    ax.set_xlim(0, len(zs))
    ax.set_ylim(len(desc), 0)
    ax.set_xticks(np.arange(len(zs)) + 0.48, [f"Z{z}" for z in zs], fontsize=8)
    ax.set_yticks(np.arange(len(desc)) + 0.46, [QUANTITY[d].label for d in desc], fontsize=7.8)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.legend(handles=c.driver_keys(), loc="upper left", bbox_to_anchor=(0, -0.03),
              fontsize=8, frameon=False, ncol=2, title="higher driver", title_fontsize=7.6)
    return c.save(fig, f"{tag}_E_repeated_laps")


# ------------------------------------------------------------------ F, G: panel level
def load_records():
    out = []
    for slot, sid in sessions():
        p = panel.GEN / sid / "records.csv"
        if p.exists():
            out.append(pd.read_csv(p).assign(slot=slot, session=sid))
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


def fig_f(rec):
    r = rec[rec.observation.isin(["measured", "unsupported"])].copy()
    r["eligibility"] = r.eligibility.fillna("not applicable")
    uses = ["speed_at_station", "minimum_speed", "gear_at_station", "event_location"]
    slots = list(dict.fromkeys(r.slot))
    fig, top, bottom = plain(
        6.6, "Measurement integrity across the panel",
        "Top: eligibility of every measured or unsupported per-lap corner measurement (deciding "
        "and cohort laps) by session and analytical use; absent and model-derived rows are not "
        "shown (they are counted in evidence_counts.csv). Bottom left: the target-lap position check of every "
        "analysed lap. Bottom right: the H2 items (one per session, driver, lap, zone and event)"
        ": share whose registration methods disagree beyond their sampling brackets, by local "
        "event speed.",
        FOOT + " Locations are at most conditional because the target-lap diagnostics have "
        "incomplete sensitivity (M08A). The disagreement share is judged against sampling "
        "brackets, which widen with speed (speed x sample interval), so it falls with speed even "
        "for a constant registration offset in metres.")
    h = top - bottom
    w = 0.9 / len(uses)
    ax = None
    for i, u in enumerate(uses):
        ax = fig.add_axes([0.06 + i * w, bottom + 0.55 * h, w - 0.03, 0.41 * h])
        left = np.zeros(len(slots))
        tot = np.array([((r.slot == s) & (r.use == u)).sum() for s in slots], float)
        for e in ("supported", "conditional", "exploratory", "prohibited"):
            v = np.array([((r.slot == s) & (r.use == u) & (r.eligibility == e)).sum()
                          for s in slots], float)
            share = np.divide(v, tot, out=np.zeros_like(v), where=tot > 0)
            ax.barh(slots, share, left=left, color=ELIG_COL[e], label=e, height=0.7)
            left += share
        ax.set_title(f"{u.replace('_', ' ')} (n = {int(tot.sum())})", fontsize=9.0)
        ax.set_xlim(0, 1)
        ax.invert_yaxis()
        if i:
            ax.set_yticklabels([])
        _clean_ax(ax, grid_y=False)
    fig.legend(*ax.get_legend_handles_labels(), loc="upper center", ncol=4, fontsize=8,
               frameon=False, bbox_to_anchor=(0.5, bottom + 0.52 * h))
    loc = r[r.use == "event_location"].drop_duplicates(["session", "driver", "lap"])
    st = loc.checks.str.extract(r"position_target_integrity=(\w+)")[0].fillna("missing")
    ax = fig.add_axes([0.06, bottom + 0.1 * h, 0.4, 0.31 * h])
    left = np.zeros(len(slots))
    for k, col in (("pass", "#2e6b3a"), ("fail", "#b5483c"), ("not_assessed", "#e0b84d"),
                   ("missing", "#c9c9c4")):
        v = np.array([((loc.slot == s) & (st == k)).sum() for s in slots], float)
        ax.barh(slots, v, left=left, color=col, label=k.replace("_", " "), height=0.7)
        left += v
    ax.invert_yaxis()
    ax.set_xlabel("analysed laps")
    ax.set_title("Target-lap position integrity (label-free diagnostics)", fontsize=9.2)
    ax.legend(fontsize=7.6, frameon=False, ncol=4, loc="lower left", bbox_to_anchor=(0, -0.42))
    _clean_ax(ax, grid_y=False)
    ax = fig.add_axes([0.56, bottom + 0.05 * h, 0.41, 0.36 * h])
    h2 = pd.read_csv(panel.RES / "h2_items.csv")          # the H2 population exactly
    slot_of = {sid: s for s, sid in sessions()}
    h2["slot"] = h2.session.map(slot_of)
    bins = np.arange(50, 351, 50)
    for s in slots:
        q = h2[(h2.slot == s) & h2.event_speed_kmh.notna()]
        if not len(q):
            continue
        idx = np.digitize(q.event_speed_kmh, bins)
        x, y = [], []
        for k in range(1, len(bins)):
            sel = idx == k
            if sel.sum() >= 5:
                x.append((bins[k - 1] + bins[k]) / 2)
                y.append(float(q.outcome[sel].mean()))
        ax.plot(x, y, marker="o", ms=3, lw=1.1, label=s)
    ax.set_xlabel("local event speed (km/h)")
    ax.set_ylabel("share beyond brackets")
    ax.set_ylim(0, 1)
    ax.legend(fontsize=7.4, frameon=False, ncol=3)
    ax.set_title("H2 items: disagreement against local speed (bins with >= 5 items)",
                 fontsize=9.2)
    _clean_ax(ax)
    return save(fig, "F_measurement_integrity")


def fig_g():
    p = panel.RES / "hypotheses.json"
    hyp = json.loads(p.read_text())["results"] if p.exists() else {}
    rows = []
    no_use = no_value = 0                 # deciding-lap quantities that are not compared
    for slot, sid in sessions():
        s = json.loads((panel.RES / "sessions" / sid / "summary.json").read_text())
        for b, v in s["battles"].items():
            coh = v.get("cohort") or {}
            pair = table(sid, b, "phase_pair")
            pc = pair.comparison.value_counts() if len(pair) else pd.Series(dtype=int)
            if len(pair):
                off = pair[pair.comparison.isna()]
                has_use = off.quantity.map(lambda q: bool(QUANTITY[q].use))
                no_use += int((~has_use).sum())
                no_value += int(has_use.sum())
            rows.append(dict(slot=slot, session=sid, battle=b, status=v["status"],
                             cohort=coh.get("status", "none"),
                             exceeds=(coh.get("verdicts") or {}).get("exceeds", 0),
                             **{k: int(pc.get(k, 0)) for k in COMP_COL}))
    t = pd.DataFrame(rows)
    fig, top, bottom = plain(
        6.4, "Cross-circuit overview: what each session supports",
        "Left: every battle of every panel session with its M07 status, its compared deciding-lap "
        "quantities by alignment outcome (robust = same direction under all four methods; an "
        "alignment outcome, not an eligibility) and the cohort outcome (contrasts separating "
        f"under all four methods). Not drawn: the {no_use + no_value} deciding-lap quantities "
        f"that are not compared, which are {no_use} model-derived quantities with no evidence "
        f"use (peak deceleration and exit acceleration) and {no_value} event locations where "
        "the event is absent on at least one lap; evidence_counts.csv counts them. Right: the "
        "pre-registered hypotheses with their 95 % cluster-bootstrap intervals; H3 has no "
        "interval because it was not evaluable.",
        FOOT + " P1 to P3 are circuits new to APEX (P2 as a new configuration); P4 to P6 are "
        "new sessions at previously analysed circuits.")
    h = top - bottom
    ax = fig.add_axes([0.21, bottom + 0.1 * h, 0.44, 0.86 * h])
    labels = [f"{r.slot} {r.session.split('_', 1)[1].replace('_Grand_Prix', '')
                         .replace('_', ' ')} {r.battle}" for r in t.itertuples()]
    left = np.zeros(len(t))
    for k, col in COMP_COL.items():
        v = t[k].to_numpy(float)
        ax.barh(labels, v, left=left, color=col, edgecolor="#9a9a96", lw=0.3,
                label=k.replace("_", " "), height=0.72)
        left += v
    for i, r in enumerate(t.itertuples()):
        extra = f", {r.exceeds} separate" if r.cohort not in ("none", "unsupported") else ""
        ax.text(left[i] + 1, i, f"{r.status}; cohort {r.cohort}{extra}", va="center",
                fontsize=7.2, color=INK2)
    ax.invert_yaxis()
    ax.set_xlabel("compared deciding-lap quantities (by alignment outcome)")
    ax.tick_params(axis="y", labelsize=7.6)
    ax.legend(fontsize=7.4, frameon=False, ncol=5, loc="upper left",
              bbox_to_anchor=(-0.35, -0.1))
    ax.set_xlim(0, (max(left) if len(left) else 1) * 1.7)
    _clean_ax(ax, grid_y=False)
    ax = fig.add_axes([0.70, bottom + 0.35 * h, 0.15, 0.5 * h])
    keys = sorted(hyp)
    for i, k in enumerate(keys):
        v = hyp[k]
        if v.get("low") is not None and v.get("high") is not None:
            ax.plot([v["low"], v["high"]], [i, i], color=INK, lw=2)
        if v.get("estimate") is not None:
            ax.plot(v["estimate"], i, "o", color=INK)
        ax.text(1.04, i, f"{k}: {v['verdict']}\n{v['n_class1']} vs {v['n_class0']}\n"
                f"{v['n_clusters']} clusters", va="center", fontsize=7.6,
                transform=ax.get_yaxis_transform(), color=INK)
    ax.axvline(0, color=MUTED, lw=0.8)
    ax.set_yticks([])
    ax.set_ylim(len(keys) - 0.5, -0.5)
    ax.set_xlim(-1, 1)
    ax.set_xlabel("difference in proportions")
    ax.set_title("Hypotheses H1 to H3", fontsize=9.2)
    _clean_ax(ax, grid_y=False)
    return save(fig, "G_cross_circuit")


def main() -> int:
    made = []
    sc = showcase()
    if sc is not None:
        slot, sid = sc
        ps = pickle.loads(panel.ps_path(sid).read_bytes())
        res = ps.battle("A")
        c = M09Ctx(res, res.analysis, ps.context, sid)
        tag = f"{slot}_{sid}"
        laps, pair = table(sid, "A", "phase_laps"), table(sid, "A", "phase_pair")
        made += [fig_a(c, ps, "A", tag), fig_b(c, ps, "A", tag), fig_c(c, laps, pair, tag),
                 fig_d(c, sid, "A", tag), fig_e(c, sid, "A", tag)]
    rec = load_records()
    if len(rec):
        made += [fig_f(rec), fig_g()]
    for p in made:
        if p is not None:
            print(p.relative_to(ROOT))
    (FIG / "figure_text.json").write_text(json.dumps(TEXTS, indent=1, sort_keys=True),
                                          encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
