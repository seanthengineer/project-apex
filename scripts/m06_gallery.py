"""M06 figure gallery, M06-09 to M06-19 (development evidence; one synthetic demonstration).

  python scripts/m06_gallery.py

Reads outputs/generated/m06/{figdata,analysis_v2,sessions_v2,followup,superseded,analysis};
writes docs/research/m06/figures/. Reconstructed stations and reference lines are model outputs
(LOTO fold reference fitted from other teams' laps), never measured racing lines.
Colours: methods Okabe-Ito (scripts/m06_figures.COL); speed violet, throttle amber, brake
near-black (the measurement scales in the project instructions); drivers by official live-timing team colour.
"""

from __future__ import annotations

import json
import pickle
import sys
from pathlib import Path

import matplotlib
import matplotlib.ticker

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.collections import LineCollection  # noqa: E402
from matplotlib.colors import BoundaryNorm, ListedColormap  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m06_figures import COL, FIG, G  # noqa: E402  (also sets the shared rcParams)

from apex.corners.style import COLOUR_SOURCE_2025, pair_style  # noqa: E402

FD, A2, FU, V2 = G / "figdata", G / "analysis_v2", G / "followup", G / "sessions_v2"
DPI = 200
SPEED_BANDS = ListedColormap(["#d9cdee", "#9473c9", "#4b1d86"])     # slow, medium, fast
SPEED_NORM = BoundaryNorm([0, 150, 250, 400], 3)
THR, BRK, GEAR, MISS = "#c98a00", "#1f1f1f", "#6b6b6b", "#d62728"
DEV = ("Real telemetry · development data (LOTO, same-session calibration fleet) · FastF1 3.9.2 "
       "· not independent validation")
SYN = "SYNTHETIC DEMONSTRATION on a real recorded speed profile · not a measurement"
NAMES = {"2025_Japanese_Grand_Prix_Q": "Suzuka 2025", "2026_Azerbaijan_Grand_Prix_Q": "Baku 2026",
         "2026_Las_Vegas_Grand_Prix_Q": "Las Vegas 2026",
         "2026_Singapore_Grand_Prix_Q": "Marina Bay 2026", "2020_Russian_Grand_Prix_Q": "Sochi 2020",
         "2020_Sakhir_Grand_Prix_Q": "Sakhir 2020", "2021_Portuguese_Grand_Prix_Q": "Portimão 2021",
         "2022_French_Grand_Prix_Q": "Paul Ricard 2022",
         "2025_Saudi_Arabian_Grand_Prix_Q": "Jeddah 2025",
         "2026_Australian_Grand_Prix_Q": "Albert Park 2026",
         "2026_Canadian_Grand_Prix_Q": "Montréal 2026",
         "2026_Mexico_City_Grand_Prix_Q": "Mexico City 2026"}
SIX = ["D", "K0", "K1b", "K1c", "E-path", "E-dist"]


def explain(fig, status, shows, cannot, y=0.008):
    fig.text(0.01, y, f"{status}\nShows: {shows}\nDoes not establish: {cannot}", fontsize=6.8,
             color="#333333", ha="left", va="bottom", wrap=True, linespacing=1.35)


def save(fig, name):
    fig.savefig(FIG / name, dpi=DPI)
    plt.close(fig)
    print("ok", name)


def fd(tag):
    return json.loads((FD / f"{tag}.json").read_text())


def ref_xy(rec, s):
    s = np.mod(np.asarray(s, float), rec["length"])
    rs = np.r_[rec["ref_s"], rec["length"]]
    rx = np.r_[rec["ref_x"], rec["ref_x"][0]]
    ry = np.r_[rec["ref_y"], rec["ref_y"][0]]
    return np.interp(s, rs, rx), np.interp(s, rs, ry)


def lap_speed_at(rec, lap, s):
    st = np.asarray(lap["car_station"], float)
    v = np.asarray(lap["speed_kmh"], float)
    ok = np.isfinite(st)
    st, v = np.mod(st[ok], rec["length"]), v[ok]
    o = np.argsort(st)
    return np.interp(np.mod(s, rec["length"]), st[o], v[o], period=rec["length"])


def draw_line_marker(ax, rec, s, label, size):
    x, y = ref_xy(rec, [s - 20, s + 20])
    tx, ty = x[1] - x[0], y[1] - y[0]
    nx, ny = -ty, tx
    n = np.hypot(nx, ny) or 1
    cx, cy = ref_xy(rec, [s])
    ax.plot([cx[0] - nx / n * size, cx[0] + nx / n * size],
            [cy[0] - ny / n * size, cy[0] + ny / n * size], color="#111111", lw=2.2, zorder=5)
    ax.annotate(label, (cx[0] + nx / n * size, cy[0] + ny / n * size), fontsize=7,
                xytext=(3, 3), textcoords="offset points", zorder=6,
                bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="#999999", lw=0.5))


