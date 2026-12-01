"""M08 figure gallery (M08-01 ... M08-12). Development and prospective evidence; one figure
uses planted (synthetic) faults on real laps and says so.

  python scripts/m08_figures.py [names...]

Reads outputs/generated/m08/ (stores, reference, r0_summary, prospective, prospective_summary)
and writes docs/research/m08/figures/. Colours: methods Okabe-Ito as M06 (K0 blue, D
vermillion), line-only variants dashed; screens: original grey, combined green, trim purple.
Every figure carries a footer: evidence status, what it shows, what it does not establish.
"""

from __future__ import annotations

import json
import pickle
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m08_common import GEN, ROOT, load_store  # noqa: E402

from apex.alignment.method_e import integrate_speed  # noqa: E402
from apex.alignment.session import build_session_reference  # noqa: E402
from apex.corners.registration import DEFAULT_CONFIG as CFG  # noqa: E402
from apex.integrity.position import apply_screen, used_samples  # noqa: E402

FIG = ROOT / "docs" / "research" / "m08" / "figures"
FD = GEN / "figdata"
DPI = 200
COL = {"K0": "#0072B2", "D": "#D55E00", "K0-LO": "#0072B2", "D-LO": "#D55E00",
       "D-all": "#000000", "D-leak": "#CC79A7", "none": "#8c8c8c", "combined": "#009E73",
       "trim": "#7b3294", "anchor": "#0072B2", "kinematic": "#D55E00",
       "consensus": "#E69F00"}
DEV = "Real telemetry · development data · FastF1 3.9.2 · not independent validation"
PROS = ("Real telemetry · PROSPECTIVE development sessions (opened after the protocol freeze) · "
        "FastF1 3.9.2 · not validation on the M06 protected panel")
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.alpha": 0.25, "figure.dpi": 150})


def explain(fig, status, shows, cannot, y=0.008):
    fig.text(0.01, y, f"{status}\nShows: {shows}\nDoes not establish: {cannot}", fontsize=6.8,
             color="#333333", ha="left", va="bottom", wrap=True, linespacing=1.35)


def save(fig, name):
    FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / name, dpi=DPI)
    plt.close(fig)
    print("ok", name)


def cached(name, fn):
    FD.mkdir(parents=True, exist_ok=True)
    p = FD / f"{name}.pkl"
    if p.exists():
        return pickle.loads(p.read_bytes())
    v = fn()
    p.write_bytes(pickle.dumps(v))
    return v


# ------------------------------------------------------------------ M08-01
def hockenheim_data():
    st = load_store(2019, "German Grand Prix")
    el = st.eligibility[st.eligibility.eligible & ~st.eligibility.team.isin(
        ["Mercedes", "Red Bull Racing"])]
    keys = [(r.driver, int(r.lap_number)) for r in el.itertuples()]
    from apex.comparison.calibration import seed_first
    keys, _ = seed_first(keys, st)
    raws = [st.laps[k].raw for k in keys]
    ref0, _ = build_session_reference(raws, CFG)
    kept, idx, res = apply_screen(raws, "combined")
    ref1, _ = build_session_reference(kept, CFG)
    laps = {}
    for k in (("HAM", 12), ("LEC", 2), ("KUB", 10), ("HUL", 5)):
        r = st.laps[k].raw
        tg, u, _ = integrate_speed(r, CFG.lag, CFG.dt)
        use = used_samples(r)
        t = r.pos_t[use]
        C = np.concatenate([[0], np.cumsum(np.hypot(np.diff(r.x[use]), np.diff(r.y[use])))])
        U = np.interp(t, tg, u)
        i0 = np.searchsorted(t, r.anchors.t_start)
        laps[k] = dict(t=t - r.anchors.t_start, x=r.x[use], y=r.y[use],
                       drift=(C - C[i0]) - (U - U[i0]),
                       x0=float(np.interp(r.anchors.t_start, r.pos_t, r.x)),
                       y0=float(np.interp(r.anchors.t_start, r.pos_t, r.y)))
    starts = np.array([(np.interp(rw.anchors.t_start, rw.pos_t, rw.x),
                        np.interp(rw.anchors.t_start, rw.pos_t, rw.y)) for rw in raws])
    return dict(ref0=ref0.xy, L0=ref0.length, ref1=ref1.xy, L1=ref1.length, laps=laps,
                starts=starts, flagged=[res[i].flagged for i in range(len(raws))],
                n=len(raws), n_kept=len(kept))


