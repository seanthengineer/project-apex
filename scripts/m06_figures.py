"""M06 figures from reviewed analysis outputs (development evidence only; nothing reserved).

  python scripts/m06_figures.py

Reads outputs/generated/m06/{analysis,sessions,stage0,e2}; writes docs/research/m06/figures/.
Method colours: Okabe-Ito (colour-vision-deficiency safe), fixed order, never by rank.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
G = ROOT / "outputs" / "generated" / "m06"
FIG = ROOT / "docs" / "research" / "m06" / "figures"
TAGS = {"Suzuka": "2025_Japanese_Grand_Prix_Q", "Baku": "2026_Azerbaijan_Grand_Prix_Q"}
COL = {"D": "#D55E00", "K0": "#0072B2", "K1b": "#56B4E9", "K1c": "#009E73",
       "E-path": "#CC79A7", "E-dist": "#E69F00", "B": "#999999", "K1a": "#0072B2"}
ORDER = ["D", "K0", "K1b", "K1c", "E-path", "E-dist"]
NOTE = ("Development evidence (LOTO, same-session calibration fleet); not independent "
        "validation. FastF1 3.9.2.")
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.alpha": 0.25, "figure.dpi": 150})


def foot(fig, text):
    fig.text(0.01, 0.005, text, fontsize=7, color="#444444", ha="left", va="bottom",
             wrap=True)


def fig1_primary():
    st = pd.read_csv(G / "analysis" / "primary_session.csv")
    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    x = np.arange(len(ORDER))
    w = 0.36
    for i, (circ, mk) in enumerate((("Suzuka", "o"), ("Baku", "s"))):
        r = st[st.circuit == circ].set_index("method").reindex(ORDER)
        ax.bar(x + (i - 0.5) * w, r.rms, w * 0.92, color=[COL[m] for m in ORDER],
               alpha=0.55 if i else 0.95, edgecolor="white", linewidth=1)
        for xx, v in zip(x + (i - 0.5) * w, r.rms):
            ax.text(xx, v + 0.8, f"{v:.1f}", ha="center", fontsize=7)
    ax.axhline(17.68, color="#222222", lw=1, ls="--")
    ax.text(len(ORDER) - 0.5, 18.6, "B50 level 17.68 ms (defined on validation only)",
            ha="right", fontsize=7)
    ax.set_xticks(x, ORDER)
    ax.text(-0.45, 66, "dark bar = Suzuka, light bar = Baku", fontsize=7)
    ax.set_ylabel("S1→S2 duration error, RMS (ms)")
    ax.set_title("M06-01  Start/finish-only fits: withheld S1→S2 duration error by method\n"
                 "left bar of each pair Suzuka 2025 Q (n=100), right bar Baku 2026 Q (n=169)",
                 fontsize=9)
    foot(fig, NOTE + " Frozen D = published configuration. Lower is better.")
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(FIG / "m06_01_primary_duration_rms.png")
    plt.close(fig)


def fig2_paired():
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.6), sharex=False)
    for ax, (circ, tag) in zip(axes, TAGS.items()):
        sc = pd.read_csv(G / "sessions" / tag / "scores.csv")
        p = sc[(sc["mask"] == "sf") & (sc.fail.fillna("") == "")].pivot_table(
            index=["driver", "lap_number"], columns="method", values="e_dur")
        lim = np.nanpercentile(np.abs(p[["D", "K0"]].to_numpy()), 99) * 1.1
        ax.scatter(p.D, p.K0, s=10, color=COL["K0"], alpha=0.7, edgecolor="none")
        ax.plot([-lim, lim], [-lim, lim], color="#555555", lw=0.8)
        ax.plot([-lim, lim], [0, 0], color="#bbbbbb", lw=0.6)
        ax.plot([0, 0], [-lim, lim], color="#bbbbbb", lw=0.6)
        ax.set_xlim(-lim, lim)
        ax.set_ylim(-lim, lim)
        ax.set_xlabel("frozen D duration error (ms)")
        ax.set_ylabel("K0 (plain C) duration error (ms)")
        ax.set_title(f"{circ}: corr {p[['D', 'K0']].corr().iloc[0, 1]:+.2f}", fontsize=9)
    fig.suptitle("M06-02  Per-lap S1→S2 duration errors, same laps: K0 vs frozen D", fontsize=9)
    foot(fig, NOTE + " Points inside the diagonal band's narrower axis mean K0 is closer "
         "to the official duration.")
    fig.tight_layout(rect=(0, 0.05, 1, 0.95))
    fig.savefig(FIG / "m06_02_paired_k0_vs_d.png")
    plt.close(fig)


def fig3_mechanism():
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.6))
    for ax, (circ, tag) in zip(axes, TAGS.items()):
        m1 = pd.read_csv(G / "analysis" / f"m1_{tag}.csv")
        ax.scatter(m1.tau, m1.resp, s=8, alpha=0.6, color=COL["K0"], edgecolor="none")
        lim = np.nanpercentile(np.abs(np.r_[m1.tau, m1.resp]), 99) * 1.1
        ax.plot([-lim, lim], [-lim, lim], color="#222222", lw=0.9, label="H1 prediction (slope 1)")
        b = np.polyfit(m1.tau, m1.resp, 1)
        ax.plot([-lim, lim], np.polyval(b, [-lim, lim]), color=COL["D"], lw=1.2,
                label=f"OLS slope {b[0]:.2f}")
        ax.set_xlim(-lim, lim)
        ax.set_ylim(-lim, lim)
        ax.set_xlabel("τ̂ from start/finish anchors (ms)")
        ax.set_ylabel("C point error at S1, S2 (ms)")
        ax.set_title(circ, fontsize=9)
        ax.legend(fontsize=7, loc="upper left")
    fig.suptitle("M06-03  Mechanism test H1 (per-lap time shift): R-mech 'not supported'\n"
                 "non-diagnostic: E2 shows true 25 ms shifts and 2 m metre offsets give similar "
                 "slopes (M06-06)", fontsize=8.5)
    foot(fig, NOTE + " M1 needs ≥ 0.25 skill over the cross-fitted line mean; M2 needs the "
         "driver-cluster CI of the slope inside [0.5, 1.5].")
    fig.tight_layout(rect=(0, 0.05, 1, 0.95))
    fig.savefig(FIG / "m06_03_mechanism_h1.png")
    plt.close(fig)


def fig4_lag():
    fig, ax = plt.subplots(figsize=(7.2, 3.2))
    bins = np.arange(-0.4, 0.31, 0.02)
    for (circ, tag), c in zip(TAGS.items(), ("#0072B2", "#E69F00")):
        a = pd.read_csv(G / "stage0" / f"audit_clock_{tag}.csv")
        col = "lagI_first" if "lagI_first" in a else "lag_first"
        v = pd.concat([a[col], a[col.replace("first", "second")]]).dropna()
        ax.hist(v, bins=bins, alpha=0.55, color=c, label=f"{circ} (n={len(v)} half-laps)")
    ax.axvline(0.09, color="#222222", lw=1.2, ls="--")
    ax.text(0.095, ax.get_ylim()[1] * 0.9, "configured lag +0.09 s (M02a)", fontsize=7)
    ax.set_xlabel("relative car/position lag L (s); L > 0: car sample at t describes t + L")
    ax.set_ylabel("half-laps")
    ax.legend(fontsize=7)
    ax.set_title("M06-04  Anchor-free relative car/position lag (interval estimator, "
                 "cleaned laps)\nopposite in sign to the configured +0.09 s", fontsize=9)
    foot(fig, NOTE + " Diagnostic recovers synthetic lags of +0.09 and −0.14 s within ±0.04 s."
         " Cause unresolved (H10).")
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(FIG / "m06_04_relative_lag.png")
    plt.close(fig)


def fig5_adversarial():
    p = G / "analysis" / "r2_adversarial.csv"
    if not p.exists():
        return
    r = pd.read_csv(p)
    fig, ax = plt.subplots(figsize=(7.2, 3.4))
    v = np.linspace(50, 300, 200)
    for A, c in ((0.5, "#56B4E9"), (1.0, "#0072B2"), (2.0, "#D55E00")):
        ax.plot(v, 1e3 * A / (v / 3.6), color=c, lw=1.4, label=f"A = {A:g} m")
    for (sess, g), mk in zip(r.groupby("session"), ("o", "s")):
        name = [k for k, t in TAGS.items() if t == sess][0]
        ax.scatter(g.v_apex_kmh, g["single_lap_ms_A1"], marker=mk, s=18, color="#0072B2",
                   edgecolor="white", zorder=3, label=f"{name} corner apexes (A = 1 m)")
    ax.axhline(17.68, color="#222222", ls="--", lw=0.9)
    ax.text(300, 19.5, "17.68 ms (B50 level)", ha="right", fontsize=7)
    ax.set_xlabel("apex speed (km/h)")
    ax.set_ylabel("single-lap section time error (ms)")
    ax.set_ylim(0, 160)
    ax.legend(fontsize=7, ncol=2)
    ax.set_title("M06-05  Conditional scenario (not a measurement): a station error that is "
                 "zero at every timing line\nand peaks at a corner apex is invisible to every "
                 "checkpoint test", fontsize=9)
    foot(fig, "Arithmetic δt = A / v on median real speed profiles (development sessions). "
         "No pass/fail; corner claims remain prohibited (proposal §7.2).")
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(FIG / "m06_05_adversarial_scenario.png")
    plt.close(fig)


def fig6_e2():
    p = G / "analysis" / "e2_summary.json"
    if not p.exists():
        return
    res = json.loads(p.read_text())
    # (key in e2_summary, axis label, group); group: shift (true time shift), free
    # (clock-free, gated: <= 1 of 20), mix (shift + metre offset, reported, not gated)
    order = [("G-shift -50", "G-shift −50 ms", "shift"), ("G-shift -25", "G-shift −25 ms", "shift"),
             ("G-shift 25", "G-shift +25 ms", "shift"), ("G-shift 50", "G-shift +50 ms", "shift"),
             ("G-shift-mixed 50", "G-shift ±50 ms, all laps (stress)", "shift"),
             ("G-mix 1", "G-mix 25 ms + 1 m", "mix"),
             ("G-shift 0", "G-shift 0 ms (control)", "free"),
             ("G-metre 1", "G-metre 1 m", "free"), ("G-metre 2", "G-metre 2 m", "free"),
             ("G-line 1", "G-line 1 m", "free"), ("G-path 3", "G-path ≤ 0.6 %, ≤ 3 m", "free"),
             ("G-lag 0.05", "G-lag 50 ms", "free")][::-1]
    col = {"shift": "#009E73", "mix": "#E69F00", "free": "#999999"}
    fig, axes = plt.subplots(1, 2, figsize=(7.6, 4.0), sharey=True)
    for k, (circ, tag) in enumerate(TAGS.items()):
        if tag not in res:
            continue
        mb, ax = res[tag]["mech_by_setting"], axes[k]
        keys = [o for o in order if o[0] in mb]
        vals = [mb[o[0]]["supported"] for o in keys]
        ax.barh([o[1] for o in keys], vals, color=[col[o[2]] for o in keys])
        for y, v in enumerate(vals):
            ax.text(v + 0.3, y, f"{v}", va="center", fontsize=7)
        ax.axvline(1, color="#D55E00", ls="--", lw=0.9)
        ax.set_xlim(0, 21.5)
        ax.set_xlabel("simulated sessions 'supported' by R-mech (of 20)", fontsize=8)
        fpass = res[tag]["false_positive_pass"]
        ax.set_title(f"{circ}: false positives {'pass' if fpass else 'FAIL'}, "
                     f"recovery {'pass' if res[tag]['recovery_pass'] else 'FAIL'}", fontsize=8.5)
        ax.tick_params(axis="y", labelsize=7)
    verdict = "R-E2 passed" if res.get("R_E2_passed") else \
        "R-E2 failed: mechanism tests are non-diagnostic"
    fig.suptitle(f"M06-06  E2 semi-synthetic test of the mechanism gate ({verdict})\n"
                 "green: true time shift; amber: shift + metre offset (not gated); "
                 "grey: clock-free (dashed: limit, ≤ 1 of 20)", fontsize=8.5)
    foot(fig, "Synthetic laps on real development references and speed profiles; error injected "
         "into 3 of 10 teams per session; conditional on the generators (progress.md decisions 3-4).")
    fig.tight_layout(rect=(0, 0.05, 1, 0.92))
    fig.savefig(FIG / "m06_06_e2_mechanism_gate.png")
    plt.close(fig)


A2 = G / "analysis_v2"          # cross-circuit (27 Nov 2026 continuation) analysis outputs


def _short(session_tag, circuit):
    return f"{circuit} {session_tag[:4]}"


def fig7_offsets():
    st = pd.read_csv(A2 / "followup_offsets_session.csv")
    res = json.loads((A2 / "followup_offsets.json").read_text())
    tags = [t for t in st.session.unique()]
    order = sorted(tags, key=lambda t: st[st.session == t].circuit.iloc[0])
    n = len(order)
    nc = 4
    nr = int(np.ceil(n / nc))
    fig, axes = plt.subplots(nr, nc, figsize=(7.4, 2.15 * nr + 1.1), sharex=True)
    axes = np.atleast_1d(axes).ravel()
    for ax, tag in zip(axes, order):
        g = st[st.session == tag]
        circ = g.circuit.iloc[0]
        for m, lw in (("D", 1.6), ("K0", 1.6), ("K1b", 1.0)):
            r = g[g.method == m].sort_values("delta_ms")
            ax.plot(r.delta_ms, r.rms, color=COL[m], lw=lw, label=m)
        fails = res[tag]["failing_deltas_in_P"]
        for d in fails:
            ax.axvline(d, color="#999999", lw=0.6, ls=":")
        ax.axvline(0, color="#222222", lw=0.6)
        ngrid = len(g.delta_ms.unique())
        verdict = ("R-adopt passes at every δ" if not fails
                   else f"R-adopt fails at {len(fails)} of {ngrid} δ")
        ax.set_title(f"{_short(tag, circ)}\n{verdict}", fontsize=7.5)
        ax.tick_params(labelsize=7)
    for ax in axes[n:]:
        ax.axis("off")
    axes[0].legend(fontsize=7, loc="upper left", frameon=False)
    for ax in axes[(nr - 1) * nc:]:
        ax.set_xlabel("δ (ms)", fontsize=7)
    for ax in axes[::nc]:
        ax.set_ylabel("duration RMS (ms)", fontsize=7)
    fig.suptitle("M06-07  Anchor-clock offset sensitivity: S1→S2 duration RMS when both target "
                 "anchors are shifted by a common δ\n(folds and labels fixed; P = ±65 ms "
                 "pre-registered; dotted = δ where session R-adopt fails)", fontsize=8.5)
    foot(fig, NOTE + " K0 does not use the target anchors; D and K1b do. Jumps: laps failing "
         "R-cross at some δ are scored with the R-fail penalty (2 × D's largest error at that "
         "δ), which also moves K0 where K0 has failed laps. Real telemetry; δ is a sensitivity "
         "input, not a measurement.")
    fig.tight_layout(rect=(0, 0.04, 1, 0.94))
    fig.savefig(FIG / "m06_07_offset_sensitivity.png")
    plt.close(fig)


def fig8_cross_circuit():
    ct = pd.read_csv(A2 / "primary_circuit.csv")
    g2 = json.loads((A2 / "g2.json").read_text())
    piv = ct.pivot(index="circuit", columns="method", values="rms")
    piv = piv.loc[piv.D.sort_values().index]
    fails = ct.pivot(index="circuit", columns="method", values="failures").loc[piv.index]
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(7.6, 0.32 * len(piv) + 1.9),
                                 gridspec_kw=dict(width_ratios=[1.6, 1]))
    y = np.arange(len(piv))
    for yy, (c, r) in zip(y, piv.iterrows()):
        ax.plot([r.D, r.K0], [yy, yy], color="#bbbbbb", lw=1.2, zorder=1)
        ax.text(max(r.D, r.K0) + 2, yy, f"{r.K0 - r.D:+.1f}", va="center", fontsize=7)
        if fails.loc[c, "D"] > 0:
            nf = int(fails.loc[c, "D"])
            ax.text(max(r.D, r.K0) + 2, yy - 0.42,
                    f"incl. {nf} D failure{'s' if nf > 1 else ''} (R-fail penalty)",
                    fontsize=6, ha="left", color=COL["D"])
    ax.scatter(piv.D, y, color=COL["D"], s=28, label="frozen D", zorder=2, marker="s")
    ax.scatter(piv.K0, y, color=COL["K0"], s=28, label="K0 (plain C)", zorder=3)
    ax.set_yticks(y, list(piv.index), fontsize=7.5)
    ax.set_xlabel("S1→S2 duration RMS (ms)")
    ax.axvline(17.68, color="#222222", lw=0.8, ls="--")
    ax.legend(fontsize=7, loc="lower right", frameon=False)
    lo, hi = g2["i_ci"]
    ax.set_title(f"K0 − D per circuit (ms); circuit-weighted −{g2['i_improvement_ms']:.1f} ms,\n"
                 f"95 % circuit-bootstrap CI [{lo:.1f}, {hi:.1f}]; G2 {g2['G2_status']}",
                 fontsize=8)
    pc = pd.DataFrame(g2["iv"]["per_circuit"]).T.loc[piv.index]
    bx.axvspan(0.90, 0.98, color="#dddddd", alpha=0.6, lw=0)
    bx.scatter(pc.cov_speed, y, color="#009E73", s=22, label="speed-only band")
    bx.scatter(pc.cov_const, y, color="#999999", s=22, marker="D", label="constant band")
    bx.set_yticks(y, [""] * len(y))
    bx.set_xlim(0.8, 1.0)
    bx.set_xlabel("coverage of |e| ≤ 2σ̂ (nested LOCO)")
    bx.set_title("(iv) band coverage; target 0.90–0.98", fontsize=8)
    bx.legend(fontsize=7, loc="lower left", frameon=False)
    fig.suptitle(f"M06-08  Cross-circuit development result ({len(piv)} circuits, one Q "
                 "session each)", fontsize=9)
    foot(fig, NOTE + " Dashed line: B50 level (defined on the validation panel only). "
         "Circuits sorted by D's RMS.")
    fig.tight_layout(rect=(0, 0.04, 1, 0.95))
    fig.savefig(FIG / "m06_08_cross_circuit.png")
    plt.close(fig)


if __name__ == "__main__":
    import sys

    FIG.mkdir(parents=True, exist_ok=True)
    if sys.argv[1:] == ["v2"]:
        for f in (fig7_offsets, fig8_cross_circuit):
            f()
            print("ok", f.__name__)
        raise SystemExit
    for f in (fig1_primary, fig2_paired, fig3_mechanism, fig4_lag, fig5_adversarial, fig6_e2):
        f()
        print("ok", f.__name__)