# --------------------------------------------------------------------------- M06-09
def fig09_atlas():
    tags = ["2025_Japanese_Grand_Prix_Q", "2026_Azerbaijan_Grand_Prix_Q",
            "2026_Las_Vegas_Grand_Prix_Q", "2026_Singapore_Grand_Prix_Q"]
    fig, axes = plt.subplots(2, 2, figsize=(8.2, 8.0))
    for ax, tag in zip(axes.ravel(), tags):
        rec = fd(tag)
        lap = rec["lap"]
        s = np.r_[rec["ref_s"], rec["length"]]
        x, y = ref_xy(rec, s)
        v = lap_speed_at(rec, lap, s)
        pts = np.column_stack([x, y]).reshape(-1, 1, 2)
        lc = LineCollection(np.concatenate([pts[:-1], pts[1:]], axis=1), cmap=SPEED_BANDS,
                            norm=SPEED_NORM, linewidths=4.2, capstyle="round")
        lc.set_array(0.5 * (v[:-1] + v[1:]))
        ax.add_collection(lc)
        size = 0.035 * max(np.ptp(x), np.ptp(y))
        for st, nm, q in ((1.0, "start/finish", None), (rec["s1"], "S1", lap["q_s1"]),
                          (rec["s2"], "S2", lap["q_s2"])):
            draw_line_marker(ax, rec, st, nm + ("" if q is None else f" · {q * 3.6:.0f} km/h"),
                             size)
        x0, y0 = ref_xy(rec, [0.0, 60.0])
        ax.annotate("", xy=(x0[1], y0[1]), xytext=(x0[0], y0[0]),
                    arrowprops=dict(arrowstyle="-|>", color="#111111", lw=1.2))
        ax.set_aspect("equal")
        ax.autoscale_view()
        ax.set_xticks([])
        ax.set_yticks([])
        for sp in ax.spines.values():
            sp.set_visible(False)
        bx = ax.get_xlim()[0] + 0.03 * np.ptp(ax.get_xlim())
        by = ax.get_ylim()[0] + 0.03 * np.ptp(ax.get_ylim())
        ax.plot([bx, bx + 500], [by, by], color="#111111", lw=2)
        ax.text(bx + 250, by + 0.03 * np.ptp(ax.get_ylim()), "500 m", ha="center", fontsize=7)
        ax.set_title(f"{NAMES[tag]} · reference {rec['length']:.0f} m · lap: {lap['driver']} "
                     f"lap {lap['lap_number']}", fontsize=8)
    handles = [Patch(color=SPEED_BANDS(i), label=lab) for i, lab in
               enumerate(["slow < 150 km/h", "medium 150–250 km/h", "fast > 250 km/h"])]
    fig.legend(handles=handles, loc="upper center", ncol=3, frameon=False, fontsize=8,
               bbox_to_anchor=(0.5, 0.935))
    fig.suptitle("M06-09  Circuit atlas: where the official timing lines sit, and how fast cars "
                 "cross them", fontsize=10, y=0.985)
    explain(fig, DEV + ". Geometry: the LOTO reference fitted from other teams' FastF1 position "
            "samples (a reconstructed centre path, not a measured racing line). Speed: one "
            "representative cohort lap (median |K0 error|), mapped to the reference by K0.",
            "timing lines S1 and S2 can sit on fast straights (Suzuka, Marina Bay) or in slower "
            "street sections (Baku, Las Vegas); a 1 m station error costs 1/v seconds at a line, so slow "
            "lines are harder.",
            "the exact physical line position (stations are estimated from timing data), or any "
            "driver's racing line.")
    fig.tight_layout(rect=(0, 0.075, 1, 0.92))
    save(fig, "m06_09_circuit_atlas.png")


# --------------------------------------------------------------------------- M06-10
def fig10_anatomy():
    tag = "2026_Las_Vegas_Grand_Prix_Q"
    rec = fd(tag)
    lap = rec["d_failure_lap"]
    car_t = np.asarray(lap["car_t"])
    rm = np.asarray(lap["removed_car_t"])
    kt, ks = np.asarray(lap["k0_t"]), np.asarray(lap["k0_station"])
    fig = plt.figure(figsize=(8.6, 8.4))
    gs = fig.add_gridspec(5, 2, width_ratios=[1.05, 1.25], height_ratios=[1, 1, 0.6, 0.6, 1.4],
                          hspace=0.75, wspace=0.18)
    ax = fig.add_subplot(gs[0:4, 0])
    x, y = ref_xy(rec, np.r_[rec["ref_s"], rec["length"]])
    ax.plot(x, y, color="#cccccc", lw=5, solid_capstyle="round", zorder=1)
    ax.scatter(lap["pos_x"], lap["pos_y"], s=3, color="#333333", zorder=3,
               label="position samples (FastF1)")
    rms_ = np.interp(rm, kt, ks, left=np.nan, right=np.nan)
    ok = np.isfinite(rms_)
    rx, ry = ref_xy(rec, rms_[ok])
    ax.scatter(rx, ry, s=16, marker="x", color=MISS, zorder=4, lw=1,
               label=f"removed car samples ({len(rm)}; frozen-frame rule)")
    size = 0.035 * max(np.ptp(x), np.ptp(y))
    for st, nm in ((1.0, "start/finish"), (rec["s1"], "S1"), (rec["s2"], "S2")):
        draw_line_marker(ax, rec, st, nm, size)
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.legend(fontsize=6.5, loc="center", frameon=True, framealpha=0.9)
    ax.set_title(f"(a) {lap['driver']} lap {lap['lap_number']}: where samples exist", fontsize=8)
    st = np.asarray(lap["car_station"]) / 1000
    chans = [("speed (km/h)", np.asarray(lap["speed_kmh"]), "#4b1d86"),
             ("throttle (%)", np.asarray(lap["throttle"]), THR),
             ("brake (on/off)", np.asarray(lap["brake"], float), BRK),
             ("gear", np.asarray(lap["gear"]), GEAR)]
    axs = []
    for i, (lab, val, c) in enumerate(chans):
        a = fig.add_subplot(gs[i, 1], sharex=axs[0] if axs else None)
        if lab.startswith("brake") or lab == "gear":
            a.step(st, val, where="post", color=c, lw=1)
        else:
            a.plot(st, val, color=c, lw=1)
        for s_, nm in ((rec["s1"], "S1"), (rec["s2"], "S2")):
            a.axvline(s_ / 1000, color="#111111", lw=0.7, ls="--")
            if i == 0:
                a.text(s_ / 1000 + 0.04, 0.97 * a.get_ylim()[1], nm, fontsize=7, ha="left",
                       va="top")
        rst = np.interp(rm, kt, ks, left=np.nan, right=np.nan) / 1000
        a.plot(rst, np.full_like(rst, a.get_ylim()[0]), "|", color=MISS, ms=6)
        a.set_ylabel(lab, fontsize=7)
        a.tick_params(labelsize=7)
        if i < 3:
            plt.setp(a.get_xticklabels(), visible=False)
        axs.append(a)
    axs[-1].set_xlabel("K0 reconstructed station (km from the finish line)", fontsize=7)
    axs[0].set_title("(b) recorded car channels against K0 station; red ticks = removed samples",
                     fontsize=8)
    # (c) the lap boundary that has no car coverage
    b = fig.add_subplot(gs[4, :])
    gap_start = lap["t_start"] < car_t.min()
    t0 = lap["t_start"] if gap_start else lap["t_end"]
    which = "start" if gap_start else "finish"
    win = 6.0

    def sel(t):
        t = np.asarray(t)
        return t[(t > t0 - win) & (t < t0 + win)] - t0

    b.plot(sel(car_t), np.full(len(sel(car_t)), 2), "o", ms=3, color="#4b1d86",
           label="retained car samples")
    b.plot(sel(rm), np.full(len(sel(rm)), 2), "x", ms=5, color=MISS, label="removed car samples")
    b.plot(sel(lap["pos_t"]), np.full(len(sel(lap["pos_t"])), 1), "o", ms=3, color="#333333",
           label="position samples")
    kt_in = sel(kt)
    if len(kt_in):
        b.plot([kt_in.min(), kt_in.max()], [0, 0], color=COL["K0"], lw=5, solid_capstyle="butt",
               label="K0 / C reconstructed time range")
    b.axvline(0, color=COL["D"], lw=2, label=f"official lap {which} anchor (D needs it inside)")
    b.set_yticks([0, 1, 2], ["C trajectory", "position feed", "car feed"], fontsize=7)
    b.set_ylim(-1.9, 2.6)
    b.set_xlabel(f"time relative to the official lap {which} (s)", fontsize=7)
    b.legend(fontsize=6.3, ncol=2, loc="lower left", frameon=True, framealpha=0.9)
    b.set_title(f"(c) why D fails: the lap {which} anchor lies outside the cleaned car-data "
                "coverage,\nso D's anchor correction cannot be built; K0 needs no target "
                "anchor and still predicts S1→S2", fontsize=8)
    fig.suptitle(f"M06-10  Anatomy of a reconstruction failure: Las Vegas 2026, {lap['driver']} "
                 f"lap {lap['lap_number']}", fontsize=10, y=0.995)
    explain(fig, DEV + ". Frozen car-feed frames are removed by the M05 rule (repeated speed/RPM/"
            "gear followed by an impossible jump).",
            "how missing car data near a timing line turns into an operational failure for D (26 "
            "of 215 Las Vegas laps) but not for K0.",
            "that K0 is accurate on this lap, or that the removed samples were wrong at every "
            "point (the rule removes whole frozen runs).", y=0.004)
    fig.subplots_adjust(left=0.1, right=0.98, top=0.93, bottom=0.11)
    save(fig, "m06_10_failure_anatomy.png")


