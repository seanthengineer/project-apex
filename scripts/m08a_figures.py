"""M08A figures (docs/research/m08a/figures/), from the published M08A result tables and the
git-ignored per-lap target table (outputs/generated/m08a/target/laps.csv).

  m08a_01_line_displacement   K0's per-line error against the error the position stream's
                              displacement at the official line time predicts (all laps)
  m08a_02_cota_target_laps    COTA 2018: K0 duration error on screened folds, lap by lap,
                              split by the lap's own position integrity
  m08a_03_d_response          mean change of D's and K0's target-lap duration per applied
                              label error, Portimao 2021 and Paul Ricard 2022
  m08a_04_claim_matrix        claims x concerns: the ceiling each concern imposes, and the
                              final eligibility of each claim

Colours: methods Okabe-Ito as in M06/M08 (K0 blue, D vermilion); eligibility uses the
ordered status palette with text labels, never colour alone.

Run:  python scripts/m08a_figures.py
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "docs" / "research" / "m08a" / "results"
FIG = ROOT / "docs" / "research" / "m08a" / "figures"
LAPS = ROOT / "outputs" / "generated" / "m08a" / "target" / "laps.csv"
DPI = 200
K0, D, GREY = "#0072B2", "#D55E00", "#8c8c8c"
ELIG = {"supported": "#1a7f4b", "conditional": "#d9a400", "exploratory": "#e07b00",
        "prohibited": "#b3261e"}
ELIG_RANK = {"supported": 0, "conditional": 1, "exploratory": 2, "prohibited": 3}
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


def fig_line_displacement(d: pd.DataFrame):
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.9))
    fig.subplots_adjust(left=0.07, right=0.98, top=0.86, bottom=0.27, wspace=0.25)
    for ax, line in zip(axes, ("s1", "s2")):
        for col, lab, sub in (("K0_e_" + line, "M06 panel + M08 sessions (K0, original folds)",
                               d), ("K0-scr_e_" + line, "M08 sessions (K0, screened folds)",
                                    d)):
            if col not in sub:
                continue
            x = -1e3 * sub[f"along_{line}_m"] / sub[f"v_{line}_ms"]
            y = sub[col]
            ok = np.isfinite(x) & np.isfinite(y)
            disp = ok & sub.truth_displaced
            clean = ok & ~sub.truth_displaced
            ax.scatter(x[clean], y[clean], s=6, alpha=0.35, color=K0 if "scr" not in col
                       else "#56B4E9", label=f"{lab}: position within 50 m of the line (proxy)",
                       edgecolors="none")
            if disp.any():
                ax.scatter(x[disp], y[disp], s=22, marker="x", color=D,
                           label="more than 50 m from the official line (proxy; COTA 2018)")
        lim = 8000
        ax.plot([-lim, lim], [-lim, lim], color="#333333", lw=0.8, ls="--",
                label="error = predicted from the displacement")
        ax.set_xscale("symlog", linthresh=100)
        ax.set_yscale("symlog", linthresh=100)
        ax.set_xlim(-lim, lim)
        ax.set_ylim(-lim, lim)
        ax.set_xlabel(f"error predicted by the position displacement at {line.upper()} "
                      "(-along / v, ms)")
        ax.set_ylabel(f"K0 error at withheld {line.upper()} (ms)")
        ax.set_title(f"{line.upper()} line")
    h, labels = axes[0].get_legend_handles_labels()
    seen = {}
    for hh, ll in zip(h, labels):
        seen.setdefault(ll, hh)
    fig.legend(seen.values(), seen.keys(), loc="upper center", ncol=2, fontsize=7,
               frameon=False, bbox_to_anchor=(0.5, 0.995))
    explain(fig, "Real telemetry · development and previously exposed M08 sessions · FastF1 "
            "3.9.2 · the line positions read official interior times (evaluation only)",
            "a consistency check on shared inputs: the displacement implied by the position "
            "stream at the official S1/S2 time tracks K0's error at that line (r about 0.92; "
            "symmetric-log axes, linear within +/-100 ms).",
            "independent evidence, which record is displaced (position clock or official "
            "time), or a cause of the unexplained ~40 ms term.", y=0.01)
    save(fig, "m08a_01_line_displacement.png")


def fig_cota(d: pd.DataFrame):
    c = d[d.session == "2018_United_States_Grand_Prix"].copy()
    c = c.dropna(subset=["K0-scr_e_dur"]).sort_values("K0-scr_e_dur", key=np.abs)
    fig, ax = plt.subplots(figsize=(10, 4.6))
    fig.subplots_adjust(left=0.08, right=0.98, top=0.86, bottom=0.27)
    xi = np.arange(len(c))
    y = np.abs(c["K0-scr_e_dur"].to_numpy())
    disp = c.truth_displaced.to_numpy()
    flag = c.flagged.to_numpy()
    ax.bar(xi[~disp], y[~disp], color=K0, width=0.8, label="position at S1/S2 within the 50 m proxy")
    ax.bar(xi[disp], y[disp], color=D, width=0.8,
           label="position more than 50 m from the official line at S1 or S2 (proxy)")
    ax.scatter(xi[flag], y[flag] * 1.25 + 3, marker="v", s=12, color="#333333",
               label="label-free target-lap flag (anchor, kinematic, consensus or lag)")
    ax.set_yscale("log")
    ax.set_xlabel("COTA 2018 cohort laps, ordered by |error|")
    ax.set_ylabel("|K0 duration error|, screened folds (ms)")
    rms_c = float(np.sqrt(np.mean(c.loc[~c.truth_displaced, "K0-scr_e_dur"] ** 2)))
    rms_d = float(np.sqrt(np.mean(c.loc[c.truth_displaced, "K0-scr_e_dur"] ** 2)))
    ax.set_title(f"COTA 2018 after reference repair: RMS {rms_c:.0f} ms on {int((~disp).sum())}"
                 f" laps within the proxy, {rms_d:,.0f} ms on {int(disp.sum())} beyond it")
    ax.legend(fontsize=7, loc="upper left", frameon=False)
    explain(fig, "Real telemetry · COTA 2018, previously exposed M08 prospective session · "
            "post-hoc diagnostic",
            "after reference screening the largest errors sit on the 13 laps with large "
            "position-versus-official-line disagreement; the label-free flags miss 3 of them "
            "and flag 34 of the other 84.",
            "that the repaired reference corrects target-lap timing, why the flags fire on "
            "the 34, or a valid exclusion policy (TL-1 is defined but not evaluated).")
    save(fig, "m08a_02_cota_target_laps.png")


def fig_d_response(cond: pd.DataFrame):
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.4), sharey=True)
    fig.subplots_adjust(left=0.08, right=0.98, top=0.85, bottom=0.27, wspace=0.08)
    names = {"2021_Portuguese_Grand_Prix_Q": "Portimão 2021",
             "2022_French_Grand_Prix_Q": "Paul Ricard 2022"}
    for ax, (s, nm) in zip(axes, names.items()):
        for m, col, mk in (("D", D, "o"), ("K0", K0, "s")):
            x = cond[(cond.session == s) & (cond.method == m) & (cond.cond == "target")]
            x = x.sort_values("e_ms")
            ax.plot(x.e_ms, x.mean_change_ms, marker=mk, color=col, lw=1.4,
                    label=f"{m}: mean change of the predicted duration")
        e = np.array([-150, 150])
        ax.plot(e, 0.05 * e, color=GREY, ls=":", lw=1, label="slope +/-0.05 (frozen limit)")
        ax.plot(e, -0.05 * e, color=GREY, ls=":", lw=1)
        ax.axhline(0, color="#333333", lw=0.6)
        ax.set_xticks([-150, -50, -20, 20, 50, 150])
        ax.set_xlabel("applied label error e (ms; consistent: S1T - e, S2T + e)")
        ax.set_title(f"{nm}: target-lap pathway only")
    axes[0].set_ylabel("mean prediction change (ms)")
    axes[0].legend(fontsize=7, frameon=False, loc="lower right")
    explain(fig, "Real telemetry · development counterfactuals (FastF1 re-derives the laps "
            "from rewritten TimingData) · seed 20261130",
            "in the target-only condition D's duration moves at every error level, with the "
            "same sign for positive and negative errors, so its fitted slope (+0.18 and "
            "-0.15) summarises a non-proportional response; K0 moves by at most 0.21 ms.",
            "how often such label errors occur in real provider data, or that they "
            "contaminated M06's K0 against D contrast.")
    save(fig, "m08a_03_d_response.png")


def fig_claims(claims: pd.DataFrame, dep: pd.DataFrame):
    concerns = [c for c in dep.columns if c != "claim"]
    order = claims.assign(r=claims.eligibility.map(ELIG_RANK)).sort_values(["r", "chapter"])
    m = dep.set_index("claim").loc[order.claim]
    fig, ax = plt.subplots(figsize=(10, 12))
    fig.subplots_adjust(left=0.33, right=0.97, top=0.96, bottom=0.17)
    for i, cid in enumerate(order.claim):
        for j, cn in enumerate(concerns):
            v = m.loc[cid, cn]
            if isinstance(v, str) and v:
                lvl = v.split(" ")[0]
                passed = lvl == "supported"     # reached, but its mitigation check passed
                ax.add_patch(plt.Rectangle((j, i), 0.92, 0.85,
                                           color="#d0d0d0" if passed else ELIG[lvl],
                                           alpha=0.9))
                ax.text(j + 0.46, i + 0.45, "passed" if passed else lvl[:4], ha="center",
                        va="center", fontsize=5.3, color="#333333" if passed else "white")
        e = order.set_index("claim").loc[cid, "eligibility"]
        ax.add_patch(plt.Rectangle((len(concerns) + 0.3, i), 1.6, 0.85, color=ELIG[e]))
        ax.text(len(concerns) + 1.1, i + 0.45, e, ha="center", va="center", fontsize=6,
                color="white", fontweight="bold")
    ax.set_xlim(0, len(concerns) + 2)
    ax.set_ylim(len(order), 0)
    ax.set_xticks([j + 0.46 for j in range(len(concerns))] + [len(concerns) + 1.1])
    ax.set_xticklabels(concerns + ["ELIGIBILITY"], rotation=60, ha="right", fontsize=6.5)
    ax.set_yticks([i + 0.45 for i in range(len(order))])
    ax.set_yticklabels([f"{c}  [{k}]" for c, k in zip(order.claim, order.chapter)],
                       fontsize=6.3)
    ax.grid(False)
    ax.set_title("Which open or mitigated concern reaches which claim (ceiling it imposes), "
                 "and the derived eligibility", fontsize=9)
    explain(fig, "Evidence registry 1.0 (M08A) · rules R1-R6 of the governance specification "
            "· blank: the concern does not reach the claim · grey 'passed': reached, but the "
            "claim passed the concern's mitigation check",
            "restriction is dependency-local: the label-pathway concern (C-R0) reaches timing "
            "and comparison claims (through scoring or lap eligibility) but no direct speed, "
            "gear or classification observation.",
            "new scientific results; each claim keeps its original verdict.", y=0.005)
    save(fig, "m08a_04_claim_matrix.png")


def main():
    d = pd.read_csv(LAPS)
    for c in ("truth_displaced", "flagged"):
        d[c] = d[c].astype(bool)
    fig_line_displacement(d)
    fig_cota(d)
    fig_d_response(pd.read_csv(RES / "r0" / "conditional.csv"))
    fig_claims(pd.read_csv(RES / "claims" / "claims.csv"),
               pd.read_csv(RES / "claims" / "dependency_matrix.csv", keep_default_na=False))


if __name__ == "__main__":
    main()
