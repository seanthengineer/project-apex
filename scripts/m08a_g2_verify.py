"""M08A supplementary verification of M08 gate G2 (the frozen G2 verdict, exact reproduction
of M06's published scores, stays FAIL as written).

Sochi 2020 Q, K0 and D, start/finish mask. Five checks:
  1. computation boundary   M08 runner (M08 dry run) and the M08A staged runner, both against
                            M06's ORIGINAL run output (outputs/generated/m06/sessions_v2/...):
                            text and bitwise identity of every score
  2. serialization boundary M06's PUBLISHED copy (scores_sf.csv) against the original, read with
                            a correctly rounded parser: the observed per-value differences
                            (count, maximum, ULP distance), reported, not gated
  3. publication replay     the M06 publication step (scripts/m06_publish_results.sh, line 36:
                            pandas.read_csv with its default fast parser, then to_csv) re-run on
                            the original output reproduces the published file line for line;
                            this exact replay is what the serialization result rests on
  4. recomputation          e_dur against e_s2 - e_s1 (both from the same crossings): the
                            difference must lie within the forward-error bound for session-time
                            operands (apex.evidence.numeric.forward_error_bound_ms)
  5. fold rebuild           folds rebuilt from scratch by the staged runner against M06's
                            cached folds: maximum coordinate difference
Arithmetic bound (reported beside check 2; review cycle 2, finding 3): forward_error_bound_ms(
T_max, 4), T_max = the largest magnitude among the official event times and predicted
crossings of the scored laps. It concerns arithmetic roundoff, not serialization, and does not
enter the PASS condition. All comparisons require the full roster: 80 laps, each with exactly
K0 and D, unique keys and equal key sets.

Run:  python scripts/m08a_g2_verify.py   (writes docs/research/m08a/results/g2/)
"""

from __future__ import annotations

import dataclasses
import io
import json
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m08_common import ROOT  # noqa: E402

from apex.evidence.numeric import equivalence, forward_error_bound_ms, ulp_distance  # noqa: E402

TAG = "2020_Russian_Grand_Prix_Q"
ORIG = ROOT / "outputs/generated/m06/sessions_v2" / TAG
PUB = ROOT / "docs/research/m06/results/cross_circuit/sessions" / TAG / "scores_sf.csv"
M08DRY = ROOT / "outputs/generated/m08/dryrun" / TAG
M08ADRY = ROOT / "outputs/generated/m08a/dryrun" / TAG
OUT = ROOT / "docs/research/m08a/results/g2"
KEY = ["driver", "lap_number", "method"]
COLS = ["e_s1", "e_s2", "e_dur"]


def read(p: Path, precise=True) -> pd.DataFrame:
    d = pd.read_csv(p, float_precision="round_trip" if precise else None)
    d = d[(d["mask"] == "sf") & d.method.isin(["K0", "D"])]
    return d.sort_values(KEY).reset_index(drop=True)


def text_rows(p: Path) -> dict:
    lines = p.read_text(encoding="utf-8").splitlines()
    hdr = lines[0].split(",")
    out = {}
    for ln in lines[1:]:
        f = dict(zip(hdr, ln.split(",")))
        if f.get("mask") == "sf" and f["method"] in ("K0", "D"):
            out[(f["driver"], f["lap_number"], f["method"])] = tuple(f[c] for c in COLS)
    return out


EXPECTED_ROWS = 160          # the 80 cohort laps of Sochi 2020 Q x {K0, D}


def paired(a: Path, b: Path, cohort: set | None = None):
    """Outer-joined keyed tables; refuses duplicate keys, unequal key sets or an incomplete
    roster (review cycle 1, finding 2), so a partial comparison cannot be certified."""
    x, y = read(a), read(b)
    for name, t in (("a", x), ("b", y)):
        if t.duplicated(KEY).any():
            raise SystemExit(f"duplicate keys in {name}")
        per_lap = t.groupby(["driver", "lap_number"]).method.agg(lambda s: tuple(sorted(s)))
        if len(per_lap) != EXPECTED_ROWS // 2 or (per_lap != ("D", "K0")).any():
            raise SystemExit(f"roster of {name}: expected {EXPECTED_ROWS // 2} laps each with "
                             "exactly K0 and D (review cycle 2, finding 2)")
    j = x.merge(y, on=KEY, suffixes=("_a", "_b"), how="outer", indicator=True)
    if (j._merge != "both").any() or len(j) != EXPECTED_ROWS:
        raise SystemExit(f"key sets differ or roster incomplete: {len(j)} rows, "
                         f"{int((j._merge != 'both').sum())} unmatched")
    if cohort is not None:
        scored = {(str(d), int(n)) for d, n in j[["driver", "lap_number"]]
                  .drop_duplicates().itertuples(index=False)}
        bad = cohort_problems(scored, cohort)
        if bad:
            raise SystemExit(f"compared laps are not the M06 scored cohort: {bad}")
    return j


def cohort_problems(scored: set, cohort: set) -> list[str]:
    """Review cycle 3, item 2: the compared laps must be exactly the original M06 scored
    cohort, not merely 80 keys that agree with each other."""
    out = []
    if scored != cohort:
        out.append(f"{len(scored - cohort)} compared laps outside the cohort, "
                   f"{len(cohort - scored)} cohort laps missing")
    return out