# --------------------------------------------------------------------------- M06-11
def fig11_drivers():
    rec = fd("2025_Japanese_Grand_Prix_Q")
    ver, nor = rec["pair"]
    ps = pair_style("Red Bull Racing", "McLaren", 2025)
    cols = {"VER": ps.colour["A"], "NOR": ps.colour["B"]}
    fig, axs = plt.subplots(4, 1, figsize=(8.4, 7.6), sharex=True,
                            gridspec_kw=dict(height_ratios=[2.2, 1, 0.55, 0.9]))
    for lap in (ver, nor):
        st = np.asarray(lap["car_station"]) / 1000
        c = cols[lap["driver"]]
        lab = f"{lap['driver']} lap {lap['lap_number']}"
        axs[0].plot(st, lap["speed_kmh"], color=c, lw=1.2, label=lab)
        axs[1].plot(st, lap["throttle"], color=c, lw=1)
        axs[2].step(st, np.asarray(lap["brake"], float), where="post", color=c, lw=1)
        axs[3].step(st, lap["gear"], where="post", color=c, lw=1)
    for a, lab in zip(axs, ("speed (km/h)", "throttle (%)", "brake", "gear")):
        a.axvspan(rec["s1"] / 1000, rec["s2"] / 1000, color="#eeeeee", zorder=0)
        for s_ in (rec["s1"], rec["s2"]):
            a.axvline(s_ / 1000, color="#111111", lw=0.7, ls="--")
        a.set_ylabel(lab, fontsize=7.5)
        a.tick_params(labelsize=7)
    axs[0].text(rec["s1"] / 1000, axs[0].get_ylim()[1], " S1", fontsize=7, va="top")
    axs[0].text(rec["s2"] / 1000, axs[0].get_ylim()[1], " S2", fontsize=7, va="top")
    axs[0].legend(fontsize=7.5, loc="lower left", frameon=False)
    axs[0].set_ylim(-75, 345)
    axs[0].set_yticks([50, 100, 150, 200, 250, 300])
    axs[3].set_xlabel("K0 reconstructed station (km from the finish line)", fontsize=8)
    sig = {}
    lines = []
    for lap in (ver, nor):
        pred = lap["k0_s2"] - lap["k0_s1"]
        sig[lap["driver"]] = 2.4283 * np.sqrt(1 / lap["q_s1"] ** 2 + 1 / lap["q_s2"] ** 2) * 1e3
        lines.append(f"{lap['driver']}: official S1→S2 {lap['label_s2']:.3f} s · K0 "
                     f"{pred:.3f} s (error {1e3 * (pred - lap['label_s2']):+.1f} ms, "
                     f"band ±{2 * sig[lap['driver']]:.0f} ms)")
    d_off = 1e3 * (nor["label_s2"] - ver["label_s2"])
    d_k0 = 1e3 * ((nor["k0_s2"] - nor["k0_s1"]) - (ver["k0_s2"] - ver["k0_s1"]))
    band = 2 * np.hypot(sig["VER"], sig["NOR"])
    lines.append(f"NOR − VER: official {d_off:+.0f} ms · K0 {d_k0:+.0f} ms · 2σ of a K0 "
                 f"difference ≈ ±{band:.0f} ms")
    axs[0].text(0.99, 0.04, "\n".join(lines), transform=axs[0].transAxes, ha="right",
                va="bottom", fontsize=6.8, bbox=dict(fc="white", ec="#bbbbbb", lw=0.5))
    fig.suptitle("M06-11  Two deciding laps, Suzuka 2025 Q: VER lap 16 vs NOR lap 14 (pole by "
                 "0.012 s)\nrecorded channels against a reconstructed station; S1→S2 sector "
                 "shaded", fontsize=9.5)
    explain(fig, DEV + f". Driver colours: {COLOUR_SOURCE_2025}. Band: frozen F2 speed-only "
            "band (σ_m = 2.43 m), development-calibrated.",
            "where the two laps differ in speed, throttle, braking and gear, and that K0 "
            "reproduces each official S1→S2 duration only to tens of milliseconds.",
            "where either driver gained time inside the sector: the K0 difference is not "
            "resolved against its band, and stations are model outputs.")
    fig.tight_layout(rect=(0, 0.075, 1, 0.94))
    save(fig, "m06_11_driver_comparison.png")


