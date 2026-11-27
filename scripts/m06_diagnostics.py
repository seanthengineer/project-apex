"""M06 Stage 1 error diagnosis on the development sessions (exploratory except where a frozen
rule is cited). Each block states the hypothesis, the expected observation and what was seen.

  python scripts/m06_diagnostics.py <tag> [<tag> ...]

Writes outputs/generated/m06/analysis/diagnostics.json and diag_*.csv.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from apex.validation.stats import driver_boot, rms

ROOT = Path(__file__).resolve().parents[1]
G = ROOT / "outputs" / "generated" / "m06"
OUT = G / "analysis"


def icc_oneway(df, group, col):
    """ANOVA ICC(1) of col by group (negative values allowed)."""
    g = df.groupby(group)[col]
    k = g.size()
    n, a = len(df), len(k)
    if a < 2:
        return np.nan
    grand = df[col].mean()
    msb = float(np.sum(k * (g.mean() - grand) ** 2) / (a - 1))
    msw = float(np.sum((df[col] - df[group].map(g.mean())) ** 2) / (n - a))
    k0 = (n - np.sum(k ** 2) / n) / (a - 1)
    return (msb - msw) / (msb + (k0 - 1) * msw)


def cluster_ci(df, stat, cluster="driver", n=2000, seed=20261126):
    groups = [g for _, g in df.groupby(cluster)]
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(n):
        pick = pd.concat([groups[i].assign(**{cluster: f"{cluster}{j}"})
                          for j, i in enumerate(rng.integers(0, len(groups), len(groups)))])
        v = stat(pick)
        if np.isfinite(v):
            vals.append(v)
    return [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))]


def one(tag):
    d = G / "sessions" / tag
    sc = pd.read_csv(d / "scores.csv")
    sc["fail"] = sc["fail"].fillna("")
    es = pd.read_csv(d / "estimates.csv").drop(columns=["team"])
    cf = pd.read_csv(d / "crossfold_c.csv")
    sf = sc[(sc["mask"] == "sf") & (sc.fail == "")]
    out = {}
    piv = sf.pivot_table(index=["driver", "lap_number"], columns="method",
                         values=["e_dur", "e_s1", "e_s2"])
    k0 = sf[sf.method == "K0"].merge(es, on=["driver", "lap_number"])
    # ---- method bias and spread (duration and points)
    out["bias_sd"] = {m: dict(dur_bias=float(g.e_dur.mean()), dur_sd=float(g.e_dur.std()),
                              s1_bias=float(g.e_s1.mean()), s2_bias=float(g.e_s2.mean()))
                      for m, g in sf.groupby("method")}
    # ---- anchor spacing: D point error with anchors one lap apart (sf) vs ~1/3 lap (s1w/s2w)
    sec = sc[(sc["mask"].isin(["s1w", "s2w"])) & (sc.fail == "")]
    out["anchor_spacing_D_point_rms"] = dict(
        sf_s1=rms(piv[("e_s1", "D")]), sf_s2=rms(piv[("e_s2", "D")]),
        s1w=rms(sec[(sec["mask"] == "s1w") & (sec.method == "D")].e_line),
        s2w=rms(sec[(sec["mask"] == "s2w") & (sec.method == "D")].e_line))
    # ---- H3/H11: constant metre offset. Station-equivalent C error at each line (m) and ICC
    k0 = k0.assign(m_s1=-k0.e_s1 / 1e3 * k0.v_s1, m_s2=-k0.e_s2 / 1e3 * k0.v_s2)
    long = pd.concat([k0[["driver", "team", "m_s1"]].rename(columns={"m_s1": "m"}).assign(line="s1"),
                      k0[["driver", "team", "m_s2"]].rename(columns={"m_s2": "m"}).assign(line="s2")])
    h3 = {}
    for line, g in long.groupby("line"):
        h3[line] = dict(icc_driver=icc_oneway(g, "driver", "m"),
                        icc_driver_ci=cluster_ci(g, lambda x: icc_oneway(x, "driver", "m")),
                        icc_team=icc_oneway(g, "team", "m"),
                        mean_m=float(g.m.mean()), sd_m=float(g.m.std()))
    h3["corr_m_s1_m_s2"] = float(np.corrcoef(k0.m_s1, k0.m_s2)[0, 1])
    h3["K1b_vs_K0_duration_rms"] = [rms(piv[("e_dur", "K1b")]), rms(piv[("e_dur", "K0")])]
    h3["K1b_vs_K0_point_rms_s1"] = [rms(piv[("e_s1", "K1b")]), rms(piv[("e_s1", "K0")])]
    h3["b_hat_sd_m"] = float(es.b_sf.std())
    out["H3_H11"] = h3
    # ---- H4: cross-fitted line means (other teams under the target team's fold) as predictor
    rows = []
    for r in k0.itertuples():
        oth = cf[(cf.fold == r.team) & (cf.team != r.team)]
        rows.append(dict(e1=r.e_s1, e2=r.e_s2, c1=oth.e_s1.mean(), c2=oth.e_s2.mean()))
    h4 = pd.DataFrame(rows)
    h4 = h4.dropna()
    out["H4"] = {line: dict(skill=float(1 - np.sum((h4[f"e{i}"] - h4[f"c{i}"]) ** 2)
                                        / np.sum(h4[f"e{i}"] ** 2)),
                            mean_comp=float(h4[f"c{i}"].mean()))
                 for i, line in ((1, "s1"), (2, "s2"))}
    # ---- H1 descriptive: share of C point-error variance explained by tau_hat (no gate)
    tau = 1e3 * k0.tau_sf
    out["H1_descriptive"] = dict(corr_tau_es1=float(np.corrcoef(tau, k0.e_s1)[0, 1]),
                                 corr_tau_es2=float(np.corrcoef(tau, k0.e_s2)[0, 1]),
                                 tau_sd_ms=float(tau.std()), tau_mean_ms=float(tau.mean()),
                                 K1a_point_rms=[rms(piv[("e_s1", "K1a")]),
                                                rms(piv[("e_s2", "K1a")])],
                                 K0_point_rms=[rms(piv[("e_s1", "K0")]),
                                               rms(piv[("e_s2", "K0")])])
    # ---- H6: gaps and removed samples vs |duration error| (K0 and D), Spearman + driver CI
    h6 = {}
    for m in ("K0", "D", "E-path"):
        g = sf[sf.method == m].merge(es, on=["driver", "lap_number"])
        g = g.assign(abs_e=g.e_dur.abs())
        for cov in ("car_gap_sector", "removed_in_sector", "pos_gap_s1", "pos_gap_s2"):
            if g[cov].nunique() < 3:
                h6[f"{m}|{cov}"] = dict(rho=None, note="covariate nearly constant")
                continue
            rho = g[["abs_e", cov]].corr(method="spearman").iloc[0, 1]
            ci = cluster_ci(g, lambda x, c=cov: x[["abs_e", c]].corr(method="spearman")
                            .iloc[0, 1], n=1000)
            h6[f"{m}|{cov}"] = dict(rho=float(rho), ci=ci)
    out["H6"] = h6
    # ---- H8 ranking inside the session (duration RMS)
    out["ranking_duration"] = {m: rms(piv[("e_dur", m)]) for m in
                               sorted(set(sf.method))}
    # ---- within-session paired SD/RMS difference vs D with driver CI (descriptive)
    p = piv["e_dur"].reset_index()
    out["paired_vs_D_driver_ci"] = {}
    for m in ("K0", "K1b", "K1c", "E-path"):
        lo, hi, _ = driver_boot(p, lambda x, m=m: rms(x[m]) - rms(x["D"]), n=2000)
        out["paired_vs_D_driver_ci"][m] = dict(diff=rms(p[m]) - rms(p["D"]), lo=lo, hi=hi)
    # ---- H10: per-lap anchor-free relative lag vs duration error (audit table)
    aud = sorted((G / "stage0").glob(f"audit_clock_{tag}.csv"))
    if aud:
        a = pd.read_csv(aud[0]).rename(columns={"lap_number": "lap_number"})
        cols = (["lagI_first", "lagI_second"] if "lagI_first" in a
                else ["lag_first", "lag_second"])
        a["lag"] = a[cols].mean(axis=1)
        h10 = {}
        for m in ("K0", "D", "E-path"):
            g = sf[sf.method == m].merge(a[["driver", "lap_number", "lag"]],
                                         on=["driver", "lap_number"]).dropna(subset=["lag"])
            h10[m] = dict(n=len(g), corr_lag_edur=float(np.corrcoef(g.lag, g.e_dur)[0, 1]),
                          corr_lag_es1=float(np.corrcoef(g.lag, g.e_s1)[0, 1]))
        out["H10"] = h10
    # ---- H12: cohort laps with an inconsistent official field
    fa = sorted((G / "stage0").glob(f"audit_fields_{tag}.csv"))
    if fa:
        f = pd.read_csv(fa[0])
        co = k0[["driver", "lap_number", "e_dur"]].merge(f, on=["driver", "lap_number"])
        bad = co[(co.s1_dur_resid.abs() > 1e-3) | (co.s3_dur_resid.abs() > 1e-3)]
        out["H12"] = dict(cohort_laps=len(co), inconsistent_s1_or_s3=len(bad),
                          rms_K0_inconsistent=rms(bad.e_dur) if len(bad) else None,
                          rms_K0_consistent=rms(co.drop(bad.index).e_dur))
    return out


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    res = {t: one(t) for t in sys.argv[1:]}
    (OUT / "diagnostics.json").write_text(json.dumps(res, indent=1, default=float))
    print(json.dumps(res, indent=1, default=float))
