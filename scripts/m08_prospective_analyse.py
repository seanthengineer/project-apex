"""M08 prospective analysis: the frozen gates of docs/research/m08/protocol.md section 7.3.

Inputs: outputs/generated/m08/prospective/<tag>/{scores.csv, screened_folds.csv,
position_survey.csv, fold_checks.json, gates.json}. M06's frozen statistics are reused
unchanged (apex.validation.stats: R-fail, per-session RMS, circuit weighting, circuit
bootstrap).

Implementation rules (amendment A2, fixed before any prospective score was examined, after
review cycle 1 findings 9 and 10):
  - gate thresholds are applied literally as frozen (T1: K0 lower on at least 5 circuits;
    P4: at least 5 sessions within 5 %); fewer evaluable circuits than a rule needs gives
    NOT EVALUABLE, never a relaxed threshold;
  - each comparison uses one named circuit panel for its CI, its sign count and its LOCO;
  - R-fail is applied separately to the original-fold methods (K0, D, K0-LO, D-LO) and to the
    screened-fold methods (K0-scr, D-scr), each family penalised by its own D, so a session
    whose original reference failed keeps its screened results;
  - P4 uses the exclusions the per-fold screen actually applied (largest fold fraction);
  - P5 is evaluated on circuits where both references exist; a circuit without an original
    reference is reported separately; "identical" requires that no fold was rebuilt;
  - P6 counts fold failures (FoldError rule or build error) with and without the screen.

Run:  python scripts/m08_prospective_analyse.py <tag> [<tag> ...]
      -> outputs/generated/m08/prospective_summary/
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from m08_common import GEN

from apex.validation.stats import (
    apply_rfail,
    circuit_boot_diff,
    circuit_table,
    circuit_weighted,
    rms,
    session_table,
)

PROS = Path(os.environ.get("M08_PROSPECTIVE_ROOT", GEN / "prospective"))   # dry runs only
OUT = GEN / "prospective_summary"
SIGMA_T, SIGMA_M = 0.0, 2.4283        # M06 F2 frozen speed-only band (s, m)
B50_MS = 17.68
BAND_K = 2.0                          # F2 V3: coverage of |e| <= 2 sigma (frozen)
ORIGINAL = ("K0", "D", "K0-LO", "D-LO")
SCREENED = ("K0-scr", "D-scr")
EXPECTED_TAGS = ("2018_United_States_Grand_Prix_Q", "2025_Qatar_Grand_Prix_Q",
                 "2022_Miami_Grand_Prix_Q", "2020_Eifel_Grand_Prix_Q",
                 "2022_Emilia_Romagna_Grand_Prix_Q", "2021_Turkish_Grand_Prix_Q")


def roster_problems(tags):
    """(missing, extra) against the six frozen prospective sessions (protocol 4.2)."""
    seen, dup = set(), []
    for t in tags:
        if t in seen:
            dup.append(t)
        seen.add(t)
    return ([t for t in EXPECTED_TAGS if t not in tags],
            [t for t in tags if t not in EXPECTED_TAGS] + dup)


def band_coverage(k: pd.DataFrame) -> pd.DataFrame:
    """T3 per circuit, as frozen F2 computes it (scripts/m06_validation_analyse.py): share of
    K0 laps with |e_scored| <= BAND_K * sigma, where e_scored is the R-fail error (a failed lap
    enters with its penalty and is compared with the band like any other lap), and a missing
    variance term takes the circuit's median. Zero, negative and non-finite crossing rates are
    invalid and treated as missing (review cycle 3, finding 19)."""
    q1, q2 = k.q_s1.astype(float), k.q_s2.astype(float)
    valid = np.isfinite(q1) & np.isfinite(q2) & (q1 > 0) & (q2 > 0)
    x = (1 / q1 ** 2 + 1 / q2 ** 2).where(valid)
    x = x.groupby(k.circuit).transform(lambda s: s.fillna(s.median()))
    sig = np.sqrt(SIGMA_T ** 2 + SIGMA_M ** 2 * x) * 1000
    cov = k.e_scored.abs() <= BAND_K * sig
    g = k.assign(cov=cov.fillna(False)).groupby("circuit")
    out = pd.DataFrame(dict(covered=g["cov"].sum().astype(int), n=g.size()))
    out["coverage"] = out.covered / out.n
    return out.reset_index()


def p5_verdict(diff: pd.Series, r: dict, rebuilt: int):
    """P5: 'identical (uninformative)' only when no fold was rebuilt AND every circuit's
    difference is observed to be exactly zero; otherwise the frozen numeric rule."""
    if len(diff) and rebuilt == 0 and bool((diff == 0).all()):
        return "identical (uninformative)", dict(lo=0.0, hi=0.0, diff=0.0)
    if len(diff) < 2:
        return "NOT EVALUABLE", r
    ok = abs(r["diff"]) <= 2 and -5 <= r["lo"] and r["hi"] <= 5
    return ("PASS" if ok else "FAIL"), r


def load(tags):
    frames = []
    for t in tags:
        d = pd.read_csv(PROS / t / "scores.csv")
        d = d[d["mask"] == "sf"].copy()
        d["session"] = t
        d["circuit"] = t
        d["e"] = d["e_dur"]
        frames.append(d)
    return pd.concat(frames, ignore_index=True)


def rfail_family(d, methods, suffix=""):
    """R-fail on one method family; screened methods are renamed to their base names so the
    frozen rule (penalty from D, removal when every FAIL_SET method fails) applies to them."""
    x = d[d.method.isin(methods)].copy()
    if suffix:
        x["method"] = x.method.str.replace(suffix, "", regex=False)
    df, rep = apply_rfail(x, "e")
    if suffix:
        df["method"] = df.method + suffix
    rep["failures"] = {f"{s}|{m}{suffix}": int(n) for (s, m), n in rep["failures"].items()}
    return df, rep


def panel_diff(ct, a, b):
    """Circuits where both methods have an RMS; their differences; the bootstrap on them."""
    w = ct.pivot(index="circuit", columns="method", values="rms")
    if a not in w or b not in w:
        return pd.Series(dtype=float), dict(lo=np.nan, hi=np.nan, diff=np.nan)
    diff = (w[a] - w[b]).dropna()
    sub = ct[ct.circuit.isin(diff.index) & ct.method.isin([a, b])]
    r = (circuit_boot_diff(sub, a, b) if len(diff) > 1
         else dict(lo=np.nan, hi=np.nan, diff=float(diff.mean()) if len(diff) else np.nan))
    return diff, r


def verdict_t1(ct, a, b, label=None):
    """Protocol 7.3 T1, literally: PASS if the CI lies entirely below 0 and the candidate is
    lower on at least 5 circuits; FAIL if the CI lies entirely above 0 or it is lower on at
    most 2; NOT EVALUABLE with fewer than 5 circuits; otherwise INCONCLUSIVE."""
    diff, r = panel_diff(ct, a, b)
    n, n_better = int(len(diff)), int((diff < 0).sum())
    lo, hi, mean = r["lo"], r["hi"], r["diff"]
    if n < 5:
        v = "NOT EVALUABLE"
    elif hi < 0 and n_better >= 5:
        v = "PASS"
    elif lo > 0 or n_better <= 2:
        v = "FAIL"
    else:
        v = "INCONCLUSIVE"
    return dict(cand=label or a, base=b, circuits=n, cand_better=n_better, mean_diff_ms=mean,
                ci_lo_ms=lo, ci_hi_ms=hi, verdict=v,
                loco=json.dumps({k: round(float(x), 2) for k, x in
                                 r.get("loco_mean_without", {}).items()}),
                per_circuit=json.dumps({k: round(float(x), 2) for k, x in diff.items()}))


def target_lap_faults(d, tags):
    """Post-evaluation diagnostic, not a gate (added after the prospective results were seen):
    raw errors of every method split by whether the scored lap itself fails the session-level
    position screen. The screen is applied only to calibration laps, so this measures what it
    leaves unprotected. Failed predictions are counted, not given an error."""
    rows = []
    for t in tags:
        ps = pd.read_csv(PROS / t / "position_survey.csv")
        ps["target_flagged"] = ps.flagged_anchor | ps.flagged_kinematic | ps.flagged_consensus
        x = d[d.session == t].merge(ps[["driver", "lap_number", "target_flagged"]],
                                    on=["driver", "lap_number"], how="left",
                                    validate="many_to_one")
        x["target_flagged"] = x.target_flagged.map({True: "flagged", False: "unflagged"}
                                                   ).fillna("unmatched")
        for (m, f), g in x.groupby(["method", "target_flagged"]):
            ok = g[(g.fail.fillna("").astype(str) == "") & g.e.notna()].e.abs()
            rows.append(dict(session=t, method=m, target_flagged=f, laps=len(g),
                             failed=int(len(g) - len(ok)),
                             median_abs_ms=float(ok.median()) if len(ok) else np.nan,
                             p90_abs_ms=float(ok.quantile(0.9)) if len(ok) else np.nan,
                             rms_ms=float(np.sqrt((ok ** 2).mean())) if len(ok) else np.nan,
                             over_200ms=int((ok > 200).sum())))
    return pd.DataFrame(rows)


def main():
    tags = sys.argv[1:]
    missing, extra = roster_problems(tags)
    if (missing or extra) and "M08_PROSPECTIVE_ROOT" not in os.environ:   # dry runs exempt
        raise SystemExit(f"prospective roster mismatch: missing {missing}, extra {extra}")
    OUT.mkdir(parents=True, exist_ok=True)
    d = load(tags)
    d0, rep0 = rfail_family(d, ORIGINAL)
    d1, rep1 = rfail_family(d, SCREENED, suffix="-scr")
    st = session_table(pd.concat([d0, d1], ignore_index=True))
    ct = circuit_table(st)
    st.to_csv(OUT / "session_table.csv", index=False)
    out = dict(rfail_original=rep0, rfail_screened=rep1,
               circuit_weighted_rms=circuit_weighted(ct).round(2).to_dict(), sessions=tags)
    gates = [verdict_t1(ct, "K0", "D")]
    # T1c: laps where both K0 and D succeed (no penalty)
    ok = d[(d.fail.fillna("").astype(str) == "") & d.e.notna()]
    both = ok[ok.method.isin(["K0", "D"])].groupby(["circuit", "driver", "lap_number"]).filter(
        lambda g: len(g) == 2)
    cs = both.assign(e_scored=both.e, failed=False)
    ct_c = circuit_table(session_table(cs))
    gates.append(verdict_t1(ct_c, "K0", "D", label="K0 (common success)"))
    # T2: boundary derivation, each clause on its own panel
    k0lo, _ = panel_diff(ct, "K0-LO", "K0")
    dlo, _ = panel_diff(ct, "D-LO", "D")
    gates.append(dict(cand="K0-LO", base="K0", circuits=int(len(k0lo)),
                      max_abs_diff_ms=float(k0lo.abs().max()) if len(k0lo) else np.nan,
                      verdict=("NOT EVALUABLE" if not len(k0lo) else
                               "PASS" if (k0lo.abs() <= 0.5).all() else "FAIL"),
                      per_circuit=json.dumps(k0lo.round(3).to_dict())))
    gates.append(dict(cand="D-LO", base="D", circuits=int(len(dlo)),
                      cand_worse=int((dlo > 0).sum()),
                      verdict=("NOT EVALUABLE" if len(dlo) < 4 else
                               "PASS" if (dlo > 0).sum() >= 4 else "FAIL"),
                      per_circuit=json.dumps(dlo.round(2).to_dict())))
    # T3: frozen F2 band (|e| <= 2 sigma) for K0 under frozen R-fail, which removes laps that
    # every method failed (so a circuit whose original folds failed contributes no laps).
    # Corrected post-evaluation (amendment A3): the first analysis used 1.96 sigma and
    # counted failed laps as uncovered without their penalty error.
    bc = band_coverage(d0[d0.method == "K0"])
    cwc = float(bc.coverage.mean()) if len(bc) else np.nan
    all6 = bc.set_index("circuit").coverage.reindex(tags).fillna(0.0)   # failures uncovered
    inside = bool(len(bc)) and 0.90 <= cwc <= 0.98
    # review cycle 3, finding 11: the frozen rule does not say how a circuit whose original
    # pipeline failed completely counts, so the full-panel gate is not evaluable when any
    # circuit is missing; the evaluable-circuit statistic is reported beside it
    gates.append(dict(cand="K0 band (F2)", circuits=int(len(bc)), coverage=cwc,
                      verdict=(("PASS" if inside else "FAIL") if len(bc) == len(tags) else
                               f"NOT EVALUABLE (full panel; {len(bc)} of {len(tags)} "
                               f"circuits evaluable, coverage there "
                               f"{'inside' if inside else 'outside'} [0.90, 0.98])"),
                      coverage_all_sessions_failed_uncovered=float(all6.mean()),
                      per_circuit=json.dumps({r.circuit: f"{r.covered}/{r.n}"
                                              for r in bc.itertuples()})))
    cov = bc.set_index("circuit").coverage
    # T4: orientation against B50
    w = ct.pivot(index="circuit", columns="method", values="rms")
    gates.append(dict(cand="K0 vs B50", verdict="orientation",
                      circuits=int(w["K0"].notna().sum()) if "K0" in w else 0,
                      per_circuit=json.dumps((w["K0"] / B50_MS).round(2).dropna().to_dict()
                                             if "K0" in w else {})))
    # P4: retention under the per-fold screen that was applied
    ret = {}
    for t in tags:
        ps = pd.read_csv(PROS / t / "position_survey.csv")
        flagged = ps.flagged_anchor | ps.flagged_kinematic | ps.flagged_consensus
        sf = pd.read_csv(PROS / t / "screened_folds.csv")
        ret[t] = dict(calibration_laps=len(ps), session_flagged=int(flagged.sum()),
                      session_flagged_frac=float(flagged.mean()),
                      max_fold_excluded_frac=float((sf.excluded / sf.calibration_laps).max()),
                      folds_rebuilt=int(sf.rebuilt.sum()), folds=int(len(sf)))
    nok = sum(v["max_fold_excluded_frac"] <= 0.05 for v in ret.values())
    gates.append(dict(cand="screen retention", circuits=len(ret), sessions_ok=nok,
                      verdict=("NOT EVALUABLE" if len(ret) < 5 else
                               "PASS" if nok >= 5 else "FAIL"),
                      per_circuit=json.dumps({k: round(v["max_fold_excluded_frac"], 4)
                                              for k, v in ret.items()})))
    # P5: no harm on circuits where both references exist
    for m in ("K0", "D"):
        diff, r = panel_diff(ct, f"{m}-scr", m)
        missing = sorted(set(w.index) - set(diff.index))
        rebuilt = sum(ret[c]["folds_rebuilt"] for c in diff.index if c in ret)
        v, r = p5_verdict(diff, r, rebuilt)
        gates.append(dict(cand=f"{m}-scr", base=m, circuits=int(len(diff)),
                          mean_diff_ms=r["diff"], ci_lo_ms=r["lo"], ci_hi_ms=r["hi"],
                          verdict=v, original_unavailable=json.dumps(missing),
                          per_circuit=json.dumps(diff.round(2).to_dict())))
    # P6: fold failures with and without the screen
    p6 = {}
    for t in tags:
        sf = pd.read_csv(PROS / t / "screened_folds.csv")
        fcp = PROS / t / "fold_checks.json"
        if fcp.exists():
            fc = json.loads(fcp.read_text())
        else:
            # sessions run before amendment A1 wrote no fold_checks.json; they passed the
            # frozen builder's check (no FoldError), and the same 1 % rule is applied to the
            # recorded original and screened fold lengths
            def outside(col):
                v = sf[col].astype(float)
                return list(sf.team[(v / v.median() - 1).abs() > 0.01])
            fc = dict(original_error="", original_outside_tol=outside("length_original_m"),
                      screened_outside_tol=outside("length_screened_m"))
        build = int(sf.get("build_error", pd.Series(dtype=str)).fillna("").astype(bool).sum())
        p6[t] = dict(original=len(fc["original_outside_tol"]),
                     original_error=bool(fc["original_error"]),
                     screened=len(fc["screened_outside_tol"]), screened_build_errors=build)
    gates.append(dict(cand="fold failures (screened <= original)", circuits=len(p6),
                      verdict="PASS" if all(v["screened"] <= v["original"]
                                            for v in p6.values()) else "FAIL",
                      per_circuit=json.dumps(p6)))
    target_lap_faults(d, tags).to_csv(OUT / "target_lap_faults.csv", index=False)
    G = pd.DataFrame(gates)
    G.to_csv(OUT / "gates.csv", index=False)
    pd.DataFrame(ret).T.to_csv(OUT / "retention.csv")
    ct.to_csv(OUT / "circuit_table.csv", index=False)
    ct_c.to_csv(OUT / "circuit_table_common_success.csv", index=False)
    out["coverage_k0"] = cov.to_dict()
    out["fold_checks"] = p6
    out["rms_common_success_k0_minus_d"] = {
        c: float(rms(g[g.method == "K0"].e) - rms(g[g.method == "D"].e))
        for c, g in both.groupby("circuit")}
    (OUT / "summary.json").write_text(json.dumps(out, indent=1, default=str))
    print(G.drop(columns=["per_circuit", "loco"], errors="ignore").to_string())


if __name__ == "__main__":
    main()