def fig01():
    d = cached("hockenheim", hockenheim_data)
    fig = plt.figure(figsize=(13, 7.2))
    gs = fig.add_gridspec(2, 3, height_ratios=[1, 1], width_ratios=[1.15, 1, 1], left=0.05,
                          right=0.985, top=0.9, bottom=0.17, hspace=0.38, wspace=0.28)
    a = fig.add_subplot(gs[:, 0])
    for k, c in ((("HAM", 12), "#222222"), (("LEC", 2), "#E69F00"), (("KUB", 10), "#D55E00"),
                 (("HUL", 5), "#CC79A7")):
        L = d["laps"][k]
        a.plot(L["x"], L["y"], lw=0.6, color=c, alpha=0.7)
        a.plot(L["x0"], L["y0"], "o", ms=7, mfc=c, mec="white", mew=1.2,
               label=f"{k[0]} lap {k[1]}: position at the official lap start")
    a.scatter(d["starts"][:, 0], d["starts"][:, 1], s=6, color="#8c8c8c", zorder=1,
              label=f"all {d['n']} calibration laps (battle A set)")
    a.set_aspect("equal")
    a.set_title("Where the position feed puts each car at the official lap start", fontsize=10)
    a.set_xlabel("x (m, FastF1 position frame)")
    a.set_ylabel("y (m)")
    a.legend(fontsize=7, loc="upper right")
    b = fig.add_subplot(gs[0, 1:])
    for k, c in ((("HAM", 12), "#222222"), (("LEC", 2), "#E69F00"), (("KUB", 10), "#D55E00"),
                 (("HUL", 5), "#CC79A7")):
        L = d["laps"][k]
        b.plot(L["t"], L["drift"], color=c, lw=1.3, label=f"{k[0]} {k[1]}")
    b.axhline(0, color="#555555", lw=0.8)
    b.set_xlim(-2, 75)
    b.set_xlabel("time since the official lap start (s)")
    b.set_ylabel("position path - speed distance (m)")
    b.set_title("Cumulative disagreement between the two feeds: the position stream is ahead "
                "at the line, then stalls", fontsize=10)
    b.legend(fontsize=7, ncol=4)
    c_ = fig.add_subplot(gs[1, 1])
    r0, r1 = np.vstack([d["ref0"], d["ref0"][:1]]), np.vstack([d["ref1"], d["ref1"][:1]])
    c_.plot(r1[:, 0], r1[:, 1], color=COL["combined"], lw=2.2,
            label=f"after the M08 screen: {d['L1']:,.0f} m")
    c_.plot(r0[:, 0], r0[:, 1], color="#333333", lw=1.0, ls="--",
            label=f"original builder: {d['L0']:,.0f} m (spur at the line)")
    c_.set_aspect("equal")
    c_.set_title("Battle A circuit reference", fontsize=10)
    c_.legend(fontsize=7, loc="lower left")
    c_.set_xlabel("x (m)")
    e = fig.add_subplot(gs[1, 2])
    e.bar(["original", "M08 screen", "published"], [d["L0"], d["L1"], 4574],
          color=[COL["none"], COL["combined"], "#bbbbbb"])
    for i, v in enumerate([d["L0"], d["L1"], 4574]):
        e.text(i, v + 40, f"{v:,.0f} m", ha="center", fontsize=8)
    e.set_ylim(0, 5600)
    e.set_ylabel("reference length (m)")
    e.set_title(f"Length; {d['n'] - d['n_kept']} of {d['n']} laps excluded", fontsize=10)
    fig.suptitle("M08-01  Hockenheim 2019: time-displaced positions, not off-track spikes",
                 fontsize=12, x=0.01, ha="left")
    explain(fig, DEV + " · Hockenheim 2019 Q, M07 battle A calibration set (other teams)",
            "on many laps the position stream already places the car up to ~500 m past the "
            "line at the official start and then stalls; the samples lie ON the circuit, so a "
            "geometric screen cannot see them; the M02 builder seeds its projection at the line "
            "and the refit grows; excluding laps that fail the anchor or kinematic test restores "
            "a reference close to the published 4,574 m.",
            "which feed is wrong in absolute time, or why 2019 Hockenheim is affected; the "
            "published length is a centreline figure, not the driven line (M04).")
    save(fig, "m08_01_hockenheim_mechanism.png")


NICE = {"2019_German_Grand_Prix": "Hockenheim 2019", "2020_Russian_Grand_Prix": "Sochi 2020",
        "2020_Sakhir_Grand_Prix": "Sakhir 2020", "2021_Portuguese_Grand_Prix": "Portimão 2021",
        "2021_Russian_Grand_Prix": "Sochi 2021 (wet)", "2022_French_Grand_Prix": "Paul Ricard 2022",
        "2023_Austrian_Grand_Prix": "Spielberg 2023", "2023_Dutch_Grand_Prix": "Zandvoort 2023",
        "2024_Chinese_Grand_Prix": "Shanghai 2024", "2024_Canadian_Grand_Prix": "Montréal 2024",
        "2024_British_Grand_Prix": "Silverstone 2024", "2024_Abu_Dhabi_Grand_Prix": "Yas Marina 2024",
        "2025_Japanese_Grand_Prix": "Suzuka 2025", "2025_Saudi_Arabian_Grand_Prix": "Jeddah 2025",
        "2026_Australian_Grand_Prix": "Albert Park 2026", "2026_Canadian_Grand_Prix": "Montréal 2026",
        "2026_Azerbaijan_Grand_Prix": "Baku 2026", "2026_Singapore_Grand_Prix": "Marina Bay 2026",
        "2026_Mexico_City_Grand_Prix": "Mexico City 2026",
        "2026_Las_Vegas_Grand_Prix": "Las Vegas 2026"}


def r0name(tag, panel):
    """Session label for the R0 figures; prospective sessions are marked (P)."""
    if panel == "prospective":
        return f"{PNAMES.get(tag, nice(tag))} (P)"
    return nice(tag)


def nice(tag):
    t = tag[:-2] if tag.endswith("_Q") else tag
    return NICE.get(t, t.replace("_", " "))


# ------------------------------------------------------------------ M08-02
def fig02():
    d = pd.read_csv(GEN / "survey" / "laps.csv")
    order = list(dict.fromkeys(d.session))
    fig, ax = plt.subplots(1, 2, figsize=(13, 7), sharey=True)
    fig.subplots_adjust(left=0.14, right=0.985, top=0.88, bottom=0.2, wspace=0.06)
    for a, col, thr, title in ((ax[0], "anchor_dev_m", 50, "Position at the official start or "
                                "finish: distance from the cross-lap consensus point"),
                               (ax[1], "max_drift_m", 100, "Largest speed-position drift over "
                                "a 4 s window (car-feed gaps excluded)")):
        for i, s in enumerate(order):
            v = d.loc[d.session == s, col].dropna().to_numpy()
            jit = (np.random.default_rng(i).random(len(v)) - 0.5) * 0.5
            flag = v > thr
            a.scatter(np.maximum(v[~flag], 0.5), i + jit[~flag], s=4, color="#8c8c8c",
                      alpha=0.5, lw=0)
            a.scatter(v[flag], i + jit[flag], s=12, color="#D55E00", lw=0)
        a.axvline(thr, color="#D55E00", lw=1, ls="--")
        a.text(thr * 1.05, len(order) - 0.4, f"threshold {thr} m", color="#D55E00", fontsize=8)
        a.set_xscale("log")
        a.set_xlabel("metres (log scale)")
        a.set_title(title, fontsize=9.5)
    ax[0].set_yticks(range(len(order)), [nice(s) for s in order], fontsize=8)
    ax[0].invert_yaxis()
    n = len(d)
    k = int((d.flagged_anchor | d.flagged_kinematic | d.flagged_consensus).sum())
    fig.suptitle(f"M08-02  Position-integrity survey: {n:,} eligible laps in 20 development "
                 f"sessions; {k} flagged (orange)", fontsize=12, x=0.01, ha="left")
    explain(fig, DEV + " · every alignment-eligible lap, session-wide screen (descriptive)",
            "clean sessions sit far below both thresholds (anchor at most 22.5 m on 17 sessions;"
            " drift at most 40 m on the 2019-2025 sessions other than Hockenheim); Hockenheim "
            "2019 is affected on a third of its laps; the 2026 feeds have rare start-line "
            "displacements. No lap fails the consensus (off-circuit) test.",
            "that unflagged laps are free of every fault (faults smaller than the thresholds "
            "pass), or which feed is wrong; thresholds were set on these data (development).")
    save(fig, "m08_02_position_survey.png")


