"""M08A supplementary R0 analysis (development panel; the frozen M08 R0 verdict is unchanged).

Inputs
  pre-A2 M08 runs   outputs/generated/m08/r0/<tag>/consistent/          (M08 record)
  A2 re-runs        outputs/generated/m08a/r0dev/r0/<tag>/consistent/   (scripts/m08a_r0_rerun.py)
Both used the same seed (20261130) and the same frozen pipeline; the A2 runner adds the
calibration-only condition (cf_calib), scored-cohort keys and calibration-pool turnover.

Outputs (docs/research/m08a/results/r0/)
  reproduction.csv        per session and condition: are the pre-A2 predictions reproduced?
  pooled_dev_a2.csv       pooled development slopes for every condition, including cf_calib
                          (frozen statistic: apex.integrity.timing.absorption, circuit bootstrap)
  conditional.csv         mean prediction change per applied error level, by circuit, method
                          and condition (response ratio = mean change / error)
  sign_slopes.csv         per circuit, method, condition and error sign: slope through 0
  d_decomposition.csv     D (and K0, LO) at Portimao and Paul Ricard: slopes in cf_target,
                          cf_calib and cf_full with their interaction, and per-fold slopes
  contrast.csv            change of the M06 contrast RMS(K0) - RMS(D) under each condition

Run:  python scripts/m08a_r0_supplement.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import m08_r0_analyse as ra  # noqa: E402
from m08_common import GEN, M06_PANEL, ROOT, tag  # noqa: E402

PRE = GEN / "r0"
A2 = ROOT / "outputs" / "generated" / "m08a" / "r0dev" / "r0"
OUT = ROOT / "docs" / "research" / "m08a" / "results" / "r0"
SESSIONS = [tag(y, e) + "_Q" for y, e in M06_PANEL]
METHODS = ("K0", "D", "K0-LO", "D-LO", "D-all", "D-leak")
FOCUS = ("2021_Portuguese_Grand_Prix_Q", "2022_French_Grand_Prix_Q")


def ols(y, x) -> float:
    y, x = np.asarray(y, float), np.asarray(x, float)
    if len(x) < 3 or np.unique(x).size < 2:
        return float("nan")
    return float(np.polyfit(x, y, 1)[0])


def reproduction(s: str) -> list[dict]:
    a = pd.read_csv(PRE / s / "consistent" / "predictions.csv")
    b = pd.read_csv(A2 / s / "consistent" / "predictions.csv")
    key = ["driver", "lap_number", "method"]
    rows = []
    for cond in ("std", "cf_target", "cf_full"):
        for m in METHODS:
            x = a[(a.cond == cond) & (a.method == m)].set_index(key)
            y = b[(b.cond == cond) & (b.method == m)].set_index(key)
            common = x.index.intersection(y.index)
            hx = x.loc[common, ["h1", "h2"]].to_numpy(float)
            hy = y.loc[common, ["h1", "h2"]].to_numpy(float)
            same = np.all((hx == hy) | (np.isnan(hx) & np.isnan(hy)), axis=1)
            fx = x.loc[common, "fail"].fillna("").astype(str).to_numpy()
            fy = y.loc[common, "fail"].fillna("").astype(str).to_numpy()
            dif = np.abs(hx - hy)
            dmax = float(np.nanmax(dif)) * 1e3 if np.isfinite(dif).any() else 0.0
            rows.append(dict(session=s, cond=cond, method=m, rows_pre=len(x), rows_a2=len(y),
                             common=len(common), identical=int(same.sum()),
                             fail_equal=int((fx == fy).sum()), max_abs_diff_ms=dmax,
                             note="D-leak recentred on the standard median after A2"
                             if m == "D-leak" else ""))
    return rows


def deltas_all() -> pd.DataFrame:
    frames = []
    for s in SESSIONS:
        d = ra.deltas(A2 / s / "consistent", "consistent")
        d["session"] = s
        d["mode"] = "consistent"
        d["panel"] = "development"
        frames.append(d)
    return pd.concat(frames, ignore_index=True)


def conditional(D: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (s, m), g in D.groupby(["session", "method"]):
        for cond in ("target", "calib", "full"):
            col = f"dur_{cond}"
            if col not in g:
                continue
            for e, h in g.groupby("e_ms"):
                x = h[col].dropna()
                if not len(x):
                    continue
                rows.append(dict(session=s, method=m, cond=cond, e_ms=e, laps=len(x),
                                 mean_change_ms=float(x.mean()),
                                 response_ratio=float(x.mean() / e) if e else np.nan,
                                 sd_change_ms=float(x.std(ddof=1)) if len(x) > 1 else np.nan))
    return pd.DataFrame(rows)


def sign_slopes(D: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (s, m), g in D.groupby(["session", "method"]):
        for cond in ("target", "calib", "full"):
            col = f"dur_{cond}"
            if col not in g:
                continue
            for sign, h in (("positive", g[g.e_ms > 0]), ("negative", g[g.e_ms < 0]),
                            ("all", g)):
                x = h[[col, "e_ms"]].dropna()
                if len(x) < 3:
                    continue
                b0 = float((x[col] * x.e_ms).sum() / (x.e_ms ** 2).sum())
                rows.append(dict(session=s, method=m, cond=cond, sign=sign, laps=len(x),
                                 slope_through_origin=b0,
                                 ols_slope=ols(x[col], x.e_ms) if sign == "all" else np.nan))
    return pd.DataFrame(rows)


def decomposition(D: pd.DataFrame) -> pd.DataFrame:
    """Slopes on the COMMON complete cases (laps with all three conditions; review cycle 1,
    finding 10), the interaction fitted to each lap's own difference full - target - calib,
    and the number of laps per condition before restriction."""
    rows = []
    for s in FOCUS:
        for m in ("D", "K0", "D-LO", "K0-LO"):
            g0 = D[(D.session == s) & (D.method == m)]
            g = g0.dropna(subset=["dur_target", "dur_calib", "dur_full", "e_ms"])
            b = {c: ols(g[f"dur_{c}"], g.e_ms) for c in ("target", "calib", "full")}
            resid = g.dur_full - g.dur_target - g.dur_calib
            inter = ols(resid, g.e_ms)
            rows.append(dict(session=s, method=m, fold="all", laps=len(g),
                             laps_target=int(g0.dur_target.notna().sum()),
                             laps_calib=int(g0.dur_calib.notna().sum()),
                             laps_full=int(g0.dur_full.notna().sum()),
                             beta_target=b["target"], beta_calib=b["calib"],
                             beta_full=b["full"], interaction=inter,
                             interaction_rms_ms=float(np.sqrt(np.mean(resid ** 2)))
                             if len(g) else np.nan,
                             mean_abs_full_change_ms=float(g.dur_full.abs().mean()),
                             mean_abs_calib_change_ms=float(g.dur_calib.abs().mean())))
            for team, h in g.groupby("team"):
                rows.append(dict(session=s, method=m, fold=team, laps=len(h),
                                 beta_full=ols(h.dur_full, h.e_ms),
                                 beta_calib=ols(h.dur_calib, h.e_ms),
                                 mean_abs_full_change_ms=float(h.dur_full.abs().mean()),
                                 mean_abs_calib_change_ms=float(h.dur_calib.abs().mean())))
    return pd.DataFrame(rows)


def boundary_moves() -> pd.DataFrame:
    """The derived-boundary pathway: on paired laps, how often FastF1's re-derivation from the
    counterfactual stream moves the lap start, the lap end and the interior session times by
    more than 1 ms, and how often K0's and D's target-lap predictions move."""
    rows = []
    for s in SESSIONS:
        md = A2 / s / "consistent"
        L = pd.read_csv(md / "laps.csv")
        P = L.dropna(subset=["e_s"])
        P = P[P._merge == "both"]
        rec = dict(session=s, paired_laps=len(P))
        for c in ("LapStartTime", "Time", "Sector1SessionTime", "Sector2SessionTime"):
            x, y = P[c + "_std"].to_numpy(float), P[c + "_cf"].to_numpy(float)
            rec[f"{c}_moved"] = int((np.abs(x - y) > 1e-3).sum())
        p = pd.read_csv(md / "predictions.csv")
        for m in ("K0", "D"):
            w = p[p.method == m].pivot_table(index=["driver", "lap_number"], columns="cond",
                                             values=["h1", "dur"], aggfunc="first")
            rec[f"{m}_scored"] = int(w["dur"]["std"].notna().sum())
            rec[f"{m}_h1_moved"] = int(((w["h1"]["cf_target"] - w["h1"]["std"]).abs()
                                        > 1e-6).sum())
            rec[f"{m}_duration_moved"] = int(((w["dur"]["cf_target"] - w["dur"]["std"]).abs()
                                              > 1e-6).sum())
        rows.append(rec)
    return pd.DataFrame(rows)


def contrast() -> pd.DataFrame:
    rows = []
    for s in SESSIONS:
        md = A2 / s / "consistent"
        p = pd.read_csv(md / "predictions.csv")
        L = pd.read_csv(md / "laps.csv")
        L["provenance_ok"] = ra.provenance(L, "consistent")
        good = ra.scored(L) & set(zip(L.driver[L.provenance_ok], L.lap_number[L.provenance_ok]))
        p = p[[(d, int(n)) in good for d, n in zip(p.driver, p.lap_number)]]
        p = p[p.fail.fillna("") == ""]
        p["e"] = 1000 * (p.dur - p.label_dur)
        for cond in ("std", "cf_target", "cf_calib", "cf_full"):
            q = p[p.cond == cond]
            r = {m: float(np.sqrt(np.mean(q[q.method == m].e ** 2)))
                 if (q.method == m).any() else np.nan for m in ("K0", "D")}
            rows.append(dict(session=s, cond=cond, rms_K0=r["K0"], rms_D=r["D"],
                             k0_minus_d=r["K0"] - r["D"], n=int((q.method == "K0").sum())))
    c = pd.DataFrame(rows)
    base = c[c.cond == "std"].set_index("session").k0_minus_d
    c["change_vs_std_ms"] = [r.k0_minus_d - base[r.session] for r in c.itertuples()]
    return c


RESERVE = ROOT / "outputs" / "generated" / "m08a" / "r0reserve" / "r0"


def reserve(tag: str) -> dict:
    """Reserve session (protocol v2, section 4.4): identity control and per-condition slopes
    with a fold-team bootstrap (one circuit; descriptive; the frozen R0 verdict is unchanged)."""
    from apex.integrity.timing import absorption
    out = dict(session=tag)
    idd = RESERVE / tag / "identity"
    if idd.is_dir():
        info = json.loads((idd / "info.json").read_text())
        out.update(ra.identity_check(idd, info))
    cd = RESERVE / tag / "consistent"
    rows = []
    if not out.get("identity_exact"):
        # protocol v2 section 4.4 (review cycle 3, item 28): without an exact identity
        # control the consistent-mode results are not interpreted
        out["withheld"] = "consistent-mode slopes withheld: identity control absent or not exact"
        pd.DataFrame(rows).to_csv(OUT / "reserve_absorption.csv", index=False)
        (OUT / "reserve_r0.json").write_text(json.dumps(out, indent=1, default=str) + "\n")
        return out
    if cd.is_dir():
        out["pathways"] = ra.pathways(cd, tag, "consistent")
        D = ra.deltas(cd, "consistent")
        for m in METHODS:
            for cond in ("target", "calib", "full"):
                col = f"dur_{cond}"
                x = D[(D.method == m)]
                if col not in x or not x[col].notna().any():
                    continue
                x = x[x[col].notna()]
                r = absorption(x[col], x.e_ms, x.team, n_boot=5000)
                rows.append(dict(session=tag, method=m, cond=cond, laps=len(x), **r,
                                 within_beta_max=bool(np.isfinite(r["lo"])
                                                      and -0.05 <= r["lo"] and r["hi"] <= 0.05)))
    pd.DataFrame(rows).to_csv(OUT / "reserve_absorption.csv", index=False)
    (OUT / "reserve_r0.json").write_text(json.dumps(out, indent=1, default=str) + "\n")
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    if len(sys.argv) > 2 and sys.argv[1] == "--reserve":
        print(json.dumps(reserve(sys.argv[2]), indent=1, default=str))
        return
    rep = pd.DataFrame([r for s in SESSIONS for r in reproduction(s)])
    rep.to_csv(OUT / "reproduction.csv", index=False)
    D = deltas_all()
    pooled = pd.DataFrame(ra.pooled_rows(D, "development", "consistent"))
    pooled.to_csv(OUT / "pooled_dev_a2.csv", index=False)
    conditional(D).to_csv(OUT / "conditional.csv", index=False)
    ss = sign_slopes(D)
    ss.to_csv(OUT / "sign_slopes.csv", index=False)
    dec = decomposition(D)
    dec.to_csv(OUT / "d_decomposition.csv", index=False)
    con = contrast()
    con.to_csv(OUT / "contrast.csv", index=False)
    bm = boundary_moves()
    bm.to_csv(OUT / "boundary_moves.csv", index=False)
    print(bm.to_string(index=False))
    turnover = {}
    for s in SESSIONS:
        info = json.loads((A2 / s / "consistent" / "info.json").read_text())
        turnover[s] = dict(pool_std=info.get("calibration_pool_std"),
                           pool_cf=info.get("calibration_pool_cf"),
                           turnover=info.get("calibration_pool_turnover"),
                           key_sets_equal=info.get("predictive_key_sets_equal"),
                           fold_error=info.get("fold_error", ""))
    (OUT / "pool_turnover.json").write_text(json.dumps(turnover, indent=1) + "\n")
    g = rep.groupby(["method", "cond"])[["common", "identical"]].sum()
    print("reproduction:\n", g.to_string())
    cols = ["method", "cond", "sessions", "beta", "lo", "hi", "within_beta_max", "detected"]
    print(pooled[[c for c in cols if c in pooled]].to_string(index=False))
    print(dec[dec.fold == "all"].round(4).to_string(index=False))
    print(con.groupby("cond").change_vs_std_ms.describe().round(3).to_string())
    rng = ss[(ss.sign == "all") & (ss.method.isin(["K0", "D"]))]
    print(rng.pivot_table(index="session", columns=["method", "cond"],
                          values="ols_slope").round(3).to_string())
    print(json.dumps(turnover, indent=0)[:1500])


if __name__ == "__main__":
    main()
