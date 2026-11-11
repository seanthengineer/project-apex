"""M02b synthetic known-answer study (no FastF1 data needed).

Monte Carlo laps on the synthetic figure-eight with realistic imperfections (irregular
0.16-1.04 s sampling, 33 ms position jitter, 0.1 m / 1 km/h quantisation, speed-scale
error, 0.09 s car lag, different driven lines). Compares methods A, B, C, D, E-time,
E-dist and E-path against exact truth; tests uncertainty calibration, gap sensitivity, lag
misspecification and whether slow-corner "steps" appear where the true delta has none.

Run from the repository root:  python scripts/m02b_synthetic_study.py
Outputs: outputs/generated/m02b/synthetic_*.csv, synthetic_summary.txt, figures.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from apex.alignment.baselines import method_a, method_b, method_c, method_d  # noqa: E402
from apex.alignment.method_e import LineStations, MethodEConfig, fit_method_e  # noqa: E402
from apex.alignment.synthetic import (  # noqa: E402
    SimOptions,
    figure_eight_circuit,
    simulate_lap,
    speed_profile,
)
from apex.alignment.types import RawLap  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "outputs" / "generated" / "m02b"
OUT.mkdir(parents=True, exist_ok=True)
N_LAPS = 24
CFG = MethodEConfig()


def methods(cfg):
    return {
        "A": lambda r, ref, ln: method_a(r, ref, ln, cfg),
        "B": lambda r, ref, ln: method_b(r, ref, ln, cfg),
        "C": lambda r, ref, ln: method_c(r, ref, ln, cfg),
        "D": lambda r, ref, ln: method_d(r, ref, ln, cfg),
        "E-time": lambda r, ref, ln: fit_method_e(r, ref, ln, replace(cfg, domain="time")),
        "E-dist": lambda r, ref, ln: fit_method_e(r, ref, ln, cfg),
        "E-path": lambda r, ref, ln: fit_method_e(r, ref, ln, replace(cfg, path_model=True)),
    }


def withheld(raw: RawLap, which: str) -> RawLap:
    return RawLap(**{**raw.__dict__, "anchors": raw.anchors.withhold(which)})


def sim_set(ref, kappa, prof, n, seed0=100):
    rng = np.random.default_rng(seed0)
    laps = []
    for i in range(n):
        o = SimOptions(speed_offset=rng.uniform(-1.0, 0.5), speed_scale=rng.normal(1.003, 0.002),
                       lag=0.09, pos_jitter=0.033, lateral_amp=rng.uniform(0, 3.0),
                       lateral_waves=int(rng.integers(3, 12)), t0=1000.0 + 300 * i)
        laps.append(simulate_lap(ref, kappa, o, seed=seed0 + i, profile=prof))
    return laps


def main():
    ref, kappa = figure_eight_circuit()
    prof = speed_profile(ref, kappa)
    laps = sim_set(ref, kappa, prof, N_LAPS)
    L = ref.length
    sig_v, v_ref = prof
    slow = sig_v[v_ref < 35.0]
    lines = LineStations(laps[0][1].s1, laps[0][1].s2, L)
    grid = np.arange(0.0, L, 5.0)
    lines_txt = [f"Synthetic circuit: L={L:.0f} m, v {v_ref.min()*3.6:.0f}-{v_ref.max()*3.6:.0f} "
                 f"km/h, slow zones (<126 km/h) {slow.min():.0f}-{slow.max():.0f} m region(s)"]

    # ---- 1. held-out anchors and full-lap error, all methods
    rows, tracks = [], {}
    M = methods(CFG)
    for i, (raw, truth) in enumerate(laps):
        for name, fn in M.items():
            full = fn(raw, ref, lines)
            e = full.time_at(grid) - truth.time_at(grid)
            tracks[(name, i)] = (full, truth)
            rec = dict(lap=i, method=name, rms_ms=1e3 * np.sqrt(np.mean(e**2)),
                       max_ms=1e3 * np.max(np.abs(e)))
            for w, s_line, t_line in (("s1", lines.s1, raw.anchors.t_s1),
                                      ("s2", lines.s2, raw.anchors.t_s2)):
                tr = fn(withheld(raw, w), ref, lines)
                rec[f"e_{w}_ms"] = 1e3 * (tr.time_at(np.array([s_line]))[0] - t_line)
                if name.startswith("E-") and name != "E-time":
                    rec[f"sd_{w}_ms"] = 1e3 * tr.time_sd(np.array([s_line]))[0]
            if name.startswith("E-") and name != "E-time":
                sd = full.time_sd(grid)
                rec["z_cover1"] = float(np.mean(np.abs(e) < sd))
                rec["z_cover2"] = float(np.mean(np.abs(e) < 2 * sd))
            rows.append(rec)
    R = pd.DataFrame(rows)
    R.to_csv(OUT / "synthetic_methods.csv", index=False)
    lines_txt.append("\n[1] Per-lap results, 24 synthetic laps (truth known). ms.")
    agg = R.groupby("method").agg(
        rms=("rms_ms", "mean"), max=("max_ms", "max"),
        s1_sd=("e_s1_ms", "std"), s1_mean=("e_s1_ms", "mean"),
        s2_sd=("e_s2_ms", "std"), s2_mean=("e_s2_ms", "mean")).round(1)
    lines_txt.append(agg.to_string())
    for mname in ("E-dist", "E-path"):
        E = R[R.method == mname]
        z = np.concatenate([E.e_s1_ms / E.sd_s1_ms, E.e_s2_ms / E.sd_s2_ms])
        lines_txt.append(
            f"{mname} uncertainty calibration: held-out |z|<1 {np.mean(np.abs(z)<1):.2f}, |z|<2 "
            f"{np.mean(np.abs(z)<2):.2f} (nominal 0.68/0.95); along-lap coverage 1sd "
            f"{E.z_cover1.mean():.2f}, 2sd {E.z_cover2.mean():.2f}")

    # ---- 2. pairwise delta errors and slow-corner step artefacts
    prow = []
    for i in range(0, N_LAPS - 1, 2):
        for name in M:
            (ta, tra), (tb, trb) = tracks[(name, i)], tracks[(name, i + 1)]
            d_est = (ta.time_at(grid) - ta.time_at(np.array([0.0]))[0]) - (
                tb.time_at(grid) - tb.time_at(np.array([0.0]))[0])
            d_true = (tra.time_at(grid) - tra.time_at(0.0)) - (trb.time_at(grid) - trb.time_at(0.0))
            err = d_est - d_true
            # artefact: largest error change over any 60 m window
            k = 12
            jump = np.max(np.abs(err[k:] - err[:-k]))
            in_slow = np.isin(np.round(grid), np.round(slow)) | (
                np.min(np.abs(grid[:, None] - slow[None, ::20]), axis=1) < 60)
            prow.append(dict(pair=i, method=name, rms_ms=1e3 * np.sqrt(np.mean(err**2)),
                             max_ms=1e3 * np.max(np.abs(err)), jump60_ms=1e3 * jump,
                             slow_max_ms=1e3 * np.max(np.abs(err[in_slow])),
                             fast_max_ms=1e3 * np.max(np.abs(err[~in_slow]))))
            if name in ("E-time", "E-dist", "E-path") and i == 0:
                np.save(OUT / f"synthetic_pair0_err_{name}.npy", np.vstack([grid, err, d_true]))
    P = pd.DataFrame(prow)
    P.to_csv(OUT / "synthetic_pairs.csv", index=False)
    lines_txt.append("\n[2] Pairwise DeltaT error vs truth (12 independent pairs), ms:")
    lines_txt.append(P.groupby("method")[["rms_ms", "max_ms", "jump60_ms", "slow_max_ms",
                                          "fast_max_ms"]].median().round(1).to_string())

    # ---- 3. gap sensitivity: outage at a slow and a fast location, section-time error
    grow = []
    raw0, truth0 = laps[0]
    v_at = np.interp(grid, sig_v, v_ref)
    s_slow = float(grid[np.argmin(v_at)])
    s_fast = float(grid[np.argmax(v_at)])
    for label, s_c in (("slow", s_slow), ("fast", s_fast)):
        t_c = truth0.time_at(s_c) - raw0.anchors.t_start
        for dur in (0.0, 0.5, 1.0, 1.5, 2.0, 3.0):
            for seed in range(5):
                o = SimOptions(lag=0.09, outages=((t_c - dur / 2, t_c + dur / 2),) if dur else ())
                raw, truth = simulate_lap(ref, kappa, o, seed=500 + seed, profile=prof)
                tr = fit_method_e(raw, ref, lines, CFG)
                a, b = s_c - 100.0, s_c + 100.0
                dt, sd = tr.section_time(a, b)
                true_dt = truth.time_at(b) - truth.time_at(a)
                gap_m = dur * np.interp(s_c, sig_v, v_ref)
                grow.append(dict(location=label, outage_s=dur, gap_m=gap_m, seed=seed,
                                 err_ms=1e3 * (dt - true_dt), sd_ms=1e3 * sd))
    G = pd.DataFrame(grow)
    G.to_csv(OUT / "synthetic_gaps.csv", index=False)
    lines_txt.append("\n[3] 200 m section-time error vs outage (both feeds), RMS over 5 seeds:")
    gs = G.groupby(["location", "outage_s"]).agg(
        gap_m=("gap_m", "mean"), rms_err_ms=("err_ms", lambda x: np.sqrt(np.mean(x**2))),
        model_sd_ms=("sd_ms", "mean")).round(1)
    lines_txt.append(gs.to_string())

    # ---- 4. lambda sensitivity (truth-based, for orientation only; selection uses Suzuka)
    lrow = []
    for lam in (1e4, 1e5, 1e6, 1e7, 1e8):
        cfg = replace(CFG, lam_c=lam, compute_cov=False)
        for i, (raw, truth) in enumerate(laps[:8]):
            tr = fit_method_e(withheld(raw, "s2"), ref, lines, cfg)
            e = tr.time_at(grid) - truth.time_at(grid)
            lrow.append(dict(lam_c=lam, lap=i, rms_ms=1e3 * np.sqrt(np.mean(e**2)),
                             e_s2_ms=1e3 * (tr.time_at(np.array([lines.s2]))[0]
                                            - raw.anchors.t_s2)))
    Lm = pd.DataFrame(lrow)
    lines_txt.append("\n[4] E-dist lambda sensitivity (8 laps, S2 withheld):")
    lines_txt.append(Lm.groupby("lam_c").agg(rms_ms=("rms_ms", "mean"),
                                              s2_sd=("e_s2_ms", "std")).round(1).to_string())

    # ---- 5. lag misspecification (true lag 0.09 s), slow vs fast zones
    v_grid = np.interp(grid, sig_v, v_ref)
    slow_m = v_grid < 40.0
    grow2 = []
    for lag_cfg in (0.0, 0.05, 0.09, 0.13, 0.18):
        cfg = replace(CFG, lag=lag_cfg, compute_cov=False, path_model=True)
        for i, (raw, truth) in enumerate(laps[:8]):
            e = fit_method_e(raw, ref, lines, cfg).time_at(grid) - truth.time_at(grid)
            grow2.append(dict(lag=lag_cfg, slow=1e3 * np.sqrt(np.mean(e[slow_m] ** 2)),
                              fast=1e3 * np.sqrt(np.mean(e[~slow_m] ** 2))))
    lines_txt.append("\n[5] Lag misspecification (true 0.09 s), E-path RMS error ms:")
    lines_txt.append(pd.DataFrame(grow2).groupby("lag").mean().round(1).to_string())

    (OUT / "synthetic_summary.txt").write_text("\n".join(lines_txt) + "\n", encoding="utf-8")
    print("\n".join(lines_txt))
    figure(G, P, sig_v, v_ref)


def figure(G, P, sig_v, v_ref):
    fig, ax = plt.subplots(1, 3, figsize=(17, 4.8))
    for name, col in (("E-time", "tab:red"), ("E-dist", "tab:blue"), ("E-path", "black")):
        g, err, d_true = np.load(OUT / f"synthetic_pair0_err_{name}.npy")
        ax[0].plot(g, 1e3 * err, color=col, lw=1.3, label=f"{name} error")
    ax0b = ax[0].twinx()
    ax0b.fill_between(sig_v, 0, v_ref * 3.6, color="0.85", zorder=0)
    ax0b.set_ylabel("Synthetic speed (km/h)", color="0.5")
    ax[0].set_zorder(ax0b.get_zorder() + 1)
    ax[0].patch.set_visible(False)
    ax[0].set_xlabel("Reference station (m)")
    ax[0].set_ylabel("DeltaT error vs truth (ms)")
    ax[0].set_title("Synthetic pair: delta error along the lap\n(truth has no steps)", fontsize=10)
    ax[0].legend(frameon=False, fontsize=9)

    order = ["A", "B", "C", "D", "E-time", "E-dist", "E-path"]
    data = [P[P.method == m].jump60_ms for m in order]
    ax[1].boxplot(data, tick_labels=order)
    ax[1].set_ylabel("Largest 60 m change in delta error (ms)")
    ax[1].set_title("Step artefacts in pairwise delta\n(12 synthetic pairs)", fontsize=10)

    for loc, mk in (("slow", "o"), ("fast", "s")):
        g = G[G.location == loc].groupby("outage_s").agg(
            gap=("gap_m", "mean"), rms=("err_ms", lambda x: np.sqrt(np.mean(x**2))),
            sd=("sd_ms", "mean"))
        ax[2].plot(g.index + 0.24, g.rms, marker=mk, label=f"{loc} section: actual RMS error")
        ax[2].plot(g.index + 0.24, g.sd, marker=mk, ls="--", alpha=0.6,
                   label=f"{loc}: fit (model) SD")
    d = np.linspace(0.24, 3.3, 50)
    ax[2].plot(d, 1e3 * np.hypot(0.013, 0.05 * d**2), color="k", lw=2,
               label="model SD (+) gap term 0.05 s/s^2 x D^2")
    for x, ls in ((0.6, ":"), (1.5, "--")):
        ax[2].axvline(x, color="0.5", ls=ls)
    ax[2].set_xlabel("Longest interval without any sample, D (s)  [warn 0.6, fail 1.5]")
    ax[2].set_ylabel("200 m section-time error (ms)")
    ax[2].set_title("Gap sensitivity (outage in both feeds)", fontsize=10)
    ax[2].legend(frameon=False, fontsize=8)
    fig.suptitle("M02b synthetic known-answer study: figure-eight circuit, realistic sampling "
                 "and noise | development diagnostic", fontsize=11.5)
    fig.tight_layout()
    fig.savefig(OUT / "m02b_synthetic_study.png", dpi=150, bbox_inches="tight")


if __name__ == "__main__":
    main()
