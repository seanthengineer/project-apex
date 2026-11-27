"""M06 analysis of session runs (frozen rules of proposal §6.1 and §10.1).

  python scripts/m06_analyse.py primary <tag> [<tag> ...]   primary + secondary + canary +
                                                            R-adopt + R-mech (E1) per session
  python scripts/m06_analyse.py e2 <tag> [<tag> ...]        R-E2 recovery and false positives

Circuit of a session = its event location (sessions of one circuit are averaged first).
Writes outputs/generated/m06/analysis/*.csv|json.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from apex.validation.stats import (
    apply_rfail,
    circuit_boot_diff,
    circuit_table,
    circuit_weighted,
    driver_boot,
    r_adopt,
    r_mech_overall,
    r_mech_session,
    rms,
    session_table,
)

ROOT = Path(__file__).resolve().parents[1]
SESS = Path(os.environ.get("M06_SESS", ROOT / "outputs" / "generated" / "m06" / "sessions"))
OUT = Path(os.environ.get("M06_OUT", ROOT / "outputs" / "generated" / "m06" / "analysis"))


def load(tag):
    d = SESS / tag
    man = json.loads((d / "manifest.json").read_text())
    sc = pd.read_csv(d / "scores.csv")
    sc["fail"] = sc["fail"].fillna("")
    est = pd.read_csv(d / "estimates.csv")
    co = pd.read_csv(d / "cohort.csv")
    cf = pd.read_csv(d / "crossfold_c.csv") if (d / "crossfold_c.csv").exists() else None
    circuit = man["meta"]["location"]
    for df in (sc, est, co):
        df["session"], df["circuit"] = tag, circuit
    return man, sc, est, co, cf


def mech_inputs(sc, est, cf):
    """M1/M3 tables for one session (R-mech inclusion: no R-cross failure in C or D)."""
    sf = sc[sc["mask"] == "sf"]
    bad = set(map(tuple, sf[(sf.method.isin(["K0", "D"])) & (sf.fail != "")]
                  [["driver", "lap_number"]].to_numpy()))
    e = est.set_index(["driver", "lap_number"])
    k0 = sf[(sf.method == "K0") & (sf.fail == "")].set_index(["driver", "lap_number"])
    cfo = cf[cf.get("fail", pd.Series("", index=cf.index)).fillna("") == ""] if cf is not None \
        else None
    rows = []
    for key, r in k0.iterrows():
        if key in bad or not np.isfinite(e.loc[key, "tau_sf"]):
            continue
        team = e.loc[key, "team"]
        oth = cfo[(cfo.fold == team) & (cfo.team != team)]
        for line in ("s1", "s2"):
            rows.append(dict(driver=key[0], lap_number=key[1], line=line,
                             resp=r[f"e_{line}"], tau=1e3 * e.loc[key, "tau_sf"],
                             comp=float(oth[f"e_{line}"].mean())))
    m1 = pd.DataFrame(rows)
    rows = []
    n_excl = len(bad)
    for mask, line in (("s1w", "s1"), ("s2w", "s2")):
        dall = sc[(sc["mask"] == mask) & (sc.method == "D")]
        bad_m = bad | set(map(tuple, dall[dall.fail != ""][["driver", "lap_number"]]
                              .to_numpy()))            # mask-specific exclusion set
        n_excl += len(bad_m) - len(bad)
        d = dall[dall.fail == ""]
        for r in d.itertuples():
            key = (r.driver, r.lap_number)
            if key in bad_m or key not in e.index:
                continue
            tau3, ratio = e.loc[key, f"tau_{mask}"], e.loc[key, f"iq_qj_{mask}"]
            if not (np.isfinite(tau3) and np.isfinite(ratio)):
                continue
            rows.append(dict(driver=r.driver, lap_number=r.lap_number, line=line,
                             resp=r.e_line, pred=1e3 * tau3 * (1 - ratio), lev=1 - ratio))
    return m1, pd.DataFrame(rows), n_excl


def primary(tags):
    OUT.mkdir(parents=True, exist_ok=True)
    S, E, C, res = [], [], [], {}
    mech = {}
    for tag in tags:
        man, sc, est, co, cf = load(tag)
        S.append(sc)
        E.append(est)
        C.append(co)
        if cf is not None:
            m1, m3, nbad = mech_inputs(sc, est, cf)
            m1.to_csv(OUT / f"m1_{tag}.csv", index=False)
            m3.to_csv(OUT / f"m3_{tag}.csv", index=False)
            mech[tag] = dict(r_mech_session(m1, m3), excluded_laps=nbad)
    sc = pd.concat(S)
    est = pd.concat(E)
    co = pd.concat(C)
    # ---- primary: start/finish-only fits scored on the S1->S2 duration (R-fail)
    sf = sc[sc["mask"] == "sf"].rename(columns={"e_dur": "e"})
    scored, rep = apply_rfail(sf[["circuit", "session", "driver", "lap_number", "method",
                                  "e", "fail"]])
    st = session_table(scored)
    ct = circuit_table(st)
    cw = circuit_weighted(ct)
    st.to_csv(OUT / "primary_session.csv", index=False)
    ct.to_csv(OUT / "primary_circuit.csv", index=False)
    res["primary_circuit_weighted_rms_ms"] = cw.round(2).to_dict()
    res["rfail"] = {k: (v if not isinstance(v, dict) else {str(a): b for a, b in v.items()})
                    for k, v in rep.items()}
    res["paired_vs_D"] = {m: circuit_boot_diff(ct, m) for m in sorted(set(ct.method) - {"D"})}
    # driver-cluster CI of (method - D) RMS within each session (descriptive)
    within = {}
    for s_, g in scored.groupby("session"):
        p = g.pivot_table(index=["driver", "lap_number"], columns="method",
                          values="e_scored").reset_index()
        for m in ("K0", "K1b", "K1c", "E-path", "E-dist", "B"):
            lo, hi, _ = driver_boot(p, lambda d, m=m: rms(d[m]) - rms(d["D"]))
            within[f"{s_}|{m}-D"] = dict(diff=rms(p[m]) - rms(p["D"]), lo=lo, hi=hi)
    res["within_session_driver_boot"] = within
    # ---- G1 adoption (R-adopt per session)
    res["r_adopt"] = {s_: r_adopt(g) for s_, g in st.groupby("session")}
    # ---- secondary: single withheld line point errors (M02b design)
    sec_t = []
    for mask in ("s1w", "s2w"):
        sec = sc[sc["mask"] == mask].rename(columns={"e_line": "e"})
        sec = sec.assign(method=sec.method.replace({"E-path": "E-path"}))
        # R-fail applied per mask (FAIL_SET members present: D, K0, K1b, K1c, E-path)
        sscored, _ = apply_rfail(sec[["circuit", "session", "driver", "lap_number", "method",
                                      "e", "fail"]])
        for (s_, m), g in sscored.groupby(["session", "method"]):
            e = g.e_scored
            sec_t.append(dict(session=s_, mask=mask, method=m, n=len(e), rms=rms(e),
                              bias=e.mean(), sd=e.std(ddof=1), failures=int(g.failed.sum())))
    pd.DataFrame(sec_t).to_csv(OUT / "secondary_point.csv", index=False)
    # SF point errors too (all methods, both lines)
    pt = []
    for (s_, m), g in sf.groupby(["session", "method"]):
        ok = g[g.fail == ""]
        for line in ("s1", "s2"):
            e = ok[f"e_{line}"]
            pt.append(dict(session=s_, method=m, line=line, n=len(e), rms=rms(e),
                           bias=e.mean(), sd=e.std(ddof=1)))
    pd.DataFrame(pt).to_csv(OUT / "sf_point.csv", index=False)
    # ---- R-canary
    can = sc[sc["mask"] == "all"]
    rc = {}
    for (s_, m), g in can.groupby(["session", "method"]):
        ev = pd.concat([g.e_s1, g.e_s2]).to_numpy(float)
        ok = np.isfinite(ev)            # a failed fit is a canary failure (denominator kept)
        frac = float(np.mean(np.where(ok, np.abs(np.nan_to_num(ev, nan=1e9)) <= 1.0, False)))
        rc[f"{s_}|{m}"] = dict(events=int(len(ev)), failures=int((~ok).sum()),
                              frac_le_1ms=frac, passed=bool(frac >= 0.99))
    res["r_canary"] = rc
    # ---- R-mech
    res["r_mech"] = mech
    res["r_mech_overall"] = r_mech_overall([v["outcome"] for v in mech.values()])
    # ---- cohort accounting
    res["cohort"] = {s_: dict(laps=int(len(g)), label_available=int(g.label_available.sum()),
                              pred_eligible=int(g.pred_eligible.sum()),
                              cohort=int(g.cohort.sum()),
                              drivers=int(g[g.cohort].driver.nunique()),
                              teams=int(g[g.cohort].team.nunique()))
                     for s_, g in co.groupby("session")}
    name = "primary_" + "_".join(t.split("_")[0] + t.split("_")[1][:4] for t in tags)
    (OUT / f"{name}.json").write_text(json.dumps(res, indent=1, default=float))
    print(json.dumps(res, indent=1, default=float))


def e2(tags):
    OUT.mkdir(parents=True, exist_ok=True)
    res = {}
    for tag in tags:
        R = pd.read_csv(ROOT / "outputs" / "generated" / "m06" / "e2" / f"e2_{tag}.csv")
        R["fail"] = R["fail"].fillna("")
        ok = R[R.fail == ""]
        out = dict(fail_rows=int((R.fail != "").sum()), rows=int(len(R)))
        # completeness: every simulated session holds 100 unique laps (10 teams x 2 x 5)
        per = R.groupby(["generator", "setting", "sim"]).apply(
            lambda g: g[["driver", "lap"]].drop_duplicates().shape[0])
        out["incomplete_sessions"] = int((per != 100).sum())
        # completeness: every pre-registered setting present with 20 simulated sessions
        from importlib.util import module_from_spec, spec_from_file_location
        spec = spec_from_file_location("e2cfg", ROOT / "scripts" / "m06_e2.py")
        e2cfg = module_from_spec(spec)
        spec.loader.exec_module(e2cfg)
        got = R.groupby(["generator", "setting"]).sim.nunique().to_dict()
        missing = [f"{g} {a:g}" for g, a in e2cfg.SETTINGS if got.get((g, a), 0) < 20]
        out["missing_settings"] = missing
        # recovery on affected laps, G-shift, per signed amplitude
        rec = {}
        sh = ok[(ok.generator == "G-shift") & ok.affected & (ok.amplitude != 0)]
        n_aff = R[(R.generator == "G-shift") & R.affected & (R.amplitude != 0)]             .groupby("amplitude").size()
        for amp, g in sh.groupby("amplitude"):
            err = (g.tau_hat - g.tau_true).abs()
            rec[f"{amp:+.0f}"] = dict(n=int(len(g)), n_affected_all=int(n_aff.get(amp, 0)), median_abs_err_ms=float(err.median()),
                                      frac_correct_sign=float(np.mean(np.sign(g.tau_hat)
                                                                      == np.sign(g.tau_true))),
                                      passed=bool(err.median() <= 10 and np.mean(
                                          np.sign(g.tau_hat) == np.sign(g.tau_true)) >= 0.9))
        out["recovery"] = rec
        # stress case (reported, not gated): every lap shifted with a random sign
        mx = ok[ok.generator == "G-shift-mixed"]
        if len(mx):
            err = mx.tau_hat - mx.tau_true
            rel = (mx.tau_hat - mx.groupby("sim").tau_hat.transform("median")) - mx.tau_true
            out["stress_mixed_sign"] = dict(
                median_abs_err_ms=float(err.abs().median()),
                frac_correct_sign=float(np.mean(np.sign(mx.tau_hat) == np.sign(mx.tau_true))),
                median_abs_err_after_session_median_ms=float(rel.abs().median()))
        # R-mech outcome per simulated session
        sess = []
        for (gen, setting, k), g in ok.groupby(["generator", "setting", "sim"]):
            m1 = pd.concat([pd.DataFrame(dict(driver=g.driver, lap_number=g.lap, line=ln,
                                              resp=g[f"e_{ln}"], tau=g.tau_hat,
                                              comp=g[f"comp_{ln}"])) for ln in ("s1", "s2")])
            m3 = pd.concat([pd.DataFrame(dict(driver=g.driver, lap_number=g.lap, line=ln,
                                              resp=g[f"eD_{mk}"],
                                              pred=g[f"tau3_{mk}"] * g[f"lev_{mk}"],
                                              lev=g[f"lev_{mk}"]))
                            for mk, ln in (("s1w", "s1"), ("s2w", "s2"))])
            r = r_mech_session(m1.dropna(), m3.dropna())
            sess.append(dict(generator=gen, setting=setting, sim=k, **{
                kk: r[kk] for kk in ("outcome", "M1_stat", "M2_slope", "M2_lo", "M2_hi",
                                     "M3_slope")}))
        T = pd.DataFrame(sess)
        T.to_csv(OUT / f"e2_sessions_{tag}.csv", index=False)
        fp = {}
        for (gen, setting), g in T.groupby(["generator", "setting"]):
            fp[f"{gen} {setting:g}"] = dict(supported=int((g.outcome == "supported").sum()),
                                           of=int(len(g)),
                                           median_M1=float(g.M1_stat.median()),
                                           median_slope=float(g.M2_slope.median()))
        out["mech_by_setting"] = fp
        cf = {k: v for k, v in fp.items() if k.split()[0] in
              ("G-metre", "G-line", "G-path", "G-lag")}
        out["false_positive_pass"] = bool(cf) and all(v["supported"] <= 1 and v["of"] >= 20
                                                     for v in cf.values())
        need = {"+25", "-25", "+50", "-50"}
        out["recovery_missing_amplitudes"] = sorted(need - set(rec))
        complete = all(v["n"] == v["n_affected_all"] == 30 * 20 for v in rec.values())
        out["recovery_complete"] = complete
        out["recovery_pass"] = ((set(rec) >= need) and complete
                                and all(v["passed"] for v in rec.values()))
        res[tag] = out
    res["R_E2_passed"] = bool(tags) and all(
        v["false_positive_pass"] and v["recovery_pass"] and not v["missing_settings"]
        and v["incomplete_sessions"] == 0
        for k, v in res.items() if isinstance(v, dict))
    (OUT / "e2_summary.json").write_text(json.dumps(res, indent=1, default=float))
    print(json.dumps(res, indent=1, default=float))


Z95 = 1.959963984540054


def _bands_fit(e, x, w=None):
    """Weighted Gaussian ML: constant sigma, and speed-only sigma^2 = st2 + sm2 * x (grid
    search). w: per-lap weights (default equal)."""
    w = np.ones_like(e) if w is None else np.asarray(w, float)
    w = w / w.sum()
    tot = float(np.sum(w * e * e))
    sc, best = float(np.sqrt(tot)), (np.inf, (0.0, 0.0))
    for st2 in np.linspace(0, 1.5 * tot, 61):
        for sm2 in np.linspace(0, 1.5 * tot / max(float(np.sum(w * x)), 1e-12), 61):
            v = st2 + sm2 * x
            if np.any(v <= 0):
                continue
            nll = float(np.sum(w * (np.log(v) + e * e / v)))
            if nll < best[0]:
                best = (nll, (st2, sm2))
    return sc, best[1]


def _iscore(e, sig, alpha=0.05):
    lo, hi = -Z95 * sig, Z95 * sig
    return (hi - lo) + (2 / alpha) * (np.maximum(lo - e, 0) + np.maximum(e - hi, 0))


def g2(tags):
    """R-G2 (i)-(iv) with nested leave-one-circuit-out candidate choice (R-adopt rule on the
    inner circuits' circuit-weighted RMS)."""
    OUT.mkdir(parents=True, exist_ok=True)
    S, E = [], []
    for tag in tags:
        man, sc, est, co, cf = load(tag)
        S.append(sc)
        E.append(est)
    sc, est = pd.concat(S), pd.concat(E)
    n_circ = sc["circuit"].nunique()
    if n_circ < 6:                      # checked before any scoring or band fitting
        res = dict(n_circuits=n_circ, G2_pass=None,
                   G2_status=f"NOT EVALUABLE: {n_circ} circuits (R-G2 needs >= 6)")
        print(json.dumps(res, indent=1))
        return res
    # (iv) implementation rules fixed 27 Nov 2026 BEFORE any G2 run (Codex cycle 3, finding 8):
    # q from the chosen method's own trajectory (score rows q_s1/q_s2); failed laps stay in
    # coverage with their R-fail penalty error (x from the lap's K0 row, else the outer
    # circuit median); band ML on inner laps weighted so each inner circuit has equal total
    # weight (sessions equal within circuit); coverage and interval score per session, then
    # averaged within circuit, then equally across circuits.
    sf = sc[sc["mask"] == "sf"].rename(columns={"e_dur": "e"})
    scored, rep = apply_rfail(sf[["circuit", "session", "driver", "lap_number", "method",
                                  "e", "fail"]])
    st = session_table(scored)
    ct = circuit_table(st)
    piv = ct.pivot(index="circuit", columns="method", values="rms")
    circuits = list(piv.index)
    rows = []
    for c in circuits:
        inner = piv.drop(index=c)
        cw = inner.mean()
        best = min(cw[m] for m in ("K0", "K1b", "K1c"))
        choice = next(m for m in ("K0", "K1b", "K1c") if cw[m] <= best + 1.0)
        rows.append(dict(outer=c, choice=choice, rms_choice=piv.loc[c, choice],
                         rms_D=piv.loc[c, "D"], diff=piv.loc[c, choice] - piv.loc[c, "D"],
                         rel=(piv.loc[c, choice] - piv.loc[c, "D"]) / piv.loc[c, "D"]))
    F = pd.DataFrame(rows)
    d = F["diff"].to_numpy()
    rng = np.random.default_rng(20261126)
    bs = d[rng.integers(0, len(d), (4000, len(d)))].mean(axis=1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    res = dict(circuits=circuits, folds=F.to_dict("records"),
               i_improvement_ms=float(-d.mean()), i_ci=[float(lo), float(hi)],
               i_pass=bool(-d.mean() >= 5.0 and hi < 0),
               ii_worst_rel=float(F.rel.max()), ii_pass=bool((F.rel <= 0.10).all()))
    fails = st.pivot_table(index="session", columns="method", values="failures")
    res["iii_pass"] = bool(all(fails.loc[s_, F.set_index("outer").loc[
        st[st.session == s_].circuit.iloc[0], "choice"]] <= fails.loc[s_, "D"]
        for s_ in fails.index))
    # (iv) bands on the duration quantity, nested LOCO, method = the fold's choice
    qcols = sf[["circuit", "session", "driver", "lap_number", "method", "q_s1", "q_s2"]]
    k0q = qcols[qcols.method == "K0"].drop(columns="method")
    band = []
    for r in F.itertuples():
        m = r.choice
        dm = scored[scored.method == m].merge(qcols, on=["circuit", "session", "driver",
                                                         "lap_number", "method"], how="left")
        dm = dm.merge(k0q, on=["circuit", "session", "driver", "lap_number"], how="left",
                      suffixes=("", "_k0"))
        dm["x"] = 1 / dm.q_s1 ** 2 + 1 / dm.q_s2 ** 2
        dm["x"] = dm.x.fillna(1 / dm.q_s1_k0 ** 2 + 1 / dm.q_s2_k0 ** 2)
        tr = dm[(dm.circuit != r.outer) & ~dm.failed].dropna(subset=["x"])
        te = dm[dm.circuit == r.outer].copy()
        te["x"] = te.x.fillna(te.x.median())
        # circuit-equal weights on the inner laps (sessions equal within circuit)
        ns = tr.groupby("session").session.transform("size")
        nsc = tr.groupby("circuit").session.transform("nunique")
        sc_c, (st2, sm2) = _bands_fit(tr.e_scored.to_numpy(float), tr.x.to_numpy(float),
                                      (1.0 / (ns * nsc)).to_numpy(float))
        for s_, ts in te.groupby("session"):
            e = ts.e_scored.to_numpy(float)
            sig_s = np.sqrt(st2 + sm2 * ts.x.to_numpy(float))
            band.append(dict(outer=r.outer, session=s_, method=m, n=len(e),
                             failed=int(ts.failed.sum()), sigma_const=sc_c,
                             cov_const=float(np.mean(np.abs(e) <= 2 * sc_c)),
                             is_const=float(np.mean(_iscore(e, sc_c))),
                             st_ms=float(np.sqrt(st2)), sm_m=float(np.sqrt(sm2)) / 1e3,
                             cov_speed=float(np.mean(np.abs(e) <= 2 * sig_s)),
                             is_speed=float(np.mean(_iscore(e, sig_s)))))
    B = pd.DataFrame(band)
    B.to_csv(OUT / "g2_bands.csv", index=False)
    Bc = B.groupby("outer")[["cov_speed", "cov_const", "is_speed", "is_const"]].mean()
    cov_s, cov_c = Bc.cov_speed.mean(), Bc.cov_const.mean()
    res["iv"] = dict(cov_speed=float(cov_s), cov_const=float(cov_c),
                     is_speed=float(Bc.is_speed.mean()), is_const=float(Bc.is_const.mean()),
                     per_circuit=Bc.round(3).to_dict("index"),
                     speed_pass=bool(0.90 <= cov_s <= 0.98 and Bc.is_speed.mean()
                                     < Bc.is_const.mean()),
                     const_reportable=bool(0.90 <= cov_c <= 0.98))
    res["iv_pass"] = res["iv"]["speed_pass"]
    res["n_circuits"] = len(circuits)
    if len(circuits) < 6:
        res["G2_pass"] = None
        res["G2_status"] = f"NOT EVALUABLE: {len(circuits)} circuits (R-G2 needs >= 6)"
    else:
        res["G2_pass"] = bool(res["i_pass"] and res["ii_pass"] and res["iii_pass"]
                              and res["iv_pass"])
        res["G2_status"] = "PASS" if res["G2_pass"] else "FAIL"
    res["per_circuit_rms"] = piv.round(2).to_dict("index")
    (OUT / "g2.json").write_text(json.dumps(res, indent=1, default=float))
    print(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    {"primary": primary, "e2": e2, "g2": g2}[sys.argv[1]](sys.argv[2:])