# --------------------------------------------------------------------------- M06-12
def _st():
    st = pd.read_csv(A2 / "primary_session.csv")
    st["name"] = st.session.map(NAMES)
    return st


def fig12_heatmap():
    st = _st()
    piv = st.pivot_table(index="name", columns="method", values="rms")[SIX]
    fails = st.pivot_table(index="name", columns="method", values="failures")["D"]
    piv = piv.loc[piv.mean(axis=1).sort_values().index]
    cw = piv.mean()
    data = np.vstack([piv.to_numpy(), cw.to_numpy()])
    labels = list(piv.index) + ["Circuit-weighted mean"]
    fig, ax = plt.subplots(figsize=(8.0, 6.4))
    im = ax.imshow(np.log10(data), cmap="Blues", aspect="auto", vmin=np.log10(30),
                   vmax=np.log10(200))
    for i in range(data.shape[0]):
        ranks = data[i].argsort().argsort() + 1
        for j in range(data.shape[1]):
            dark = np.log10(data[i, j]) > np.log10(95)
            ax.text(j, i, f"{data[i, j]:.0f}\n#{ranks[j]}", ha="center", va="center",
                    fontsize=6.8, color="white" if dark else "#111111")
        if i < len(piv):
            nf = int(fails.loc[labels[i]])
            ax.text(len(SIX) - 0.35, i, f"{nf}" if nf else "–", va="center", fontsize=7)
    ax.text(len(SIX) - 0.35, -0.62, "D fails", fontsize=7, ha="left")
    ax.grid(False)
    ax.axhline(len(piv) - 0.5, color="#111111", lw=1.2)
    ax.set_xticks(range(len(SIX)), SIX)
    ax.set_yticks(range(len(labels)), labels, fontsize=7.5)
    ax.set_xlim(-0.5, len(SIX) + 0.2)
    cb = fig.colorbar(im, ax=ax, fraction=0.035, pad=0.09)
    cb.set_ticks(np.log10([30, 50, 75, 100, 150, 200]), labels=["30", "50", "75", "100", "150",
                                                                 "200"])
    cb.set_label("S1→S2 duration RMS (ms, log scale)", fontsize=7.5)
    ax.set_title("M06-12  Method ranking by circuit: RMS of the withheld S1→S2 duration error "
                 "(ms) and rank (#1 = lowest)\nrows sorted by mean error; R-fail penalties "
                 "included", fontsize=9)
    explain(fig, DEV + ". 1,746 laps, one Q session per circuit; candidate K0, baseline D, "
            "comparators K1b, K1c, E-path, E-dist.",
            "no method wins everywhere: E-path has the lowest circuit-weighted mean (60.1 ms) "
            "but ranks 5th at Portimão; K0 (61.5 ms) is the frozen candidate because E is "
            "outside the R-adopt set; D ranks low where it fails operationally.",
            "corner-level accuracy, or which method would rank first on unseen circuits "
            "(rankings change between circuits).")
    fig.tight_layout(rect=(0, 0.085, 1, 1))
    save(fig, "m06_12_method_ranking.png")


# --------------------------------------------------------------------------- M06-13
def _scores():
    rows = []
    for d in sorted(V2.glob("*_Q")):
        sc = pd.read_csv(d / "scores.csv")
        sc = sc[(sc["mask"] == "sf") & sc.method.isin(SIX)].copy()
        sc["fail"] = sc["fail"].fillna("")
        sc["session"] = d.name
        rows.append(sc)
    return pd.concat(rows)