# ------------------------------------------------------------------ M08-03
def fig03():
    d = pd.read_csv(GEN / "reference" / "detect.csv")
    fig, ax = plt.subplots(1, 4, figsize=(14, 4.6), sharey=True)
    fig.subplots_adjust(left=0.05, right=0.99, top=0.8, bottom=0.3, wspace=0.08)
    names = {"spike": "single off-circuit sample", "run": "3 off-circuit samples",
             "drift": "10-sample off-circuit ramp", "timewarp": "positions ahead in time "
             "(Hockenheim pattern)"}
    for a, f in zip(ax, ("spike", "run", "drift", "timewarp")):
        g = d[d.fault == f].groupby("size_m")[["anchor", "kinematic", "consensus",
                                               "combined"]].mean()
        for m, ls, lw in (("anchor", "-", 1.2), ("kinematic", "-", 1.2), ("consensus", "-", 1.2),
                          ("combined", "-", 2.6)):
            a.plot(g.index, g[m], ls, lw=lw, marker="o", ms=3.5, color=COL[m],
                   label=m if m != "combined" else "combined (M08 primary)")
        a.axhline(0.95, color="#555555", lw=0.7, ls=":")
        a.set_xscale("log")
        a.set_xticks([10, 25, 50, 100, 200, 400], ["10", "25", "50", "100", "200", "400"])
        a.set_title(names[f], fontsize=9)
        a.set_xlabel("planted size (m)")
    ax[0].set_ylabel("share of faulty laps flagged")
    ax[0].legend(fontsize=7.5, loc="center left")
    ff = d.false_flags.sum() / d.clean_laps.sum()
    fig.suptitle(f"M08-03  Synthetic contamination: detection by fault type and size; false "
                 f"flags on clean laps {d.false_flags.sum()} of {d.clean_laps.sum():,} "
                 f"({ff:.2%})", fontsize=11.5, x=0.01, ha="left")
    explain(fig, "PLANTED faults in real development laps (6 circuits, 30-lap clean sets, 10 "
            "replicates per cell) · development evidence",
            "the screens are complementary: the anchor test is blind to off-circuit faults, the "
            "consensus test is blind to time displacement; their union flags every fault of 100 "
            "m or more and off-circuit faults from 25 m, with no clean lap flagged.",
            "detection of fault types not simulated here (for example slow drifts below the "
            "window threshold), or performance on unopened sessions (P4-P6).")
    save(fig, "m08_03_synthetic_detection.png")


R0S = GEN / "r0_summary"


# ------------------------------------------------------------------ M08-06
def fig06():
    p = pd.read_csv(R0S / "pathways.csv")
    c = p[p["mode"] == "consistent"].copy()
    c["name"] = [r0name(x, pnl) for x, pnl in zip(c.session, c.panel)]
    c = c.sort_values(["panel", "end_moved"], ascending=[False, True])
    fig, ax = plt.subplots(1, 2, figsize=(13, 5.6), gridspec_kw=dict(width_ratios=[1.6, 1]))
    fig.subplots_adjust(left=0.13, right=0.985, top=0.86, bottom=0.25, wspace=0.35)
    y = np.arange(len(c))
    h = 0.2
    for i, (col, lab, colr) in enumerate((("end_moved", "lap end (Time)", "#D55E00"),
                                          ("start_moved", "lap start", "#E69F00"),
                                          ("s1st_moved", "S1 session time (label)", "#0072B2"),
                                          ("s2st_moved", "S2 session time (label)", "#56B4E9"))):
        ax[0].barh(y + (i - 1.5) * h, c[col], height=h, color=colr, label=lab)
    ax[0].set_yticks(y, c.name)
    ax[0].set_xlabel("share of paired laps whose FastF1 field moved")
    ax[0].set_xlim(0, 1.32)
    ax[0].set_xticks(np.arange(0, 1.01, 0.2))
    ax[0].legend(fontsize=7.5, loc="center right")
    ax[0].set_title("Consistent label error (S1T - e, S2T + e), receipt times fixed",
                    fontsize=9.5)
    s = p[p["mode"].isin(["consistent", "s2only", "physical"])].copy()
    s["name"] = [nice(x) for x in s.session]
    for m, colr, mk in (("consistent", "#0072B2", "o"), ("s2only", "#D55E00", "s"),
                        ("physical", "#009E73", "^")):
        g = s[s["mode"] == m]
        frac = (g.pool_cf.fillna(g.calibration_pool_cf) /
                g.pool_std.fillna(g.calibration_pool_std))
        ax[1].scatter(frac, g.cohort_cf / g.cohort_std, color=colr, marker=mk, s=40,
                      label={"consistent": "consistent label error", "s2only": "S2-only "
                             "error (sector sum broken)", "physical": "physical shift (LC2)"}[m])
    ax[1].set_xlim(-0.05, 1.1)
    ax[1].set_ylim(-0.05, 1.1)
    ax[1].set_xlabel("calibration pool kept (counterfactual / standard)")
    ax[1].set_ylabel("scoring cohort kept")
    ax[1].legend(fontsize=7.5, loc="lower right")
    ax[1].set_title("Selection pathway", fontsize=9.5)
    fig.suptitle("M08-06  Where a provider label error travels inside FastF1: boundaries, "
                 "labels and selection", fontsize=12, x=0.01, ha="left")
    explain(fig, DEV + " (P = prospective session, counterfactual run after its frozen "
            "evaluation) · TimingData streams re-parsed by FastF1's own code "
            "(per-lap errors from {±20, ±50, ±150} ms)",
            "a consistent error in the sector VALUES moves the derived lap end on 42 to 83 % "
            "of laps (the S1-receipt candidate S1 + S2T + S3T wins the minimum) and moves "
            "the label with it; an inconsistent error breaks the sector-sum checks and removes "
            "laps from calibration and scoring instead.",
            "how large real provider errors are or how often they occur; whether a moved "
            "boundary changes a prediction (M08-07, M08-08).")
    save(fig, "m08_06_r0_pathways.png")


