"""M08 R0 analysis of the counterfactual runs (scripts/m08_timing_counterfactual.py).

Per session and mode:
  pathways    how often FastF1's derived boundaries, flags, labels and cohort membership
              moved when only the sector VALUES of a lap changed (receipt times fixed);
              clock comparisons are absolute (1 ms, rtol = 0)
  provenance  per lap, the sector values FastF1 kept changed exactly as applied (S1T, S2T)
              and the lap kept its identity (LapTime unchanged where the mode preserves it);
              laps failing this are excluded and counted (review cycle 1, finding 5)
  validity    identity: complete keyed prediction tables (both crossings and every failure
              reason, every condition) identical; consistent: the label moved by the applied
              error (within 1 ms) on label-available paired laps
  absorption  beta = slope of the predicted-duration change on the applied error (ms/ms):
              target-only (cf_target - std), full pipeline (cf_full - std) and, where run,
              calibration-only (cf_calib - std), per method, on the SCORED cohort of both
              derivations; pooled per panel with a circuit-cluster bootstrap
  power       planted leaks: K0's own prediction change plus lambda * e (0.05, 0.10)
  verdict     the frozen rule of protocol section 6.5-6.6, per panel and method, with every
              missing piece of evidence named (review cycle 1, finding 1)

Diagnostics that are not gates: sign-split slopes, share of laps moved, tails, joint slope on
the lap's own and the previous lap's error.

Run:  python scripts/m08_r0_analyse.py   ->  outputs/generated/m08/r0_summary/*.csv
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from m08_common import GEN, M06_PANEL, tag

from apex.integrity.timing import absorption

R0 = GEN / "r0"
OUT = GEN / "r0_summary"
METHODS = ("K0", "D", "K0-LO", "D-LO", "D-all", "D-leak")
GATED = ("K0", "D", "K0-LO", "D-LO")
CONDS = ("target", "full", "calib")
LAMBDAS = (0.05, 0.10)
BETA_MAX = 0.05
PANELS = {
    "development": [tag(y, e) + "_Q" for y, e in M06_PANEL],
    "prospective": [tag(y, e) + "_Q" for y, e in (
        (2018, "United States Grand Prix"), (2025, "Qatar Grand Prix"),
        (2022, "Miami Grand Prix"), (2020, "Eifel Grand Prix"),
        (2022, "Emilia Romagna Grand Prix"), (2021, "Turkish Grand Prix"))],
}
EXPECTED = {"consistent": (-1, +1), "s2only": (0, +1), "physical": (+1, -1),
            "identity": (0, 0)}          # (dS1T, dS2T) in units of the applied error


def panel_of(session):
    for p, tags in PANELS.items():
        if session in tags:
            return p
    return "other"


def provenance(L: pd.DataFrame, mode: str) -> pd.Series:
    """True where the lap's kept S1T/S2T changed exactly as applied and, for modes that keep
    the sector sum, its LapTime is unchanged (lap identity)."""
    a1, a2 = EXPECTED[mode]
    e = L.e_s.fillna(0.0)
    d1 = L.Sector1Time_cf - L.Sector1Time_std
    d2 = L.Sector2Time_cf - L.Sector2Time_std
    ok = ((d1 - a1 * e).abs() <= 5e-4) & ((d2 - a2 * e).abs() <= 5e-4)
    if mode != "s2only":
        lt = (L.LapTime_cf - L.LapTime_std).abs() <= 5e-4
        ok &= lt | (L.LapTime_cf.isna() & L.LapTime_std.isna())
    return ok & L.e_s.notna()


def scored(L: pd.DataFrame) -> set:
    """Laps in the scored cohort of both derivations."""
    m = (L.cohort == True) & (L.cohort_cf == True)  # noqa: E712
    return set(zip(L.driver[m], L.lap_number[m].astype(int)))


def deltas(mode_dir: Path, mode: str) -> pd.DataFrame:
    """One row per (lap, method): e (ms) and the changes (ms) of duration, S1 and S2 for every
    condition present, restricted to scored-cohort laps with verified provenance."""
    p = pd.read_csv(mode_dir / "predictions.csv")
    L = pd.read_csv(mode_dir / "laps.csv")
    L["provenance_ok"] = provenance(L, mode)
    good = scored(L) & set(zip(L.driver[L.provenance_ok], L.lap_number[L.provenance_ok]))
    e = L.dropna(subset=["e_s"]).set_index(["driver", "lap_number"]).e_s * 1000
    p = p[p.fail.fillna("") == ""]
    w = p.pivot_table(index=["driver", "lap_number", "team", "method"], columns="cond",
                      values=["dur", "h1", "h2"], aggfunc="first")
    out = pd.DataFrame(index=w.index)
    for q in ("dur", "h1", "h2"):
        for name, cond in (("target", "cf_target"), ("full", "cf_full"), ("calib", "cf_calib")):
            if cond in w[q] and "std" in w[q]:
                out[f"{q}_{name}"] = 1000 * (w[q][cond] - w[q]["std"])
    out = out.reset_index()
    out = out[[(d, int(n)) in good for d, n in zip(out.driver, out.lap_number)]]
    out["e_ms"] = [e.get((d, n), np.nan) for d, n in zip(out.driver, out.lap_number)]
    out["e_prev_ms"] = [e.get((d, n - 1), np.nan) for d, n in zip(out.driver, out.lap_number)]
    return out


IDENTITY_CONDS = ("cf_target", "cf_full")


def identity_check(mode_dir: Path, info: dict) -> dict:
    """Identity control (protocol 6.5 (1)), all parts required:
    - every expected condition is present, with unique keys, and its keyed crossings and
      failure strings equal the std branch exactly;
    - the runner's raw predictor inputs are identical on every evaluated lap;
    - the predictive key sets are equal (recorded only by runs after amendment A2; a run
      without the record does not pass);
    - the line-only boundaries are identical."""
    p = pd.read_csv(mode_dir / "predictions.csv")
    p["fail"] = p.fail.fillna("")
    key = ["driver", "lap_number", "method"]
    res = {}
    base = p[p.cond == "std"]
    unique = not base.duplicated(key).any()
    base = base.set_index(key)[["h1", "h2", "fail"]].sort_index()
    for c in IDENTITY_CONDS:
        x = p[p.cond == c]
        if not len(x) or x.duplicated(key).any():
            res[c] = False
            continue
        x = x.set_index(key)[["h1", "h2", "fail"]].sort_index()
        res[c] = bool(x.index.equals(base.index)
                      and np.array_equal(x[["h1", "h2"]].to_numpy(float),
                                         base[["h1", "h2"]].to_numpy(float), equal_nan=True)
                      and (x.fail == base.fail).all())
    # review cycle 3, finding 20: the tables must cover every evaluated lap, and there must be
    # evaluated laps; equality is numerical after CSV parsing, with NaN equal to NaN
    n_eval = info.get("evaluated") or 0
    laps = base.reset_index()[["driver", "lap_number"]].drop_duplicates()
    res["covers_evaluated"] = bool(n_eval > 0 and len(laps) == n_eval)
    raw_ok = (info.get("raw_inputs_identical_laps") is not None
              and info.get("raw_inputs_identical_laps") == n_eval)
    keys_ok = info.get("predictive_key_sets_equal") is True
    lo_ok = info.get("line_only_boundaries_identical") is True
    res.update(unique_keys=bool(unique), raw_inputs=bool(raw_ok), key_sets=bool(keys_ok),
               line_only=bool(lo_ok))
    return dict(identity_conditions=json.dumps(res), identity_exact=all(res.values()))


def roster_missing(pooled: pd.DataFrame, panel: str, method: str, cond: str, required) -> list:
    """Sessions of the panel that do not contribute to a pooled estimate."""
    r = pooled[(pooled.panel == panel) & (pooled["mode"] == "consistent")
               & (pooled.method == method) & (pooled.cond == cond)] if len(pooled) else pooled
    have = set(str(r.session_list.iloc[0]).split(";")) if len(r) else set()
    return [s for s in required if s not in have]


def s2only_transitions(L: pd.DataFrame, session: str) -> pd.DataFrame:
    """Where perturbed laps leave the pipeline under s2only, by error sign: LapTime kept,
    IsAccurate kept, label still available, still in the scored cohort (among laps that had
    each in the standard derivation)."""
    P = L.dropna(subset=["e_s"])
    P = P[P._merge == "both"]
    rows = []
    for sign, g in (("negative", P[P.e_s < 0]), ("positive", P[P.e_s > 0])):
        lt = g[g.LapTime_std.notna()]
        acc = g[g.IsAccurate_std.astype(str) == "True"]
        lab = g[g.label_available.fillna(False).astype(bool)]
        coh = g[g.cohort == True]  # noqa: E712
        rows.append(dict(session=session, sign=sign, laps=int(len(g)),
                         laptime_std=int(len(lt)), laptime_kept=int(lt.LapTime_cf.notna().sum()),
                         accurate_std=int(len(acc)),
                         accurate_kept=int((acc.IsAccurate_cf.astype(str) == "True").sum()),
                         label_std=int(len(lab)),
                         label_kept=int(lab.label_available_cf.fillna(False).astype(bool).sum()),
                         cohort_std=int(len(coh)),
                         cohort_kept=int((coh.cohort_cf == True).sum())))  # noqa: E712
    return pd.DataFrame(rows)


def joint_slopes(d, col):
    """OLS of the prediction change on the lap's own error and the previous lap's error."""
    x = d[[col, "e_ms", "e_prev_ms"]].dropna()
    if len(x) < 5:
        return dict(n_joint=len(x), b_own=np.nan, b_prev=np.nan)
    X = np.column_stack([np.ones(len(x)), x.e_ms, x.e_prev_ms])
    b, *_ = np.linalg.lstsq(X, x[col].to_numpy(float), rcond=None)
    return dict(n_joint=int(len(x)), b_own=float(b[1]), b_prev=float(b[2]))


def pathways(mode_dir: Path, tagname: str, mode: str) -> dict:
    L = pd.read_csv(mode_dir / "laps.csv")
    info = json.loads((mode_dir / "info.json").read_text())
    P = L.dropna(subset=["e_s"])
    both = P[P._merge == "both"]

    def moved(a, b):
        x, y = both[a].to_numpy(float), both[b].to_numpy(float)
        same = (np.abs(x - y) <= 1e-3) | (np.isnan(x) & np.isnan(y))   # 1 ms, rtol = 0
        return float(np.mean(~same))

    la = both[both.label_available.fillna(False).astype(bool)]
    dl = 1000 * (la.label_duration_cf - la.label_duration)
    target = 1000 * la.e_s * EXPECTED[mode][1] if mode != "physical" else -1000 * la.e_s
    still = la.label_available_cf.fillna(False).astype(bool)
    prov = provenance(P, mode)
    fs = info.get("fold_shift", {})
    rec = dict(session=tagname, panel=panel_of(tagname), mode=mode, paired_laps=int(len(P)),
               pairs=info["pairs"], pair_status=json.dumps(info["pair_status"]),
               provenance_ok=float(prov.mean()) if len(P) else np.nan,
               provenance_failed=int((~prov).sum()),
               end_moved=moved("Time_std", "Time_cf"),
               start_moved=moved("LapStartTime_std", "LapStartTime_cf"),
               s1st_moved=moved("Sector1SessionTime_std", "Sector1SessionTime_cf"),
               s2st_moved=moved("Sector2SessionTime_std", "Sector2SessionTime_cf"),
               lap_time_moved=moved("LapTime_std", "LapTime_cf"),
               accurate_changed=float(np.mean(both.IsAccurate_std.astype(str)
                                              != both.IsAccurate_cf.astype(str))),
               deleted_changed=float(np.mean(both.Deleted_std.astype(str)
                                             != both.Deleted_cf.astype(str))),
               label_available_std=int(len(la)), label_lost=int((~still).sum()),
               label_moves_as_applied=float(np.mean(np.abs(dl[still] - target[still]) <= 1.0))
               if still.any() else np.nan,
               cohort_std=info["cohort_std"], cohort_cf=info["cohort_cf"],
               cohort_left=int(((L.cohort == True) & (L.cohort_cf != True)).sum()),  # noqa: E712
               cohort_joined=int(((L.cohort != True) & (L.cohort_cf == True)).sum()),  # noqa: E712
               scored_both=len(scored(L)), evaluated_by_runner=info["evaluated"],
               raw_inputs_identical_laps=info["raw_inputs_identical_laps"],
               predictive_key_sets_equal=info.get("predictive_key_sets_equal"),
               line_only_identical=info["line_only_boundaries_identical"],
               fold_max_abs_dL_m=max((abs(v["dL"]) for v in fs.values()), default=np.nan),
               fold_max_abs_ds1_m=max((abs(v["ds1"]) for v in fs.values()), default=np.nan),
               fold_max_abs_ds2_m=max((abs(v["ds2"]) for v in fs.values()), default=np.nan),
               fold_error=info.get("fold_error", ""), pool_std=info.get("calibration_pool_std"),
               pool_cf=info.get("calibration_pool_cf"),
               pool_turnover=json.dumps(info.get("calibration_pool_turnover", {})))
    if mode == "identity":
        rec.update(identity_check(mode_dir, info))
    return rec


def pooled_rows(D, panel, mode):
    rows = []
    X = D[(D["mode"] == mode) & (D.panel == panel)]
    for m in METHODS:
        for cond in CONDS:
            col = f"dur_{cond}"
            x = X[X.method == m]
            if col not in x or not x[col].notna().any():
                continue
            x = x[x[col].notna()]
            r = absorption(x[col], x.e_ms, x.session, n_boot=5000)
            dd, ee = x[col].to_numpy(float), x.e_ms.to_numpy(float)
            pos, neg = ee > 0, ee < 0
            diag = dict(beta_pos=float(dd[pos].mean() / ee[pos].mean()) if pos.any() else np.nan,
                        beta_neg=float(dd[neg].mean() / ee[neg].mean()) if neg.any() else np.nan,
                        moved_gt_1ms=float(np.mean(np.abs(dd) > 1.0)),
                        p95_abs_delta_ms=float(np.quantile(np.abs(dd), 0.95)),
                        **joint_slopes(x, col))
            rows.append(dict(panel=panel, mode=mode, method=m, cond=cond,
                             sessions=x.session.nunique(),
                             session_list=";".join(sorted(x.session.unique())), **r, **diag,
                             within_beta_max=bool(np.isfinite(r["lo"]) and -BETA_MAX <= r["lo"]
                                                  and r["hi"] <= BETA_MAX)))
        if m != "K0":
            continue
        for lam in LAMBDAS:
            for cond in CONDS:
                col = f"dur_{cond}"
                x = X[X.method == "K0"]
                if col not in x or not x[col].notna().any():
                    continue
                x = x[x[col].notna()]
                r = absorption(x[col] + lam * x.e_ms, x.e_ms, x.session, n_boot=5000)
                rows.append(dict(panel=panel, mode=mode, method=f"K0+{lam:.2f}e (planted)",
                                 cond=cond, sessions=x.session.nunique(),
                                 session_list=";".join(sorted(x.session.unique())), **r,
                                 detected=bool(np.isfinite(r["lo"]) and r["lo"] > 0)))
    return rows


def contamination(mode_dir: Path, session: str, mode: str) -> list:
    """Scoring contamination: each method's RMS duration error against its own condition's
    labels (std: standard labels; cf_full: counterfactual labels, i.e. labels carrying the
    applied errors), on the scored, provenance-verified laps; and the change of the M06
    contrast RMS(K0) - RMS(D)."""
    p = pd.read_csv(mode_dir / "predictions.csv")
    L = pd.read_csv(mode_dir / "laps.csv")
    L["provenance_ok"] = provenance(L, mode)
    good = scored(L) & set(zip(L.driver[L.provenance_ok], L.lap_number[L.provenance_ok]))
    p = p[[(d, int(n)) in good for d, n in zip(p.driver, p.lap_number)]]
    p = p[p.fail.fillna("") == ""]
    p["e"] = 1000 * (p.dur - p.label_dur)
    rows = []
    for cond in ("std", "cf_full"):
        q = p[p.cond == cond]
        r = {m: float(np.sqrt(np.mean(q[q.method == m].e ** 2))) if (q.method == m).any()
             else np.nan for m in ("K0", "D", "K0-LO", "D-LO")}
        rows.append(dict(session=session, panel=panel_of(session), mode=mode, cond=cond,
                         **{f"rms_{k}": v for k, v in r.items()},
                         k0_minus_d=r["K0"] - r["D"], n=int((q.method == "K0").sum())))
    return rows


def verdicts(Pw, pooled):
    """Protocol 6.5-6.6, conditions (b)/(c), per panel and gated method."""
    out = []
    Pw = Pw.copy()
    for col in ("panel", "mode", "session", "identity_exact", "label_moves_as_applied",
                "line_only_identical"):
        if col not in Pw:
            Pw[col] = np.nan
    for panel, req in PANELS.items():
        pw = Pw[Pw.panel == panel]
        have_c = set(pw[pw["mode"] == "consistent"].session)
        have_i = set(pw[pw["mode"] == "identity"].session)
        idn = pw[pw["mode"] == "identity"]
        con = pw[pw["mode"] == "consistent"]
        pp = pooled[(pooled.panel == panel) & (pooled["mode"] == "consistent")] \
            if len(pooled) else pooled
        checks = dict(
            consistent_complete=(not (set(req) - have_c), sorted(set(req) - have_c)),
            identity_complete=(not (set(req) - have_i), sorted(set(req) - have_i)),
            identity_exact=(bool(len(idn)) and bool(idn.identity_exact.fillna(False).astype(bool).all()),
                            sorted(idn[~idn.identity_exact.fillna(False).astype(bool)].session)),
            label_validity=(bool(len(con)) and bool((con.label_moves_as_applied >= 0.95).all()),
                            sorted(con[~(con.label_moves_as_applied >= 0.95)].session)),
            line_only_identical=(bool(len(con)) and bool(con.line_only_identical.all()),
                                 sorted(con[~con.line_only_identical.astype(bool)].session)))
        for cond in ("target", "full"):
            dall = pp[(pp.method == "D-all") & (pp.cond == cond)] if len(pp) else pp
            plant = pp[(pp.method == "K0+0.05e (planted)") & (pp.cond == cond)] \
                if len(pp) else pp
            checks[f"d_all_ge_0.90_{cond}"] = (bool(len(dall)) and float(dall.beta.iloc[0]) >= 0.9,
                                               [])
            checks[f"planted_0.05_detected_{cond}"] = (bool(len(plant)) and
                                                       bool(plant.detected.iloc[0]), [])
        for cond in ("target", "full"):
            for ctl in ("D-all", "K0+0.05e (planted)"):
                miss = roster_missing(pooled, panel, ctl, cond, req) if len(pooled) else req
                checks[f"roster_{ctl.split()[0]}_{cond}"] = (not miss, miss)
        for m in GATED:
            rec = dict(panel=panel, method=m)
            ok = True
            missing = []
            for cond in ("target", "full"):
                miss = roster_missing(pooled, panel, m, cond, req) if len(pooled) else req
                rec[f"roster_{cond}"] = not miss
                ok &= not miss
                if miss:
                    missing.append(f"sessions absent from the {cond} estimate: "
                                   + ", ".join(miss))
            for name, (v, miss) in checks.items():
                rec[name] = bool(v)
                ok &= bool(v)
                if not v:
                    missing.append(f"{name}{(': ' + ', '.join(miss)) if miss else ''}")
            for cond in ("target", "full"):
                r = pp[(pp.method == m) & (pp.cond == cond)] if len(pp) else pp
                v = bool(len(r)) and bool(r.within_beta_max.iloc[0])
                rec[f"beta_within_{cond}"] = v
                if len(r):
                    rec[f"beta_{cond}"] = float(r.beta.iloc[0])
                    rec[f"ci_{cond}"] = f"[{r.lo.iloc[0]:+.3f}, {r.hi.iloc[0]:+.3f}]"
                ok &= v
                if not v:
                    missing.append(f"beta CI outside +/-{BETA_MAX} ({cond})" if len(r)
                                   else f"no {cond} estimate")
            rec["conditions_b_or_c_met"] = ok
            rec["missing_evidence"] = "; ".join(missing)
            out.append(rec)
    return pd.DataFrame(out)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    path_rows, beta_rows, all_d, contam_rows, trans = [], [], [], [], []
    for sdir in sorted(p for p in R0.iterdir() if p.is_dir() and p.name != "std"):
        for mdir in sorted(p for p in sdir.iterdir() if p.is_dir()):
            mode = mdir.name
            if not (mdir / "info.json").exists() or not (mdir / "predictions.csv").exists():
                print(f"skipped {sdir.name}/{mode}: run not finished")
                continue
            if mode == "s2only":
                trans.append(s2only_transitions(pd.read_csv(mdir / "laps.csv"), sdir.name))
            try:
                d = deltas(mdir, mode).assign(session=sdir.name, mode=mode,
                                              panel=panel_of(sdir.name))
            except pd.errors.EmptyDataError:
                print(f"skipped {sdir.name}/{mode}: no predictions written")
                path_rows.append(dict(session=sdir.name, panel=panel_of(sdir.name), mode=mode,
                                      **{k: v for k, v in json.loads(
                                          (mdir / "info.json").read_text()).items()
                                         if k in ("fold_error", "cohort_std", "cohort_cf",
                                                  "evaluated", "calibration_pool_std",
                                                  "calibration_pool_cf")}))
                continue
            path_rows.append(pathways(mdir, sdir.name, mode))
            all_d.append(d)
            if mode == "identity":
                continue
            if mode == "consistent":
                contam_rows += contamination(mdir, sdir.name, mode)
            for m in METHODS:
                for cond in CONDS:
                    col = f"dur_{cond}"
                    x = d[d.method == m]
                    if col not in x or not x[col].notna().any():
                        continue
                    x = x[x[col].notna()]
                    beta_rows.append(dict(session=sdir.name, panel=panel_of(sdir.name),
                                          mode=mode, method=m, cond=cond,
                                          **absorption(x[col], x.e_ms, x.team)))
    D = pd.concat(all_d, ignore_index=True)
    D.to_csv(OUT / "deltas.csv", index=False)
    Pw = pd.DataFrame(path_rows)
    Pw.to_csv(OUT / "pathways.csv", index=False)
    pd.DataFrame(beta_rows).to_csv(OUT / "absorption_by_session.csv", index=False)
    pd.DataFrame(contam_rows).to_csv(OUT / "scoring_contamination.csv", index=False)
    if trans:
        pd.concat(trans, ignore_index=True).to_csv(OUT / "s2only_transitions.csv", index=False)
    pooled = []
    for panel in PANELS:
        for mode in sorted(set(D["mode"]) - {"identity"}):
            pooled += pooled_rows(D, panel, mode)
    pooled = pd.DataFrame(pooled)
    pooled.to_csv(OUT / "absorption_pooled.csv", index=False)
    V = verdicts(Pw, pooled)
    V.to_csv(OUT / "verdicts.csv", index=False)
    print(V[["panel", "method", "beta_target", "ci_target", "beta_full", "ci_full",
             "conditions_b_or_c_met", "missing_evidence"]].to_string())


if __name__ == "__main__":
    main()