def fig13_distributions():
    sc = _scores()
    st = _st()
    order = (st[st.method == "D"].set_index("session").rms.sort_values().index.tolist())
    fig, ax = plt.subplots(figsize=(8.4, 7.2))
    rng = np.random.default_rng(5)
    for i, tag in enumerate(order):
        g = sc[sc.session == tag]
        ok = g.groupby(["driver", "lap_number"]).fail.apply(lambda f: (f[g.loc[f.index,
                                                            "method"].isin(["K0", "D"])] == ""
                                                            ).all())
        keep = set(ok[ok].index)
        both = g[[k in keep for k in zip(g.driver, g.lap_number)]]
        for m, off in (("K0", -0.18), ("D", 0.18)):
            e = both[both.method == m].e_dur.to_numpy()
            ax.boxplot([e], positions=[i + off], orientation="horizontal", widths=0.28, showfliers=False,
                       patch_artist=True, boxprops=dict(facecolor="white", edgecolor=COL[m]),
                       medianprops=dict(color=COL[m]), whiskerprops=dict(color=COL[m]),
                       capprops=dict(color=COL[m]))
            ax.scatter(np.clip(e, -400, 400), i + off + rng.uniform(-0.09, 0.09, len(e)), s=3,
                       color=COL[m], alpha=0.45, lw=0)
        nd = int((g[g.method == "D"].fail != "").sum())
        ax.text(415, i, f"n={len(keep)}" + (f" · D failed {nd}" if nd else ""), fontsize=6.8,
                va="center")
    ax.axvline(0, color="#111111", lw=0.7)
    ax.set_yticks(range(len(order)), [NAMES[t] for t in order], fontsize=7.5)
    ax.set_xlim(-400, 560)
    ax.set_xlabel("S1→S2 duration error, predicted − official (ms); points beyond ±400 ms "
                  "clipped", fontsize=8)
    ax.scatter([], [], color=COL["K0"], label="K0 (plain C)")
    ax.scatter([], [], color=COL["D"], label="frozen D")
    ax.legend(fontsize=7.5, loc="upper left", frameon=False)
    ax.set_title("M06-13  Per-lap error distributions on laps where K0 and D both succeed\n"
                 "(boxes: quartiles and 1.5 IQR whiskers; D's failed laps are counted, not "
                 "plotted)", fontsize=9)
    explain(fig, DEV + ". Rows sorted by D's RMS (with penalties).",
            "on common-success laps K0's spread is narrower than D's at most circuits; both "
            "have tails beyond 100 ms; Marina Bay and Sakhir are exceptions.",
            "per-lap accuracy for any individual comparison (single laps can be wrong by "
            "100–300 ms).")
    fig.tight_layout(rect=(0, 0.085, 1, 1))
    save(fig, "m06_13_error_distributions.png")


# --------------------------------------------------------------------------- M06-14
def fig14_calibration():
    sc = _scores()
    bands = pd.read_csv(A2 / "g2_bands.csv")
    smap = bands.set_index("session").sm_m
    k = sc[(sc.method == "K0") & (sc.fail == "")].copy()
    k["sigma"] = k.session.map(smap) * 1e3 * np.sqrt(1 / k.q_s1 ** 2 + 1 / k.q_s2 ** 2)
    k["ae"] = k.e_dur.abs()
    k["bin"] = pd.qcut(k.sigma, 8, labels=False)
    b = k.groupby("bin").agg(sig=("sigma", "mean"), rmse=("e_dur", lambda e: np.sqrt(np.mean(
        e ** 2))), cov=("ae", lambda a: 0), n=("ae", "size"))
    b["cov"] = k.groupby("bin").apply(lambda g: np.mean(g.ae <= 2 * g.sigma),
                                      include_groups=False)
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(8.4, 4.0))
    ax.scatter(k.sigma, k.ae, s=3, color="#999999", alpha=0.35, lw=0, label="laps")
    lim = [1, 1000]
    xs = np.linspace(35, 125, 50)
    ax.plot(xs, 2 * xs, color="#009E73", lw=1.2, label="|e| = 2σ (band edge)")
    ax.plot(b.sig, b.rmse, "o-", color="#009E73", ms=4, lw=1, label="RMS error per σ bin")
    ax.plot(xs, xs, color="#111111", lw=0.7, ls=":", label="RMS = σ (ideal)")
    ax.set_yscale("log")
    ax.set_ylim(*lim)
    ax.set_xlabel("predicted σ of the duration (ms), speed-only band, nested LOCO", fontsize=7.5)
    ax.set_ylabel("|observed duration error| (ms, log)", fontsize=7.5)
    ax.legend(fontsize=6.8, frameon=False)
    ax.set_title("(a) observed error against predicted uncertainty", fontsize=8.5)
    bx.axhspan(0.90, 0.98, color="#dddddd", alpha=0.7, lw=0)
    bx.plot(b.sig, b["cov"], "o-", color="#009E73", ms=4)
    bx.set_ylim(0.75, 1.0)
    bx.set_xlabel("predicted σ (ms, bin mean)", fontsize=7.5)
    bx.set_ylabel("coverage of |e| ≤ 2σ", fontsize=7.5)
    bx.set_title("(b) coverage by σ bin; grey = target 0.90–0.98", fontsize=8.5)
    fig.suptitle("M06-14  Is the uncertainty honest? K0 duration errors against the speed-only "
                 "band, 12 circuits", fontsize=9.5)
    explain(fig, DEV + ". σ² = σ_m²(1/q_S1² + 1/q_S2²) with σ_m fitted on the other 11 circuits "
            "(σ_t = 0 at the grid boundary); q = K0's speed at each line; successful K0 laps.",
            "the band scales with line speed in the right direction and is roughly calibrated in "
            "aggregate, but per-circuit coverage still ranges from 0.87 to 1.00 (M06-08).",
            "calibration on the validation panel, or uncertainty for anything shorter than a "
            "full sector.")
    fig.tight_layout(rect=(0, 0.11, 1, 0.94))
    save(fig, "m06_14_uncertainty_calibration.png")