# ------------------------------------------------------------------ M08-07
def fig07():
    d = pd.read_csv(R0S / "deltas.csv")
    d = d[d["mode"] == "consistent"]
    meths = ("K0", "D", "D-LO", "D-all", "D-leak")
    fig, ax = plt.subplots(2, 5, figsize=(14.5, 6.4), sharex=True)
    fig.subplots_adjust(left=0.06, right=0.99, top=0.86, bottom=0.2, hspace=0.3, wspace=0.32)
    pooled = pd.read_csv(R0S / "absorption_pooled.csv")
    for j, m in enumerate(meths):
        for i, cond in enumerate(("target", "full")):
            a = ax[i, j]
            g = d[d.method == m]
            e = g.e_ms + (np.random.default_rng(j).random(len(g)) - 0.5) * 6
            a.scatter(e, g[f"dur_{cond}"], s=4, alpha=0.35, color=COL[m], lw=0)
            a.plot([-160, 160], [-160, 160], color="#999999", lw=0.7, ls=":")
            a.axhline(0, color="#555555", lw=0.6)
            r = pooled[(pooled["mode"] == "consistent") & (pooled.method == m)
                       & (pooled.cond == cond)]
            if len(r):
                r = r.iloc[0]
                a.set_title(f"{m}: β = {r.beta:+.3f}\n[{r.lo:+.3f}, {r.hi:+.3f}]", fontsize=8.5)
            lim = max(20, float(np.nanquantile(np.abs(g[f"dur_{cond}"]), 0.995)) * 1.1)
            a.set_ylim(-lim, lim)
            if j == 0:
                a.set_ylabel(("target-lap pathway" if cond == "target" else "full pipeline")
                             + "\nprediction change (ms)")
            if i == 1:
                a.set_xlabel("applied label error e (ms)")
    fig.suptitle("M08-07  Counterfactual label errors: does the predicted S1->S2 duration "
                 "follow the label?", fontsize=12, x=0.01, ha="left")
    explain(fig, DEV + " · consistent mode, M06 panel sessions; dotted line = complete "
            "absorption (β = 1); D-all and D-leak are deliberate positive controls",
            "K0 and the label-free D-LO ignore the target lap's own label error; frozen D does "
            "not absorb it proportionally but individual predictions move by hundreds of "
            "milliseconds when FastF1 moves a boundary; rebuilt folds add scatter that is "
            "unrelated to the lap's own error.",
            "the size of real provider errors, or prediction accuracy (that is M08-09).")
    save(fig, "m08_07_r0_absorption.png")


# ------------------------------------------------------------------ M08-08
def fig08():
    s = pd.read_csv(R0S / "absorption_by_session.csv")
    p = pd.read_csv(R0S / "absorption_pooled.csv")
    s = s[(s["mode"] == "consistent") & s.method.isin(["K0", "D", "D-LO", "K0-LO"])]
    fig, ax = plt.subplots(1, 2, figsize=(13, 6.2), sharey=True)
    fig.subplots_adjust(left=0.15, right=0.985, top=0.86, bottom=0.22, wspace=0.05)
    panel = dict(zip(s.session, s.panel)) if "panel" in s else {}
    sess = sorted(s.session.unique(), key=lambda x: (panel.get(x) == "prospective", nice(x)))
    ypos = {x: i for i, x in enumerate(sess + ["POOLED"])}
    off = {"K0": -0.27, "K0-LO": -0.09, "D-LO": 0.09, "D": 0.27}
    for a, cond in zip(ax, ("target", "full")):
        a.axvspan(-0.05, 0.05, color="#009E73", alpha=0.12, lw=0)
        a.axvline(0, color="#555555", lw=0.7)
        for m in ("K0", "K0-LO", "D-LO", "D"):
            g = s[(s.method == m) & (s.cond == cond)]
            yy = [ypos[x] + off[m] for x in g.session]
            a.errorbar(g.beta, yy, xerr=[g.beta - g.lo, g.hi - g.beta], fmt="o", ms=3.5,
                       color=COL[m], mfc="white" if m.endswith("LO") else COL[m], lw=1,
                       label=m)
            r = p[(p["mode"] == "consistent") & (p.method == m) & (p.cond == cond)]
            if len(r):
                r = r.iloc[0]
                a.errorbar([r.beta], [ypos["POOLED"] + off[m]], xerr=[[r.beta - r.lo],
                           [r.hi - r.beta]], fmt="D", ms=6, color=COL[m],
                           mfc="white" if m.endswith("LO") else COL[m], lw=2)
        a.set_xlim(-0.3, 0.6)
        a.set_title({"target": "target-lap pathway (standard folds)",
                     "full": "full pipeline (folds rebuilt)"}[cond], fontsize=10)
        a.set_xlabel("absorption β (prediction change per ms of label error)")
    ax[0].set_yticks(list(ypos.values()), [r0name(x, panel.get(x, "")) for x in sess] +
                     ["POOLED, development (12)"])
    ax[0].invert_yaxis()
    ax[0].legend(fontsize=8, loc="lower right")
    fig.suptitle("M08-08  Absorption of provider label errors by session; green band = "
                 "pre-registered limit |β| ≤ 0.05", fontsize=12, x=0.01, ha="left")
    explain(fig, DEV + " (P = prospective session) · 95 % CIs resample fold teams (sessions) "
            "or circuits (pooled), never laps; consistent mode",
            "per-session and pooled absorption against the frozen limit; a CI that leaves the "
            "band means the limit is not demonstrated, even when the point estimate is small.",
            "anything about the M06 protected panel; the R0 verdict also requires the "
            "prospective confirmation and the independent review (protocol §6.6).")
    save(fig, "m08_08_r0_absorption_forest.png")


