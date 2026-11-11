"""M02b Suzuka development figure from saved outputs (no recomputation).

Run from the repository root after m02b_suzuka_development.py:
    python scripts/m02b_figures.py
"""

from __future__ import annotations

from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "outputs" / "generated" / "m02b"


def main():
    H = pd.read_csv(OUT / "suzuka_heldout_all_methods.csv")
    C = np.load(OUT / "suzuka_ver_nor_curves.npz")
    fig = plt.figure(figsize=(16, 9.5))
    gs = fig.add_gridspec(2, 2, height_ratios=[1, 1.15], hspace=0.38, wspace=0.22)

    ax = fig.add_subplot(gs[0, 0])
    order = ["A", "B", "C", "D", "E-time", "E-dist", "E-path"]
    data = [H[H.method == m].err_ms.dropna() for m in order]
    ax.boxplot(data, tick_labels=[f"{m}\nSD {d.std():.0f}" for m, d in zip(order, data)],
               showfliers=True, flierprops=dict(markersize=3, alpha=0.4))
    ax.axhline(0, color="0.6", lw=0.8)
    ax.set_ylabel("Held-out timing-line error (ms)")
    ax.set_title("Withheld S1/S2 crossing time, leave-one-team-out\n100 laps, 20 drivers, "
                 "200 events (internal development validation)", fontsize=10)

    ax = fig.add_subplot(gs[0, 1])
    e = H[H.method == "E-path"].dropna(subset=["sd_ms"])
    z_m = e.err_ms / e.sd_ms
    z_g = e.err_ms / np.hypot(e.sd_ms, e.gap_sd_ms)
    bins = np.linspace(-15, 15, 61)
    ax.hist(z_m, bins=bins, histtype="step", lw=2, color="tab:red",
            label=f"model SD only: |z|<2 {np.mean(np.abs(z_m) < 2):.0%}")
    ax.hist(z_g, bins=bins, histtype="step", lw=2, color="black",
            label=f"+ gap term: |z|<2 {np.mean(np.abs(z_g) < 2):.0%}")
    xx = np.linspace(-4, 4, 200)
    ax.plot(xx, len(e) * (bins[1] - bins[0]) * np.exp(-xx**2 / 2) / np.sqrt(2 * np.pi),
            color="tab:green", lw=1.5, label="calibrated N(0,1) (nominal 95%)")
    ax.set_xlabel("z = held-out error / predicted SD (E-path)")
    ax.set_ylabel("Events")
    ax.set_title("Uncertainty calibration FAILS on real data\n(well calibrated on synthetic: "
                 "|z|<2 98%)", fontsize=10)
    ax.legend(frameon=False, fontsize=8.5)

    ax = fig.add_subplot(gs[1, :])
    g, vmed = C["grid"], C["vmed"]
    slow = vmed < 150 / 3.6
    ax.fill_between(g, -0.45, 0.45, where=slow, color="0.88", step="mid",
                    label="median speed < 150 km/h")
    for name, col, lw in (("E-time", "tab:red", 1.0), ("E-dist", "tab:blue", 1.0),
                          ("E-path", "black", 1.8)):
        ax.plot(g, C[f"d_{name}"], color=col, lw=lw, label=name)
    sd = C["sd_E-path"]
    ax.fill_between(g, C["d_E-path"] - 2 * sd, C["d_E-path"] + 2 * sd, color="0.3", alpha=0.25,
                    label="E-path ±2σ, model only (UNDER-STATED ~4x on held-out data)")
    for x, lab in ((float(C["s1"]), "S1"), (float(C["s2"]), "S2")):
        ax.axvline(x, color="tab:green", ls=":")
        ax.text(x + 15, 0.38, lab, color="tab:green")
    ax.set_xlim(0, g[-1])
    ax.set_ylim(-0.45, 0.45)
    ax.set_xlabel("Station on leave-two-teams-out Suzuka reference (m, 0 = finish line)")
    ax.set_ylabel("Cumulative ΔT, lap A − lap B (s)")
    ax.set_title("Registration diagnostic on one illustrative lap pair (2025 Suzuka Q, VER lap 16 "
                 "vs NOR lap 14): method-dependent steps concentrate in slow zones.\n"
                 "NOT a performance comparison: local differences are unresolved until the "
                 "uncertainty model is recalibrated.", fontsize=10)
    ax.legend(loc="lower left", fontsize=8.5, ncol=3, frameon=False)
    ax.grid(alpha=0.25)
    fig.suptitle("M02b | Method E prototype, Suzuka development diagnostics", fontsize=12.5)
    fig.text(0.01, 0.005, "Source: FastF1 3.9.2 cache, 2025 Japanese GP qualifying. Development "
             "session only; LOTO = leave-one-team-out reference and timing-line stations. "
             "Official timing lines used to fit a lap are calibration inputs, not evidence.",
             fontsize=8, alpha=0.75)
    fig.savefig(OUT / "m02b_suzuka_development.png", dpi=150, bbox_inches="tight")
    print("saved", OUT / "m02b_suzuka_development.png")