# --------------------------------------------------------------------------- M06-15
def fig15_sensitivity():
    sc = _scores()
    k = sc[(sc.method == "K0") & (sc.fail == "")]
    sp = k.groupby("session")[["q_s1", "q_s2"]].median() * 3.6
    fig, axs = plt.subplots(1, 3, figsize=(9.0, 3.8), gridspec_kw=dict(width_ratios=[1.1, 1,
                                                                                    1.2]))
    v = np.linspace(80, 340, 200)
    axs[0].plot(v, 1000 / (v / 3.6), color="#111111", lw=1.2)
    for tag, r in sp.iterrows():
        for col_, mk in (("q_s1", "o"), ("q_s2", "s")):
            axs[0].plot(r[col_], 1000 / (r[col_] / 3.6), mk, ms=4, color="#4b1d86", alpha=0.7)
    axs[0].set_xlabel("speed at the timing line (km/h)", fontsize=7.5)
    axs[0].set_ylabel("time error per 1 m station error (ms)", fontsize=7.5)
    axs[0].set_title("(a) station-shift sensitivity\n(points: median line speeds, 12 circuits)",
                     fontsize=8)
    rows = []
    for tag in ("2025_Japanese_Grand_Prix_Q", "2026_Azerbaijan_Grand_Prix_Q"):
        m = pd.read_csv(G / "analysis" / f"missing_{tag}.csv")
        m = m[m.fail.fillna("") == ""]
        for (var, meth), g in m.groupby(["variant", "method"]):
            rows.append(dict(c=NAMES[tag], var=var, m=meth, r=np.sqrt(np.mean(g.e_dur ** 2))))
    t = pd.DataFrame(rows)
    order = [v_ for v_ in ("full", "pos_thin_2", "pos_thin_3", "gap_2s_at_S1")
             if v_ in set(t["var"])]
    lab = {"full": "full", "pos_thin_2": "position\nthinned ×2",
           "pos_thin_3": "position\nthinned ×3", "gap_2s_at_S1": "2 s gap\nat S1"}
    xs = np.arange(len(order))
    for j, (c, mk) in enumerate((("Suzuka 2025", "o"), ("Baku 2026", "s"))):
        for meth in ("K0", "D"):
            r = t[(t.c == c) & (t.m == meth)].set_index("var").reindex(order).r
            axs[1].plot(xs + (0.06 if j else -0.06), r, mk + "-", color=COL[meth], ms=4, lw=1,
                        label=f"{meth} · {c}", alpha=1 if j == 0 else 0.6)
    axs[1].set_xticks(xs, [lab.get(o, o) for o in order], fontsize=7)
    axs[1].set_ylabel("duration RMS (ms)", fontsize=7.5)
    axs[1].legend(fontsize=6, frameon=False)
    axs[1].set_title("(b) missing samples\n(40 real laps per session, injected)", fontsize=8)
    lo = json.loads((A2 / "followup_lineonly.json").read_text())
    tags = sorted([t_ for t_ in lo if t_.endswith("_Q")],
                  key=lambda t_: lo[t_]["line_only"]["rms_change_vs_standard"]["D"])
    y = np.arange(len(tags))
    for meth, off in (("D", -0.25), ("K1b", 0), ("K0", 0.25)):
        vals = [lo[t_]["line_only"]["rms_change_vs_standard"][meth] for t_ in tags]
        axs[2].barh(y + off, vals, height=0.24, color=COL[meth], label=meth)
    axs[2].set_yticks(y, [NAMES[t_] for t_ in tags], fontsize=6.8)
    axs[2].set_xlabel("RMS change with line-only anchors (ms)", fontsize=7.5)
    axs[2].legend(fontsize=6.8, frameon=False, loc="lower right")
    axs[2].annotate("K0 bar: R-fail penalty on 1 failed lap\n(K0's own errors unchanged)",
                    (52.6, len(tags) - 1 + 0.25), xytext=(30, len(tags) - 3.2), fontsize=6,
                    arrowprops=dict(arrowstyle="-", lw=0.5, color="#555555"))
    axs[2].set_title("(c) anchor derivation (P3): interior\nmessages removed before FastF1 "
                     "derives laps", fontsize=8)
    fig.suptitle("M06-15  Sensitivity: station shifts, missing samples and the lap-boundary "
                 "derivation (anchor-clock offsets: M06-07)", fontsize=9.5)
    explain(fig, DEV + ". (a) analytical 1/v with real line speeds; (b) injected thinning or "
            "gaps on 40 real laps each; (c) FastF1 re-run without S1/S2 sector messages.",
            "slow lines amplify any station error; a 2 s gap at S1 raises K0's error 1.7–2.1×; "
            "D and K1b depend on how FastF1 times the lap boundary (Portimão +95 ms), K0 does not.",
            "the size of real station errors at each line, or that (c) is leakage (see M06-16).")
    fig.tight_layout(rect=(0, 0.11, 1, 0.93))
    save(fig, "m06_15_sensitivity.png")


# --------------------------------------------------------------------------- M06-16
def fig16_falsification():
    can = json.loads((G / "analysis" / "followup_canary.json").read_text())
    lo = json.loads((A2 / "followup_lineonly.json").read_text())
    lc = {p.stem: json.loads(p.read_text()) for p in (G / "lc").glob("*.json")}
    fig, axs = plt.subplots(1, 2, figsize=(9.6, 5.0), gridspec_kw=dict(width_ratios=[1, 1.35]))
    sa = [1e-3, 1e-4, 1e-5]
    for tag, mk in (("2025_Japanese_Grand_Prix_Q", "o"), ("2026_Azerbaijan_Grand_Prix_Q", "s")):
        for m in ("E-path", "E-dist"):
            r = can[f"{tag}|{m}"]
            vals = [r["frozen"]["within_1ms"], r["s1e4"]["within_1ms"], r["s1e5"]["within_1ms"]]
            axs[0].plot(sa, vals, mk + "-", color=COL[m], ms=4, lw=1,
                        label=f"{m} · {NAMES[tag]}")
            axs[0].plot([1e-5], [r["negative_control"]["within_1ms"]], mk, color=COL[m],
                        mfc="white", ms=6)
    axs[0].axhline(0.99, color="#111111", lw=0.8, ls="--")
    axs[0].text(1.1e-5, 0.955, "R-canary threshold 99 %", fontsize=6.8)
    axs[0].text(1.1e-5, 0.06, "open markers: +5 ms negative control (must fail)", fontsize=6.8)
    axs[0].set_xscale("log")
    axs[0].invert_xaxis()
    axs[0].set_xlabel("E anchor SD s_anchor (s); left = frozen 1 ms, right = stiffer", fontsize=7.5)
    axs[0].set_ylabel("fraction of events with |e| ≤ 1 ms", fontsize=7.5)
    axs[0].legend(fontsize=6.3, frameon=False, loc="center left")
    axs[0].set_title("(a) gate 0b: the E canary failure is a method property", fontsize=8.5)
    tags = sorted([t_ for t_ in lo if t_.endswith("_Q")],
                  key=lambda t_: lo[t_]["line_only"]["rms_change_vs_standard"]["D"])
    y = np.arange(len(tags))
    p3 = [lo[t_]["line_only"]["rms_change_vs_standard"]["D"] for t_ in tags]
    axs[1].barh(y + 0.18, p3, height=0.34, color=COL["D"],
                label="P3: interior messages removed (latency changes)")
    lcv = [0.0 if lc[t_]["lc_pass_all"] else np.nan for t_ in tags]
    axs[1].plot(lcv, y - 0.18, "D", ms=4, color="#555555", lw=0,
                label="LC: label moved ±150 ms, latencies fixed → inputs bit-identical (Δ = 0)")
    axs[1].set_yticks(y, [NAMES[t_] for t_ in tags], fontsize=6.8)
    axs[1].set_xlabel("change in D's duration RMS (ms)", fontsize=7.5)
    axs[1].set_xlim(-3, 100)
    axs[1].legend(fontsize=6.3, frameon=True, framealpha=0.95, loc="lower right")
    axs[1].set_title("(b) R0: a consistent label change never reaches the predictor;\n"
                     "a provider label ERROR could (untested) → R0 NOT RESOLVED", fontsize=8.2)
    fig.suptitle("M06-16  Falsification checks behind the harness and the validation release",
                 fontsize=9.5)
    explain(fig, DEV + ". (a) all canary events, 100 + 169 laps; (b) 12 sessions; LC passes with "
            "both shifts (label control moved 100 % of available labels; planted leak "
            "detected), but Codex found LC defects and an untested label-error pathway.",
            "the harness feeds E's anchors correctly; removing messages changes D through the "
            "anchor derivation; a consistent label counterfactual leaves the predictor unchanged.",
            "that no label information reaches the predictor: if the provider's S1/S2 "
            "durations are wrong while message times are not, the derived boundaries move with "
            "the label error. Validation therefore stays blocked.")
    fig.tight_layout(rect=(0, 0.15, 1, 0.94))
    save(fig, "m06_16_falsification.png")