# ------------------------------------------------------------------ M08-04
def fig04():
    d = pd.read_csv(GEN / "reference" / "impact.csv")
    d = d[d.fault != "none"].copy()
    fig, ax = plt.subplots(1, 2, figsize=(13, 5.2), sharey=True)
    fig.subplots_adjust(left=0.07, right=0.985, top=0.84, bottom=0.27, wspace=0.06)
    for a, f, title in ((ax[0], "run", "3 off-circuit samples, 300 m"),
                        (ax[1], "timewarp", "positions ahead in time, 400 m")):
        g = d[d.fault == f]
        for j, scr in enumerate(("none", "combined", "trim")):
            for kk, mk in ((1, "o"), (3, "s")):
                x = g[(g.screen == scr) & (g.k == kk)]
                v = np.maximum(x.d_length_m.abs().to_numpy(float), 0.05)
                xx = j + (0.12 if kk == 3 else -0.12) + (np.random.default_rng(j).random(
                    len(v)) - 0.5) * 0.12
                a.scatter(xx, v, marker=mk, s=28, color=COL[scr], alpha=0.85,
                          label=f"{scr}, {kk} faulty lap(s)" if f == "run" else None)
        a.axhline(5, color="#555555", ls=":", lw=0.8)
        a.text(0.55, 6.0, "5 m (gate P2)", fontsize=7.5, ha="left")
        a.set_yscale("log")
        a.set_xticks([0, 1, 2], ["original builder", "M08 screen\n(combined)",
                                 "robust trim\n(25 m)"])
        a.set_title(title, fontsize=10)
    ax[0].set_ylabel("|reference length - clean reference| (m)")
    ax[0].legend(fontsize=7, ncol=3, loc="upper center", bbox_to_anchor=(1.0, -0.2))
    fig.suptitle("M08-04  Reference impact of planted faults in 30-lap calibration sets "
                 "(6 development circuits)", fontsize=12, x=0.01, ha="left")
    explain(fig, "PLANTED faults in real development laps · development evidence",
            "how far the circuit reference moves when one or three calibration laps carry a "
            "fault, for the original builder, the screen and the robust fit (values below "
            "0.05 m are drawn at 0.05 m).",
            "behaviour on fault types that were not planted, or on unopened sessions.",
            y=0.005)
    save(fig, "m08_04_reference_impact.png")


# ------------------------------------------------------------------ M08-05
def fig05():
    d = pd.read_csv(GEN / "reference" / "influence.csv").sort_values("influence_m")
    st = pd.read_csv(GEN / "m07_compare_status.csv")
    st = st[st.event == "german-grand-prix"]
    fig, ax = plt.subplots(1, 2, figsize=(13, 5.4), gridspec_kw=dict(width_ratios=[2.2, 1]))
    fig.subplots_adjust(left=0.07, right=0.985, top=0.85, bottom=0.25, wspace=0.25)
    c = np.where(d.flagged, "#D55E00", "#8c8c8c")
    ax[0].bar(range(len(d)), d.influence_m, color=c)
    ax[0].set_xticks(range(len(d)), [f"{a} {b}" for a, b in zip(d.driver, d.lap_number)],
                     rotation=90, fontsize=5.5)
    ax[0].set_ylabel("reference length change when the lap is removed (m)")
    ax[0].set_title(f"Leave-one-lap-out influence (full set: {d.full_length_m.iloc[0]:,.0f} "
                    "m); orange = flagged by the M08 screen", fontsize=9.5)
    tab = ax[1]
    tab.axis("off")
    rows = [[b, r.published, r.screened, f"{r.reference_screened_m:,.1f}",
             f"{int(r.excluded)}"] for b, r in zip(st.battle, st.itertuples())]
    t = tab.table(cellText=rows, colLabels=["battle", "M07 (published)", "M08 screen",
                                            "reference (m)", "laps excluded"],
                  loc="center", cellLoc="center")
    t.auto_set_font_size(False)
    t.set_fontsize(8.5)
    t.scale(1, 1.8)
    tab.set_title("M07 battles re-run with the screen", fontsize=9.5)
    fig.suptitle("M08-05  Hockenheim 2019: which calibration laps distort the reference, and "
                 "the M07 battles after screening", fontsize=12, x=0.01, ha="left")
    explain(fig, DEV + " · battle A calibration set; M07 published status from the M07 "
            "evidence matrix (amendment A1 rules)",
            "two flagged laps (KUB 10, HUL 5) each account for about 450-485 m of the 495 m "
            "growth when removed alone; most other laps, flagged or not, move the reference by "
            "about 107 m or less. The rule-based screen removes all 29 flagged laps of this set "
            "(a large retention cost) and all three battles then pass the 2 % check (two remain "
            "limited for unrelated telemetry reasons).",
            "that the screened battles are correct at corner level: Hockenheim is a diagnostic "
            "case, not independent evidence of generalisation (protocol P3).")
    save(fig, "m08_05_hockenheim_influence.png")


PSUM = GEN / "prospective_summary"
PNAMES = {"2018_United_States_Grand_Prix_Q": "COTA 2018", "2025_Qatar_Grand_Prix_Q": "Losail 2025",
          "2022_Miami_Grand_Prix_Q": "Miami 2022", "2020_Eifel_Grand_Prix_Q": "Nürburgring 2020",
          "2022_Emilia_Romagna_Grand_Prix_Q": "Imola 2022",
          "2021_Turkish_Grand_Prix_Q": "Istanbul 2021"}