def _cluster_sd(df, col, rng, n=2000):
    groups = [g[col].to_numpy() for _, g in df.groupby("drv")]
    bs = [np.std(np.concatenate([groups[i] for i in rng.integers(0, len(groups), len(groups))]),
                 ddof=1) for _ in range(n)]
    return np.std(np.concatenate(groups), ddof=1), *np.percentile(bs, [2.5, 97.5])


def evidence_figure():
    """Method comparison, paired bootstrap, error correlation, calibration and sensitivity,
    computed only from saved M02b result tables."""
    H = pd.read_csv(OUT / "suzuka_heldout_all_methods.csv")
    A = pd.read_csv(OUT / "suzuka_anchor_noise.csv")
    Sv = pd.read_csv(OUT / "suzuka_sensitivity.csv")
    Gd = pd.read_csv(OUT / "suzuka_lambda_grid.csv")
    rng = np.random.default_rng(0)
    order = ["A", "B", "C", "D", "E-time", "E-dist", "E-path"]
    fig, ax = plt.subplots(2, 3, figsize=(18, 10))

    a = ax[0, 0]
    for i, m in enumerate(order):
        g = H[H.method == m]
        sd, lo, hi = _cluster_sd(g, "err_ms", rng)
        a.errorbar(i, sd, yerr=[[sd - lo], [hi - sd]], fmt="o", color="k", capsize=4)
        for line, mk, col in (("s1", "^", "tab:blue"), ("s2", "v", "tab:red")):
            a.plot(i + 0.18, g[g.line == line].err_ms.mean(), mk, color=col,
                   label=f"mean error at {line.upper()}" if i == 0 else None)
    a.axhline(0, color="0.7", lw=0.8)
    a.set_xticks(range(len(order)), order)
    a.set_ylabel("ms")
    a.set_title("Held-out timing-line error: SD (95% driver-cluster CI)\nand mean bias at "
                "S1 / S2, 200 events", fontsize=10)
    a.legend(frameon=False, fontsize=8.5)

    a = ax[0, 1]
    W = H[H.method.isin(["D", "E-path"])].pivot_table(index=["drv", "lap", "line"],
                                                      columns="method", values="err_ms")
    W = W.dropna().reset_index()
    drivers = W.drv.unique()
    grp = {d: W[W.drv == d] for d in drivers}
    diff = []
    for _ in range(4000):
        s = pd.concat([grp[d] for d in rng.choice(drivers, len(drivers))])
        diff.append(s["E-path"].std() - s["D"].std())
    est = W["E-path"].std() - W["D"].std()
    lo, hi = np.percentile(diff, [2.5, 97.5])
    a.hist(diff, bins=50, color="0.6")
    a.axvline(0, color="k", lw=1)
    a.axvline(est, color="tab:red", lw=2, label=f"observed {est:+.1f} ms")
    a.axvspan(lo, hi, color="tab:red", alpha=0.12, label=f"95% CI [{lo:+.1f}, {hi:+.1f}]")
    a.set_xlabel("SD(E-path) − SD(D), ms (paired, same 200 events)")
    a.set_title("Paired driver-cluster bootstrap: D is more accurate\nat withheld timing lines "
                "(development data only)", fontsize=10)
    a.legend(frameon=False, fontsize=8.5)

    a = ax[0, 2]
    C = H.pivot_table(index=["drv", "lap", "line"], columns="method",
                      values="err_ms").dropna()[order].corr()
    im = a.imshow(C.to_numpy(), vmin=-1, vmax=1, cmap="RdBu_r")
    a.set_xticks(range(len(order)), order, rotation=45)
    a.set_yticks(range(len(order)), order)
    for i in range(len(order)):
        for j in range(len(order)):
            a.text(j, i, f"{C.iloc[i, j]:.2f}", ha="center", va="center", fontsize=7.5)
    fig.colorbar(im, ax=a, fraction=0.046)
    a.set_title("Correlation of held-out errors between methods\nE ≈ C (0.90); D ≈ independent "
                "(≤0.39): error is mostly method-specific", fontsize=10)

    a = ax[1, 0]
    a.plot(A.s_anchor_ms, A.cover1, "o-", label="|z| < 1")
    a.plot(A.s_anchor_ms, A.cover2, "s-", label="|z| < 2")
    a.axhline(0.68, color="tab:blue", ls=":")
    a.axhline(0.95, color="tab:orange", ls=":")
    a.set_xlabel("Added per-event timing noise σ_ε (ms)")
    a.set_ylabel("Coverage of held-out errors")
    a.set_title("E-path uncertainty coverage vs added noise term\n(error SD unchanged at "
                f"{A.sd.iloc[0]:.0f} ms; PROVISIONAL empirical calibration)", fontsize=10)
    a.legend(frameon=False, fontsize=8.5)

    a = ax[1, 1]
    Sv = Sv.iloc[::-1]
    cols = ["tab:red" if v == "chosen" else "0.55" for v in Sv.variant]
    a.barh(Sv.variant, Sv.rms, color=cols)
    a.set_xlim(40, 47)
    a.set_xlabel("Held-out RMS error (ms), half the laps  [axis starts at 40 ms]")
    a.set_title("E-path one-at-a-time sensitivity\n(all variants within about ±2 ms)", fontsize=10)

    a = ax[1, 2]
    for lam_n, mk in zip(sorted(Gd.lam_n.unique()), ("o", "s", "^")):
        g = Gd[Gd.lam_n == lam_n]
        a.plot(g.lam_c, g.rms, marker=mk, label=f"λ_n = {lam_n:g} m³")
    a.set_xscale("log")
    a.set_xlabel("λ_c (m), distance-domain correction stiffness")
    a.set_ylabel("Held-out RMS (ms)")
    a.set_title("Smoothing selection: optimum at grid edge (λ_c = 10⁷)\nrange 43.5–46.7 ms",
                fontsize=10)
    a.legend(frameon=False, fontsize=8.5)

    fig.suptitle("M02b | Suzuka development evidence (leave-one-team-out; internal, NOT "
                 "independent validation)", fontsize=12.5)
    fig.text(0.01, 0.005, "Source: outputs of scripts/m02b_suzuka_development.py and "
             "m02b_anchor_noise.py on FastF1 3.9.2 cached 2025 Japanese GP qualifying. "
             "Bootstrap resamples drivers (laps and pairs are not independent).",
             fontsize=8, alpha=0.75)
    fig.tight_layout(rect=(0, 0.02, 1, 0.97))
    fig.savefig(OUT / "m02b_suzuka_evidence.png", dpi=150, bbox_inches="tight")
    print("saved", OUT / "m02b_suzuka_evidence.png")


if __name__ == "__main__":
    main()
    evidence_figure()