# --------------------------------------------------------------------------- M06-17
def fig17_plausible_wrong():
    sup = G / "superseded" / "aus_broken_fold"
    old = pickle.loads(next(sup.glob("folds_*.pkl")).read_bytes())
    cur = pickle.loads(next((V2 / "2026_Australian_Grand_Prix_Q").glob("folds_*.pkl"))
                       .read_bytes())
    teams = sorted(old)
    fig, axs = plt.subplots(1, 2, figsize=(9.0, 4.2))
    y = np.arange(len(teams))
    axs[0].barh(y + 0.18, [old[t][0].length / 1000 for t in teams], height=0.34, color=COL["D"],
                label="before fix (seed lap HAD 2)")
    axs[0].barh(y - 0.18, [cur[t][0].length / 1000 for t in teams], height=0.34,
                color=COL["K0"], label="after fix (seed rule)")
    axs[0].set_yticks(y, [f"without {t}" for t in teams], fontsize=6.8)
    axs[0].set_xlabel("LOTO fold reference length (km); true lap ≈ 5.24 km", fontsize=7.5)
    axs[0].legend(fontsize=6.8, frameon=False, loc="lower right")
    axs[0].set_title("(a) Albert Park 2026: one fold reference was 35.9 km long\n(every number "
                     "downstream looked plausible; G2 read FAIL)", fontsize=8)
    s = pd.read_csv(FU / "2021_Portuguese_Grand_Prix_Q" / "lineonly_scores.csv")
    s = s[(s["mask"] == "sf") & (s.fail.fillna("") == "")]
    p = s.pivot_table(index=["driver", "lap_number", "method"], columns="variant",
                      values="e_dur").reset_index()
    for m in ("D", "K0"):
        q = p[p.method == m]
        axs[1].scatter(q.standard, q.line_only, s=7, color=COL[m], alpha=0.6, lw=0,
                       label=f"{m}")
    lim = [-450, 450]
    axs[1].plot(lim, lim, color="#111111", lw=0.7)
    axs[1].set_xlim(*lim)
    axs[1].set_ylim(*lim)
    axs[1].set_xlabel("duration error, standard FastF1 anchors (ms)", fontsize=7.5)
    axs[1].set_ylabel("same lap, anchors without S1/S2 messages (ms)", fontsize=7.5)
    axs[1].legend(fontsize=7, frameon=False)
    axs[1].set_title("(b) Portimão 2021: same laps and telemetry, two anchor\n"
                     "derivations: K0 stays on the diagonal, D moves", fontsize=8)
    fig.suptitle("M06-17  Plausible but wrong: two ways an analysis can look fine and still "
                 "mislead", fontsize=9.5)
    explain(fig, DEV + ". (a) superseded run kept in outputs/superseded; fixed by a seed rule + "
            "FoldError check; (b) P3 line-only re-derivation.",
            "why physical sanity checks on intermediate products matter, and why a method that "
            "leans on derived anchors can change answer without any change in telemetry.",
            "that the fixed folds or K0 are exact; only that these two failure modes are "
            "detected and bounded.")
    fig.tight_layout(rect=(0, 0.1, 1, 0.93))
    save(fig, "m06_17_plausible_but_wrong.png")