def pn(t):
    return PNAMES.get(t, nice(t))


# ------------------------------------------------------------------ M08-09
def fig09():
    st = pd.read_csv(PSUM / "session_table.csv")
    g = pd.read_csv(PSUM / "gates.csv")
    meths = ["D", "K0", "D-LO", "K0-LO", "D-scr", "K0-scr"]
    w = st.pivot(index="session", columns="method", values="rms").reindex(columns=meths)
    fig, ax = plt.subplots(1, 2, figsize=(13.5, 5.6), gridspec_kw=dict(width_ratios=[1.6, 1]))
    fig.subplots_adjust(left=0.06, right=0.985, top=0.85, bottom=0.27, wspace=0.5)
    x = np.arange(len(w))
    bw = 0.13
    for i, m in enumerate(meths):
        base = m.split("-")[0]
        ax[0].bar(x + (i - 2.5) * bw, w[m], width=bw, color=COL[base],
                  alpha=1.0 if "-" not in m else 0.45,
                  hatch="//" if m.endswith("LO") else ("..") if m.endswith("scr") else None,
                  edgecolor="white", label=m)
    for j, t in enumerate(w.index):
        if not np.isfinite(w.loc[t, "K0"]):
            ax[0].text(j - 0.2, 70, "original folds:\nFoldError,\nall laps failed", ha="center",
                       fontsize=7, color="#555555")
    ax[0].set_xticks(x, [pn(t) for t in w.index])
    ax[0].set_ylabel("S1->S2 duration error, RMS with R-fail (ms, log)")
    ax[0].set_yscale("log")
    ax[0].legend(fontsize=7.5, ncol=3)
    ax[0].set_title("Per circuit (one Q session each); missing bar = every lap failed",
                    fontsize=10)
    t1 = g[g.cand.isin(["K0", "K0 (common success)"])]
    labels = []
    for j, r in enumerate(t1.itertuples()):
        pc = json.loads(r.per_circuit)
        vals = list(pc.values())
        ax[1].scatter(vals, [j] * len(vals), color="#555555", s=18, zorder=3)
        if np.isfinite(r.mean_diff_ms):
            ax[1].errorbar([r.mean_diff_ms], [j + 0.2], xerr=[[r.mean_diff_ms - r.ci_lo_ms],
                           [r.ci_hi_ms - r.mean_diff_ms]], fmt="D", color=COL["K0"], ms=7)
        labels.append(("all laps (R-fail)" if j == 0 else "laps where both succeed")
                      + f"\n{r.verdict}\nK0 lower on {int(r.cand_better)} of "
                      f"{int(r.circuits)}")
    ax[1].axvline(0, color="#555555", lw=0.8)
    ax[1].set_yticks(range(len(labels)), labels, fontsize=8)
    ax[1].set_ylim(-0.6, len(labels) - 0.4)
    ax[1].set_xlabel("RMS(K0) - RMS(D) per circuit (ms)\ndiamond: circuit-weighted mean, 95 % "
                     "circuit bootstrap")
    ax[1].set_title("Gate T1: does K0's advantage replicate?", fontsize=10)
    fig.suptitle("M08-09  Prospective evaluation of the frozen methods on six unopened circuits",
                 fontsize=12, x=0.01, ha="left")
    explain(fig, PROS,
            "withheld S1->S2 duration error of K0 and frozen D on the M06 pipeline, their "
            "label-free line-only variants (hatched) and the position-screened folds (dotted).",
            "corner-level accuracy, or validation on M06's protected panel; six circuits are "
            "six units (the circuit bootstrap cannot be sharper than that).")
    save(fig, "m08_09_prospective_circuits.png")


# ------------------------------------------------------------------ M08-10
def fig10():
    rows = []
    for t in PNAMES:
        p = GEN / "prospective" / t / "scores.csv"
        if p.exists():
            d = pd.read_csv(p)
            rows.append(d[(d["mask"] == "sf")].assign(session=t))
    d = pd.concat(rows)
    d = d[d.fail.fillna("") == ""]
    sess = [t for t in PNAMES if t in set(d.session)]
    fig, ax = plt.subplots(1, len(sess), figsize=(14, 5.2), sharey=True)
    ax = np.atleast_1d(ax)
    fig.subplots_adjust(left=0.06, right=0.99, top=0.84, bottom=0.25, wspace=0.08)
    for a, t in zip(ax, sess):
        for i, m in enumerate(("D", "K0", "D-LO", "K0-LO")):
            v = d[(d.session == t) & (d.method == m)].e_dur.to_numpy(float)
            if not len(v):
                continue
            xx = i + (np.random.default_rng(i).random(len(v)) - 0.5) * 0.5
            a.scatter(xx, v, s=4, alpha=0.4, color=COL[m], lw=0)
            q = np.quantile(v, [0.1, 0.5, 0.9])
            a.plot([i - 0.3, i + 0.3], [q[1]] * 2, color="black", lw=1.4)
            a.plot([i, i], [q[0], q[2]], color="black", lw=0.8)
        a.axhline(0, color="#555555", lw=0.6)
        a.set_xticks(range(4), ["D", "K0", "D-LO", "K0-LO"], fontsize=8)
        a.set_title(pn(t), fontsize=9.5)
        if not len(d[(d.session == t) & d.method.isin(["D", "K0", "D-LO", "K0-LO"])]):
            a.text(1.5, 0, "original folds failed\n(FoldError): no successful\nlap on these "
                   "methods;\nscreened results in M08-09", ha="center", va="center",
                   fontsize=8, color="#555555")
    ax[0].set_ylabel("duration error per lap (ms; successful laps only)")
    ax[0].set_ylim(-400, 400)
    fig.suptitle("M08-10  Prospective per-lap error distributions (bar = median, line = "
                 "10th-90th percentile)", fontsize=12, x=0.01, ha="left")
    explain(fig, PROS + " · failed laps are not shown (they enter the RMS through R-fail)",
            "the spread and bias of each method's per-lap duration error on every circuit; "
            "points beyond ±400 ms are clipped from view, not from the analysis.",
            "a per-lap uncertainty for any single battle (laps share drivers, cars and the "
            "session clock).")
    save(fig, "m08_10_prospective_distributions.png")


