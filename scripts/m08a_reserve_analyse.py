"""M08A prospective specification v2.0: failure semantics and the reserve re-evaluation.

Definitions (docs/research/m08a/protocol-v2.md section 3), per circuit and method, on the
scored cohort (label available and predictive eligible, fixed before any method runs):
  n_cohort           cohort laps
  successes          laps with a finite duration error
  pipeline_failure   every lap of every method of the family failed with a fold or
                     reference failure (a whole-circuit failure)
  reliability        successes / n_cohort (a pipeline failure counts as 0)
  rms_conditional    RMS of the errors of successful laps (no penalty)
  rms_rfail          RMS under the frozen M06 R-fail rule (historical definition)
  coverage_conditional    share of successful K0 laps with |e| <= 2 sigma (F2 band)
  coverage_unconditional  covered successful laps / n_cohort (failures count as uncovered)
  coverage_f2        the frozen F2 computation (R-fail errors, penalties included; M08 A3)
  paired             laps where both methods succeed: RMS of each and their difference
The reserve verdict R1: the conditional 2 sigma coverage of K0 on the reserve circuit lies in
[0.90, 0.98] -> REPLICATED, outside -> NOT REPLICATED; no evaluable reserve (gates, wet rule,
acquisition, pipeline failure) -> NOT EVALUABLE. One circuit is one unit: R1 is a replication
check of the M08 A3 correction, not a circuit-weighted gate.

The same definitions are also applied to the six M08 prospective sessions, which are
previously exposed data: those rows are descriptive and labelled as such.

Run:  python scripts/m08a_reserve_analyse.py [reserve_tag]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import m08_prospective_analyse as pa  # noqa: E402
from m08_common import GEN, ROOT  # noqa: E402

M08A_PROS = ROOT / "outputs" / "generated" / "m08a" / "prospective"
OUT = ROOT / "docs" / "research" / "m08a" / "results" / "prospective_v2"
RESERVE_TAG = "2023_Spanish_Grand_Prix_Q"
COVERAGE_RANGE = (0.90, 0.98)
FAMILIES = {"original": ("K0", "D", "K0-LO", "D-LO"), "screened": ("K0-scr", "D-scr")}
PIPELINE_REASONS = ("fold failure",)


def load(root: Path, tag: str) -> pd.DataFrame:
    d = pd.read_csv(root / tag / "scores.csv")
    d = d[d["mask"] == "sf"].copy()
    d["session"] = d["circuit"] = tag
    d["e"] = d["e_dur"]
    d["fail"] = d["fail"].fillna("").astype(str)
    return d


def sigma_ms(k: pd.DataFrame) -> pd.Series:
    """F2 band sigma (ms) per lap; invalid crossing-rate variance takes the circuit median."""
    q1, q2 = k.q_s1.astype(float), k.q_s2.astype(float)
    valid = np.isfinite(q1) & np.isfinite(q2) & (q1 > 0) & (q2 > 0)
    x = (1 / q1 ** 2 + 1 / q2 ** 2).where(valid)
    x = x.groupby(k.circuit).transform(lambda s: s.fillna(s.median()))
    return np.sqrt(pa.SIGMA_T ** 2 + pa.SIGMA_M ** 2 * x) * 1000


def semantics(d: pd.DataFrame, family: str) -> pd.DataFrame:
    methods = FAMILIES[family]
    x = d[d.method.isin(methods)]
    rows = []
    for (c, m), g in x.groupby(["circuit", "method"]):
        fam = x[x.circuit == c]
        pipeline = bool(len(fam) and fam.fail.str.contains("|".join(PIPELINE_REASONS)).all())
        ok = g[(g.fail == "") & np.isfinite(g.e.astype(float))]
        rows.append(dict(circuit=c, family=family, method=m, n_cohort=len(g),
                         successes=len(ok), method_failures=len(g) - len(ok),
                         pipeline_failure=pipeline,
                         reliability=len(ok) / len(g) if len(g) else np.nan,
                         rms_conditional=float(np.sqrt(np.mean(ok.e ** 2))) if len(ok)
                         else np.nan))
    return pd.DataFrame(rows)


def rfail_rms(d: pd.DataFrame, family: str) -> pd.DataFrame:
    methods = FAMILIES[family]
    suffix = "-scr" if family == "screened" else ""
    try:
        df, _ = pa.rfail_family(d, methods, suffix)
    except (ValueError, KeyError):
        return pd.DataFrame(columns=["circuit", "method", "rms_rfail"])
    return df.groupby(["circuit", "method"]).e_scored.apply(
        lambda s: float(np.sqrt(np.mean(s ** 2)))).rename("rms_rfail").reset_index()


def coverage(d: pd.DataFrame, method: str = "K0") -> pd.DataFrame:
    k = d[d.method == method].copy()
    if k.empty:
        return pd.DataFrame()
    k["sigma"] = sigma_ms(k)
    ok = (k.fail == "") & np.isfinite(k.e.astype(float))
    k["covered"] = ok & (k.e.abs() <= pa.BAND_K * k.sigma)
    g = k.assign(ok=ok).groupby("circuit")
    out = pd.DataFrame(dict(n_cohort=g.size(), successes=g.ok.sum().astype(int),
                            covered=g.covered.sum().astype(int))).reset_index()
    out["coverage_conditional"] = out.covered / out.successes.replace(0, np.nan)
    out["coverage_unconditional"] = out.covered / out.n_cohort
    try:
        df, _ = pa.rfail_family(d, FAMILIES["original"])
        f2 = pa.band_coverage(df[df.method == method])
        out = out.merge(f2.rename(columns=dict(covered="covered_f2", n="n_f2",
                                               coverage="coverage_f2")),
                        on="circuit", how="left")
    except (ValueError, KeyError):
        out["coverage_f2"] = np.nan
    out["method"] = method
    return out


def paired(d: pd.DataFrame, a="K0", b="D") -> pd.DataFrame:
    w = d[d.method.isin([a, b]) & (d.fail == "")].pivot_table(
        index=["circuit", "driver", "lap_number"], columns="method", values="e",
        aggfunc="first").dropna()
    if w.empty or a not in w or b not in w:
        return pd.DataFrame()
    g = w.groupby("circuit")
    return pd.DataFrame(dict(laps=g.size(),
                             rms_a=g[a].apply(lambda s: float(np.sqrt(np.mean(s ** 2)))),
                             rms_b=g[b].apply(lambda s: float(np.sqrt(np.mean(s ** 2)))))
                        ).assign(diff=lambda t: t.rms_a - t.rms_b, a=a, b=b).reset_index()


def reserve_verdict(cov: pd.DataFrame, gates: dict | None, tag: str) -> dict:
    if gates is None:
        return dict(verdict="NOT EVALUABLE", reason="reserve not acquired or not run")
    if not gates.get("passed", False):
        return dict(verdict="NOT EVALUABLE", reason="quality gates or wet rule failed; the "
                    "owner's limit of one acquisition forbids a replacement")
    r = cov[cov.circuit == tag]
    if r.empty or not np.isfinite(r.coverage_conditional.iloc[0]):
        return dict(verdict="NOT EVALUABLE", reason="no successful K0 lap (pipeline failure)")
    c = float(r.coverage_conditional.iloc[0])
    lo, hi = COVERAGE_RANGE
    return dict(verdict="REPLICATED" if lo <= c <= hi else "NOT REPLICATED",
                coverage_conditional=c, successes=int(r.successes.iloc[0]),
                covered=int(r.covered.iloc[0]),
                coverage_f2=float(r.coverage_f2.iloc[0]) if "coverage_f2" in r else None)


def evaluate(root: Path, tags, label: str):
    d = pd.concat([load(root, t) for t in tags], ignore_index=True)
    sem = pd.concat([semantics(d, f) for f in FAMILIES], ignore_index=True)
    rr = pd.concat([rfail_rms(d, f) for f in FAMILIES], ignore_index=True)
    sem = sem.merge(rr, on=["circuit", "method"], how="left")
    cov = coverage(d, "K0")
    pr = pd.concat([paired(d, "K0", "D"), paired(d, "K0-scr", "D-scr")], ignore_index=True)
    for t in (sem, cov, pr):
        if len(t):
            t.insert(0, "population", label)
    return d, sem, cov, pr


def main():
    tag = sys.argv[1] if len(sys.argv) > 1 else RESERVE_TAG
    OUT.mkdir(parents=True, exist_ok=True)
    frames = {"semantics": [], "coverage": [], "paired": []}
    _, s6, c6, p6 = evaluate(GEN / "prospective", pa.EXPECTED_TAGS,
                             "m08_prospective_exposed")
    for k, v in zip(frames, (s6, c6, p6)):
        frames[k].append(v)
    gates, verdict = None, None
    rdir = M08A_PROS / tag
    if (rdir / "scores.csv").exists():
        gates = json.loads((rdir / "gates.json").read_text())
        _, sr, cr, prr = evaluate(M08A_PROS, [tag], "reserve")
        for k, v in zip(frames, (sr, cr, prr)):
            frames[k].append(v)
        verdict = reserve_verdict(cr, gates, tag)
    else:
        verdict = reserve_verdict(pd.DataFrame(), None, tag)
    for k, v in frames.items():
        pd.concat(v, ignore_index=True).to_csv(OUT / f"{k}.csv", index=False)
    # circuit-weighted summaries of the exposed six under both readings (descriptive)
    k0 = s6[s6.method == "K0"]
    summ = dict(reserve=tag, reserve_gates=gates, r1=verdict,
                m08_six_k0_reliability_mean=float(k0.reliability.mean()),
                m08_six_k0_pipeline_failures=int(k0.pipeline_failure.sum()),
                m08_six_coverage_conditional_mean=float(c6.coverage_conditional.mean()),
                m08_six_coverage_unconditional_mean=float(c6.coverage_unconditional.mean()),
                m08_six_coverage_conditional_successful_circuits=float(
                    c6.coverage_conditional.dropna().mean()))
    (OUT / "summary.json").write_text(json.dumps(summ, indent=1, default=float) + "\n")
    print(json.dumps(summ, indent=1, default=float))


if __name__ == "__main__":
    main()
