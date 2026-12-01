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

import hashlib
import io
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


def check_tag(tag: str) -> str:
    """Review cycle 1, finding 16: R1 binds to the frozen reserve (protocol v2 section 2)."""
    if tag != RESERVE_TAG:
        raise SystemExit(f"R1 is defined only for the frozen reserve {RESERVE_TAG}, not {tag}")
    return tag


RUN_METHODS = ("K0", "D", "K0-LO", "D-LO", "K0-scr", "D-scr")
LEDGER = ROOT / "docs" / "research" / "m08a" / "dataset-ledger.md"


def acquisition_recorded(ledger: Path = LEDGER) -> bool:
    """The R1 ledger row records an acquisition (not pending, not failed)."""
    for ln in Path(ledger).read_text(encoding="utf-8").splitlines():
        if ln.startswith("| R1 |"):
            low = ln.lower()
            return "pending" not in low and "failed" not in low
    return False


BOUND = ("scores.csv", "gates.json", "m08_manifest.json", "cohort.csv")


def snapshot(run_dir: Path) -> dict:
    """Read every bound file ONCE; validation and scoring then use these same bytes
    (review cycle 3, item 25)."""
    out = {}
    for f in BOUND + ("run_complete.json",):
        p = Path(run_dir) / f
        out[f] = p.read_bytes() if p.is_file() else None
    return out


def _json(b):
    try:
        v = json.loads(b.decode("utf-8"))
        return v if isinstance(v, dict) else None
    except (AttributeError, UnicodeDecodeError, ValueError):
        return None


def _scores(b) -> pd.DataFrame:
    s = pd.read_csv(io.BytesIO(b), float_precision="round_trip")
    return s[s["mask"] == "sf"] if "mask" in s else s


def snapshot_problems(snap: dict, tag: str) -> list[str]:
    """Reviews 2 and 3 (items 22, 25): a reserve run is evaluated only if it is the staged
    runner's COMPLETED run of this session: a well-formed completion record with a run id and
    the hash of every bound file; manifest and record naming this session; typed, agreeing
    gate records (passed is True in both); unique (driver, lap, method) keys; every method on
    every scored lap; the scored laps equal to the cohort file's cohort keys; the cohort size
    equal in the manifest, the completion record and the scores."""
    missing = [f for f, b in snap.items() if b is None]
    if missing:
        return [f"missing {f}" for f in missing]
    out = []
    done, m, g = _json(snap["run_complete.json"]), _json(snap["m08_manifest.json"]), \
        _json(snap["gates.json"])
    if done is None or m is None or g is None:
        return ["malformed completion record, manifest or gates"]
    for f in BOUND:
        if (done.get("files") or {}).get(f) != hashlib.sha256(snap[f]).hexdigest():
            out.append(f"{f} differs from the completion record")
    if not str(done.get("run_id", "")).strip():
        out.append("completion record has no run id")
    for name, val in (("manifest", m.get("session")), ("completion record",
                                                       done.get("session"))):
        if val != tag:
            out.append(f"{name} session {val!r} is not {tag!r}")
    if not str(m.get("runner", "")).startswith("m08a_prospective"):
        out.append("not produced by the staged M08A runner")
    if g.get("passed") is not True or (m.get("gates") or {}).get("passed", True) is not True:
        out.append("gates not recorded as passed (True) in both the gate file and manifest")
    try:
        s = _scores(snap["scores.csv"])
        c = pd.read_csv(io.BytesIO(snap["cohort.csv"]))
    except (ValueError, KeyError) as ex:
        return out + [f"unreadable table: {type(ex).__name__}"]
    key = ["driver", "lap_number", "method"]
    if s.empty or s.duplicated(key).any():
        return out + ["empty score table or duplicate (driver, lap, method) keys"]
    laps = {(str(d), int(n)) for d, n in s[["driver", "lap_number"]].drop_duplicates()
            .itertuples(index=False)}
    for meth in RUN_METHODS:
        got = {(str(d), int(n)) for d, n in s[s.method == meth][["driver", "lap_number"]]
               .itertuples(index=False)}
        if got != laps:
            out.append(f"method {meth} covers {len(got)} of {len(laps)} cohort laps")
    coh = c[c["cohort"].astype(str) == "True"] if "cohort" in c else c.iloc[0:0]
    ckeys = {(str(d), int(n)) for d, n in coh[["driver", "lap_number"]]
             .itertuples(index=False)}
    if ckeys != laps:
        out.append(f"scored laps ({len(laps)}) differ from the cohort file ({len(ckeys)})")
    for name, val in (("manifest", m.get("cohort")), ("completion record",
                                                      done.get("cohort"))):
        if not isinstance(val, int) or val != len(laps):
            out.append(f"{name} cohort {val!r} differs from {len(laps)} scored laps")
    return out


def run_problems(run_dir: Path, tag: str) -> list[str]:
    return snapshot_problems(snapshot(run_dir), tag)


def evaluate_reserve(root: Path, tag: str) -> dict:
    """R1 through its single entry point: frozen tag, ledger acquisition, then the snapshot's
    provenance, and the coverage scored from the SAME snapshot."""
    if tag != RESERVE_TAG:
        return dict(verdict="NOT EVALUABLE", reason=f"{tag} is not the frozen reserve")
    if not acquisition_recorded(LEDGER):
        return dict(verdict="NOT EVALUABLE", reason="the ledger records no acquisition")
    snap = snapshot(Path(root) / tag)
    problems = snapshot_problems(snap, tag)
    if problems:
        return dict(verdict="NOT EVALUABLE", reason="run provenance: " + "; ".join(problems))
    d = frame(_scores(snap["scores.csv"]), tag)
    return reserve_verdict(coverage(d, "K0"), _json(snap["gates.json"]), tag)


def load(root: Path, tag: str) -> pd.DataFrame:
    d = pd.read_csv(root / tag / "scores.csv", float_precision="round_trip")
    return frame(d[d["mask"] == "sf"], tag)


def frame(d: pd.DataFrame, tag: str) -> pd.DataFrame:
    d = d.copy()
    for c in ("e_dur", "q_s1", "q_s2"):           # an all-failure table has none of these
        if c not in d:
            d[c] = np.nan
    d["session"] = d["circuit"] = tag
    d["e"] = d["e_dur"].astype(float)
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
    tag = check_tag(sys.argv[1] if len(sys.argv) > 1 else RESERVE_TAG)
    OUT.mkdir(parents=True, exist_ok=True)
    frames = {"semantics": [], "coverage": [], "paired": []}
    _, s6, c6, p6 = evaluate(GEN / "prospective", pa.EXPECTED_TAGS,
                             "m08_prospective_exposed")
    for k, v in zip(frames, (s6, c6, p6)):
        frames[k].append(v)
    gates = None
    rdir = M08A_PROS / tag
    if not acquisition_recorded():
        verdict = dict(verdict="NOT EVALUABLE",
                       reason="the ledger records no acquisition of the reserve")
    else:
        verdict = evaluate_reserve(M08A_PROS, tag)
        if not run_problems(rdir, tag):
            gates = json.loads((rdir / "gates.json").read_text())
            _, sr, cr, prr = evaluate(M08A_PROS, [tag], "reserve")
            for k, v in zip(frames, (sr, cr, prr)):
                frames[k].append(v)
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