# ------------------------------------------------------------------ M08-11
def fig11():
    s = json.loads((PSUM / "summary.json").read_text())
    cov = pd.Series(s["coverage_k0"])
    m06 = ROOT / "docs/research/m06/results/cross_circuit/g2_bands.csv"
    fig, ax = plt.subplots(figsize=(11, 5))
    fig.subplots_adjust(left=0.16, right=0.98, top=0.86, bottom=0.27)
    ax.axvspan(0.90, 0.98, color="#009E73", alpha=0.15, lw=0)
    names = [pn(t) for t in cov.index]
    ax.scatter(cov.values, range(len(cov)), color=COL["K0"], s=45, zorder=3,
               label="prospective (frozen F2 band)")
    ax.axvline(float(cov.mean()), color=COL["K0"], ls="--", lw=1,
               label=f"prospective circuit-weighted {cov.mean():.3f}")
    if m06.exists():
        g = pd.read_csv(m06)
        col = [c for c in g.columns if "coverage" in c.lower()]
        if col:
            ax.axvline(0.948, color="#555555", ls=":", lw=1,
                       label="M06 development, nested LOCO: 0.948")
    ax.set_yticks(range(len(cov)), names)
    ax.set_xlim(0.85, 1.0)
    ax.set_xlabel("share of K0 duration errors with |e| ≤ 2σ (frozen F2 band; failed laps enter "
                  "at their R-fail penalty error)")
    ax.legend(fontsize=8, loc="lower left")
    fig.suptitle("M08-11  Is M06's frozen uncertainty band calibrated on unopened circuits? "
                 "(gate T3; green = [0.90, 0.98])", fontsize=11.5, x=0.01, ha="left")
    explain(fig, PROS + " · band σ² = σ_m²(1/q₁² + 1/q₂²), σ_m = 2.4283 m, σ_t = 0 (M06 F2, "
            "frozen), q = K0's own crossing rate · corrected under amendment A3 (first "
            "analysis used 1.96σ: 0.954)",
            "per-circuit and circuit-weighted coverage on the five circuits with working original "
            "folds. COTA 2018 is absent: its original folds failed, so R-fail removes its laps "
            "(counting them as uncovered would give 0.796 over six sessions).",
            "the uncertainty of any corner-level time; coverage at sector level says nothing "
            "inside the sector (M06 §8.5).")
    save(fig, "m08_11_band_coverage.png")


# ------------------------------------------------------------------ M08-12
def fig12():
    rows = []
    for t in PNAMES:
        p = GEN / "prospective" / t / "scores.csv"
        if p.exists():
            d = pd.read_csv(p)
            rows.append(d[d["mask"] == "sf"].assign(session=t))
    d = pd.concat(rows)
    f = d.fail.fillna("").astype(str)

    def cat(x):
        if not x:
            return None
        if "fold failure" in x:
            return "fold / reference failure"
        if "outside the reconstructed" in x:
            return "anchor outside cleaned coverage"
        if "R-cross" in x:
            return "R-cross failure"
        if "line-only" in x:
            return "no line-only lap"
        return "other"
    d["category"] = [cat(x) for x in f]
    ff = d.dropna(subset=["category"])
    ret = pd.read_csv(PSUM / "retention.csv", index_col=0)
    fig, ax = plt.subplots(1, 2, figsize=(14, 5.6), gridspec_kw=dict(width_ratios=[1.7, 1]))
    fig.subplots_adjust(left=0.06, right=0.985, top=0.85, bottom=0.3, wspace=0.25)
    meths = ["D", "K0", "D-LO", "K0-LO", "D-scr", "K0-scr"]
    cats = ["fold / reference failure", "anchor outside cleaned coverage", "R-cross failure",
            "no line-only lap", "other"]
    cc = dict(zip(cats, ["#7b3294", "#D55E00", "#E69F00", "#56B4E9", "#8c8c8c"]))
    sess = [t for t in PNAMES if t in set(d.session)]
    bottoms = np.zeros(len(sess) * len(meths))
    xs = np.arange(len(sess) * len(meths))
    for c in cats:
        h = [((ff.session == t) & (ff.method == m) & (ff.category == c)).sum() /
             max(1, ((d.session == t) & (d.method == m)).sum()) for t in sess for m in meths]
        ax[0].bar(xs, h, bottom=bottoms, color=cc[c], label=c, width=0.85)
        bottoms += np.array(h)
    for i in range(1, len(sess)):
        ax[0].axvline(i * len(meths) - 0.5, color="#bbbbbb", lw=0.8)
    ax[0].set_xticks(xs, meths * len(sess), rotation=90, fontsize=7)
    for i, t in enumerate(sess):
        ax[0].text(i * len(meths) + 2.5, 1.02, pn(t), ha="center", fontsize=8)
    ax[0].set_ylim(0, 1.1)
    ax[0].set_ylabel("share of cohort laps that failed")
    ax[0].legend(fontsize=7.5, loc="center right", bbox_to_anchor=(1.0, 0.5))
    r = ret.reindex(sess)
    ax[1].barh(range(len(sess)), r.max_fold_excluded_frac, color=COL["combined"])
    for i, v in enumerate(r.max_fold_excluded_frac):
        ax[1].text(min(v, 0.3) + 0.006, i, f"{100 * v:.1f} %", va="center", fontsize=8)
    ax[1].axvline(0.05, color="#D55E00", ls="--", lw=1)
    ax[1].text(0.052, len(sess) - 0.5, "P4 limit 5 %", color="#D55E00", fontsize=8)
    ax[1].set_yticks(range(len(sess)), [pn(t) for t in sess])
    ax[1].invert_yaxis()
    ax[1].set_xlabel("largest share of a fold's calibration laps excluded")
    ax[1].set_title("Screen retention (gate P4)", fontsize=10)
    fig.suptitle("M08-12  Failure anatomy on the prospective circuits, and what the screen "
                 "removed", fontsize=12, x=0.01, ha="left")
    explain(fig, PROS,
            "every failed prediction classified by cause (protocol §9), per method and circuit, "
            "and the share of calibration laps the position screen excluded.",
            "whether a screened lap was truly faulty (no ground truth on real data); the cause "
            "categories are rule-based, not inspected lap by lap.")
    save(fig, "m08_12_failures_and_retention.png")