def cohort_keys() -> set:
    c = pd.read_csv(ORIG / "cohort.csv")
    c = c[c["cohort"].astype(str) == "True"]
    return {(str(d), int(n)) for d, n in c[["driver", "lap_number"]].itertuples(index=False)}


def boundary(a: Path, b: Path, cohort: set | None = None) -> dict:
    ta, tb = text_rows(a), text_rows(b)
    same_text = sum(ta[k] == tb.get(k) for k in ta)
    j = paired(a, b, cohort)
    va = j[[c + "_a" for c in COLS]].to_numpy(float).ravel()
    vb = j[[c + "_b" for c in COLS]].to_numpy(float).ravel()
    rep = equivalence(va, vb, atol=0.0)
    return dict(rows=len(j), values=rep.n, text_identical_rows=same_text,
                nonfinite_mismatch=rep.nonfinite_mismatch,
                bitwise_equal=rep.bitwise_equal, differing=rep.differing)


def t_max_s() -> float:
    """Largest magnitude among ALL operands of the error arithmetic (review cycle 1,
    finding 3): the official event times and the predicted crossings h1, h2 of K0 and D,
    as recorded by the R0 runner for the same session and cohort."""
    p = pd.read_csv(ROOT / "outputs/generated/m08/r0" / TAG / "consistent" / "predictions.csv")
    p = p[(p.cond == "std") & p.method.isin(["K0", "D"])]
    return float(np.nanmax(np.abs(p[["label_t1", "label_t2", "h1", "h2"]].to_numpy(float))))


def fold_rebuild() -> dict:
    a = pickle.loads(next(M08ADRY.glob("folds_*.pkl")).read_bytes())
    b = pickle.loads(next(ORIG.glob("folds_*.pkl")).read_bytes())
    worst, pts, total = 0.0, 0, 0
    for t in a:
        x, y = a[t][0].xy, b[t][0].xy
        d = np.abs(x - y)
        worst = max(worst, float(d.max()))
        pts += int((d > 0).any(axis=1).sum())
        total += len(x)
        for f in dataclasses.fields(a[t][1]) if dataclasses.is_dataclass(a[t][1]) else ():
            worst = max(worst, float(abs(getattr(a[t][1], f.name) - getattr(b[t][1], f.name))))
    u = max(float(np.nanmax(ulp_distance(a[t][0].xy, b[t][0].xy))) for t in a)
    return dict(folds=len(a), points=total, points_differing=pts, max_abs_m=worst,
                max_ulps=u)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    res = {}
    res["computation_m08_runner_vs_m06_original"] = boundary(M08DRY / "scores.csv",
                                                             ORIG / "scores.csv", cohort_keys())
    res["computation_m08a_staged_vs_m06_original"] = boundary(M08ADRY / "scores.csv",
                                                              ORIG / "scores.csv", cohort_keys())
    tmax = t_max_s()
    atol = forward_error_bound_ms(tmax, 4)
    j = paired(PUB, ORIG / "scores.csv", cohort_keys())
    va = j[[c + "_a" for c in COLS]].to_numpy(float).ravel()
    vb = j[[c + "_b" for c in COLS]].to_numpy(float).ravel()
    rep = equivalence(va, vb, atol=atol)
    # The serialization result rests on the exact publication replay (below); the arithmetic
    # bound is a supplementary materiality check, not the explanation of the difference.
    res["serialization_published_vs_original"] = dict(
        scope="Sochi 2020 Q, K0 and D, start/finish mask, 80 laps",
        values=rep.n, bitwise_equal=rep.bitwise_equal, differing=rep.differing,
        nonfinite_mismatch=rep.nonfinite_mismatch, max_abs_ms=rep.max_abs,
        max_ulps=rep.max_ulps, arithmetic_bound_ms=atol, t_max_s=tmax,
        within_bound=rep.within_tolerance, verdict=rep.verdict)
    s = pd.read_csv(ORIG / "scores.csv")
    buf = io.StringIO()
    s[s["mask"] == "sf"].to_csv(buf, index=False)
    replay = buf.getvalue().splitlines()
    pub = PUB.read_text(encoding="utf-8").splitlines()
    res["publication_replay"] = dict(lines=len(pub), identical=replay == pub)
    y2 = read(ORIG / "scores.csv")
    dd = (y2.e_dur - (y2.e_s2 - y2.e_s1)).abs().to_numpy(float)
    res["recomputation_e_dur_vs_line_errors"] = dict(
        values=int(np.isfinite(dd).sum()), max_abs_ms=float(np.nanmax(dd)),
        bound_ms=forward_error_bound_ms(tmax, 8),
        within_bound=bool(np.nanmax(dd) <= forward_error_bound_ms(tmax, 8)))
    res["fold_rebuild_m08a_vs_m06_cache"] = fold_rebuild()
    res["literal_g2_exact_reproduction_of_published_scores"] = \
        res["serialization_published_vs_original"]["bitwise_equal"]
    ok = (res["computation_m08a_staged_vs_m06_original"]["bitwise_equal"]
          and res["computation_m08_runner_vs_m06_original"]["bitwise_equal"]
          and res["serialization_published_vs_original"]["nonfinite_mismatch"] == 0
          and res["publication_replay"]["identical"]
          and res["recomputation_e_dur_vs_line_errors"]["within_bound"])
    res["supplementary_verification"] = "PASS" if ok else "FAIL"
    (OUT / "verification.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    print(json.dumps(res, indent=1, default=float))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