# --------------------------------------------------------------------------- M06-18
def fig18_cancellation():
    rec = fd("2025_Japanese_Grand_Prix_Q")
    lap = rec["lap"]
    s1, s2 = rec["s1"], rec["s2"]
    s = np.linspace(s1, s2, 2000)
    v = lap_speed_at(rec, lap, s) / 3.6
    inner = (s > s1 + 150) & (s < s2 - 150)
    i1 = np.argmin(np.where(inner, v, np.inf))
    far = inner & (np.abs(s - s[i1]) > 400)
    i2 = np.argmin(np.where(far, v, np.inf))
    c1, c2 = sorted([s[i1], s[i2]])
    A, w = 1.0, 60.0
    e = A * np.exp(-0.5 * ((s - c1) / w) ** 2) - A * np.exp(-0.5 * ((s - c2) / w) ** 2)
    dt = -1e3 * e / v
    fig, axs = plt.subplots(3, 1, figsize=(8.0, 6.6), sharex=True,
                            gridspec_kw=dict(height_ratios=[1.2, 0.8, 1.2]))
    km = s / 1000
    axs[0].plot(km, v * 3.6, color="#4b1d86", lw=1.2)
    axs[0].set_ylabel("speed (km/h)", fontsize=7.5)
    axs[1].plot(km, e, color="#555555", lw=1.2)
    axs[1].axhline(0, color="#111111", lw=0.6)
    axs[1].set_ylabel("station error (m)", fontsize=7.5)
    axs[2].plot(km, dt, color=COL["D"], lw=1.4)
    axs[2].axhline(0, color="#111111", lw=0.6)
    axs[2].set_ylabel("crossing-time error (ms)", fontsize=7.5)
    for c, nm in ((c1, "corner A"), (c2, "corner B")):
        vv = np.interp(c, s, v) * 3.6
        for a in axs:
            a.axvline(c / 1000, color="#999999", lw=0.6, ls=":")
        axs[0].text(c / 1000 + 0.03, vv + 5, f"{nm} · {vv:.0f} km/h", ha="left", va="center",
                    fontsize=7)
        tc = float(np.interp(c, s, dt))
        axs[2].annotate(f"entry→apex {tc:+.0f} ms", (c / 1000, tc), fontsize=7,
                        xytext=(8, -12 if tc < 0 else 6), textcoords="offset points")
    axs[2].annotate(f"sector total: {dt[-1] - dt[0]:+.1f} ms", (km[-1], dt[-1]), fontsize=7.5,
                    xytext=(-110, 18), textcoords="offset points",
                    arrowprops=dict(arrowstyle="-", color="#555555", lw=0.6))
    for a in axs:
        a.axvline(s1 / 1000, color="#111111", lw=0.8, ls="--")
        a.axvline(s2 / 1000, color="#111111", lw=0.8, ls="--")
        a.tick_params(labelsize=7)
    axs[0].text(s1 / 1000, axs[0].get_ylim()[1], " S1 line", fontsize=7, va="top")
    axs[0].text(s2 / 1000, axs[0].get_ylim()[1], "S2 line ", fontsize=7, va="top", ha="right")
    axs[2].set_xlabel("station (km from the finish line), Suzuka S1→S2", fontsize=8)
    fig.suptitle("M06-18  Why a correct sector time does not prove correct corner times "
                 "(SYNTHETIC)\na ±1 m station error that is zero at both timing lines",
                 fontsize=9.5)
    explain(fig, SYN + f" (Suzuka 2025, {lap['driver']} lap {lap['lap_number']}). Injected error "
            "e(σ) = +1 m at corner A, −1 m at corner B (Gaussian, 60 m width); time error ≈ "
            "−e/v.",
            "an error of tens of milliseconds at individual corners that cancels exactly by the "
            "next official line, so every checkpoint test in M06 is blind to it.",
            "that such errors exist in real data or how large they are; M06 has no measurement "
            "of between-line error.")
    fig.tight_layout(rect=(0, 0.09, 1, 0.93))
    save(fig, "m06_18_sector_vs_corner.png")


# --------------------------------------------------------------------------- M06-19
def fig19_benchmark():
    st = _st()
    piv = st.pivot_table(index="name", columns="method", values="rms")
    piv = piv.loc[piv.K0.sort_values().index]
    b50 = 50 / (2 * np.sqrt(2))
    fig, ax = plt.subplots(figsize=(8.0, 4.6))
    y = np.arange(len(piv))
    ax.hlines(y, piv.K0, piv.D, color="#cccccc", lw=1.2)
    ax.scatter(piv.D, y, marker="s", s=24, color=COL["D"], label="frozen D", zorder=3)
    ax.scatter(piv.K0, y, s=24, color=COL["K0"], label="K0 (plain C)", zorder=3)
    ax.axvline(b50, color="#111111", lw=1.2, ls="--")
    ax.axvspan(0, b50, color="#e8f3ec", lw=0)
    ax.text(b50 * 0.97, -0.6, f"B50 level\n{b50:.2f} ms", fontsize=7.2, ha="right",
            va="bottom")
    ax.set_xscale("log")
    ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    ax.set_xlim(12, 260)
    ax.set_xticks([12.5, 17.68, 25, 50, 100, 200], ["12.5", "17.7", "25", "50", "100", "200"])
    ax.set_yticks(y, list(piv.index), fontsize=7.5)
    ax.set_xlabel("S1→S2 duration RMS per circuit (ms, log scale)", fontsize=8)
    ax.legend(fontsize=7.5, frameon=False, loc="lower right")
    ax.set_title("M06-19  The 50 ms benchmark in context: development errors are 2–11 × the "
                 "B50 level\nB50: per-circuit duration RMS ≤ 50 / (2√2) = 17.68 ms, so a "
                 "two-lap difference would have a 2σ error of 50 ms", fontsize=9)
    explain(fig, DEV + ". B50 is formally defined on the validation panel (F2); these are "
            "development circuits, so it is shown for orientation only.",
            "no method on any development circuit is close to the level at which a 50 ms "
            "sector-difference claim would be resolvable.",
            "anything about 50 ms at corner level: B50 is a sector-duration benchmark and "
            "has no corner implication.")
    fig.tight_layout(rect=(0, 0.11, 1, 1))
    save(fig, "m06_19_b50_context.png")


if __name__ == "__main__":
    FIG.mkdir(parents=True, exist_ok=True)
    only = set(sys.argv[1:])
    for f in (fig09_atlas, fig10_anatomy, fig11_drivers, fig12_heatmap, fig13_distributions,
              fig14_calibration, fig15_sensitivity, fig16_falsification, fig17_plausible_wrong,
              fig18_cancellation, fig19_benchmark):
        if not only or f.__name__.split("_")[0] in only:
            f()