# ------------------------------------------------------------------ M08-13 (schematic)
def fig13():
    from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
    fig, ax = plt.subplots(figsize=(14, 7.6))
    fig.subplots_adjust(left=0.01, right=0.99, top=0.9, bottom=0.17)
    ax.set_xlim(0, 14)
    ax.set_ylim(0, 8)
    ax.axis("off")
    EX, CF, UN = "#009E73", "#0072B2", "#D55E00"
    box = {}

    def b(k, x, y, txt, col, w=2.5, h=0.9):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.04", fc="white",
                                    ec=col, lw=2))
        ax.text(x + w / 2, y + h / 2, txt, ha="center", va="center", fontsize=7.6, wrap=True)
        box[k] = (x, y, w, h)

    def a(k1, k2, col="#555555", rad=0.0, vertical=False):
        x1, y1, w1, h1 = box[k1]
        x2, y2, w2, h2 = box[k2]
        if vertical:            # bottom centre of k1 to top centre of k2 (same column)
            p0, p1 = (x1 + w1 / 2, y1), (x2 + w2 / 2, y2 + h2)
        else:                   # right edge of k1 to left edge of k2
            p0, p1 = (x1 + w1, y1 + h1 / 2), (x2, y2 + h2 / 2)
        ax.add_patch(FancyArrowPatch(p0, p1, arrowstyle="-|>", mutation_scale=12, color=col,
                                     lw=1.3, connectionstyle=f"arc3,rad={rad}",
                                     shrinkA=2, shrinkB=2))
    W = 2.3
    b("val", 0.2, 6.0, "provider sector VALUES\nS1T, S2T, S3T", "#333333", w=W)
    b("rcv", 0.2, 2.6, "message RECEIPT times\n(S1, S2, S3, lap count)", "#333333", w=W)
    b("end", 3.2, 6.0, "lap end = earliest of lap count |\nS3 rcv | S2 rcv + S3T |\nS1 rcv + S2T + S3T (complete inputs)",
      EX,
      w=W, h=1.0)
    b("chain", 3.2, 4.3, "LapTime chain, both ways\n(start = previous end)", EX, w=W)
    b("sst", 3.2, 2.6, "S1ST, S2ST = receipt or\nprevious end + S1T (+S2T)", EX, w=W)
    b("acc", 3.2, 0.9, "IsAccurate: sector sum\nand end gaps = LapTime", EX, w=W)
    b("align", 6.2, 6.0, "_align_laps\n(gap to leader)", UN, w=W)
    b("slice", 6.2, 4.3, "start/finish anchors and\ntelemetry window", CF, w=W)
    b("label", 6.2, 2.6, "label = S2ST - S1ST\n(kept if = S2T, 1 ms)", CF, w=W)
    b("cohort", 6.2, 0.9, "cohort and calibration\neligibility", CF, w=W)
    b("anch", 9.2, 4.3, "predictor inputs (interior\nfields masked AFTER this)", CF, w=W)
    b("fold", 9.2, 2.6, "fold references, line\nstations (other teams)", CF, w=W)
    b("score", 9.2, 0.9, "scored error and\nR-fail penalty (not isolated)", UN, w=W)
    b("pred", 12.2, 3.45, "K0 / D\nprediction", "#333333", w=1.6, h=1.0)
    a("val", "end")
    a("rcv", "end", rad=0.25)
    a("val", "sst", rad=0.2)
    a("rcv", "sst")
    a("val", "acc", rad=0.35)
    a("end", "chain", vertical=True)
    a("chain", "sst", vertical=True)
    a("end", "align")
    a("chain", "slice")
    a("sst", "label")
    a("acc", "cohort")
    a("slice", "anch")
    a("label", "fold")
    a("cohort", "fold", rad=0.15)
    a("label", "score", rad=-0.15)
    a("anch", "pred")
    a("fold", "pred")
    a("pred", "score", rad=-0.35)
    for col, t in ((EX, "demonstrated by a parser fixture (tests/integrity/test_fastf1_pathways.py)"),
                   (CF, "stage reached by the counterfactual runs (β, controls)"),
                   (UN, "reachable but not isolated by a test")):
        ax.plot([], [], color=col, lw=4, label=t)
    ax.legend(loc="upper right", fontsize=8, frameon=True)
    fig.suptitle("M08-13  Where a provider timing-label error can travel (FastF1 3.9.2 and the "
                 "M06 pipeline)", fontsize=12, x=0.01, ha="left")
    explain(fig, "SCHEMATIC of code paths, not data · FastF1 3.9.2 _api._laps_data_driver, "
            "_align_laps, core._load_laps_data, _check_lap_accuracy; APEX masking, cohort, "
            "folds and scoring",
            "the main audited routes by which a sector value or an interior receipt time "
            "reaches a lap boundary, a flag, a label, a fold or a score, and how each was tested.",
            "that no other route exists; further routes found by review are listed in report "
            "§6.1 (rows 12, 22-27) and are not drawn.")
    save(fig, "m08_13_r0_pathway_map.png")


FIGS = {"13": fig13, "01": fig01, "02": fig02, "03": fig03, "04": fig04, "05": fig05, "06": fig06,
        "07": fig07, "08": fig08, "09": fig09, "10": fig10, "11": fig11, "12": fig12}

if __name__ == "__main__":
    for n in (sys.argv[1:] or FIGS):
        FIGS[n]()
