"""M08 gate G2: the prospective runner reproduces M06's published scores on a development session.

Compares the dry run of scripts/m08_prospective.py on Sochi 2020 (written with --out-root to
outputs/generated/m08/dryrun/) with M06's published per-lap scores for K0 and D
(docs/research/m06/results/cross_circuit/sessions/).

Run:  python scripts/m08_g2_check.py      (exit code 0 = PASS)
"""

from __future__ import annotations

import sys

import numpy as np
import pandas as pd
from m08_common import GEN, ROOT

TAG = "2020_Russian_Grand_Prix_Q"
KEY = ["driver", "lap_number", "method"]


TOL_MS = 1e-9      # floating-point reproduction; the rows must otherwise match one to one


def compare(a: pd.DataFrame, b: pd.DataFrame) -> dict:
    """Keyed comparison of two per-lap score tables. Duplicate keys on either side fail, and
    so do empty tables (review cycle 3, finding 21)."""
    if a.empty or b.empty:
        return dict(rows=0, duplicates=0, unmatched=0, nan_mismatch=0, max_abs_ms=np.nan,
                    bit_exact=False, ok=False)
    dup =int(a.duplicated(KEY).sum() + b.duplicated(KEY).sum())
    j = a.merge(b, on=KEY, suffixes=("_m06", "_m08"), how="outer", indicator=True)
    unmatched = int((j._merge != "both").sum())
    worst, nan_mismatch, exact = 0.0, 0, True
    for c in ("e_s1", "e_s2", "e_dur"):
        x, y = j[f"{c}_m06"].to_numpy(float), j[f"{c}_m08"].to_numpy(float)
        same_nonfinite = (x == y) | (np.isnan(x) & np.isnan(y))
        both_finite = np.isfinite(x) & np.isfinite(y)
        nan_mismatch += int((~both_finite & ~same_nonfinite).sum())   # NaN or inf mismatches
        if both_finite.any():
            worst = max(worst, float(np.max(np.abs(x[both_finite] - y[both_finite]))))
        exact &= bool(np.array_equal(x, y, equal_nan=True))
    ok = (len(j) > 0 and dup == 0 and unmatched == 0 and nan_mismatch == 0
          and worst < TOL_MS)
    return dict(rows=len(j), duplicates=dup, unmatched=unmatched, nan_mismatch=nan_mismatch,
                max_abs_ms=worst, bit_exact=exact, ok=ok)


def main() -> int:
    m06 = pd.read_csv(ROOT / "docs/research/m06/results/cross_circuit/sessions" / TAG /
                      "scores_sf.csv")
    m08 = pd.read_csv(GEN / "dryrun" / TAG / "scores.csv")
    m08 = m08[m08["mask"] == "sf"]
    r = compare(m06[m06.method.isin(["K0", "D"])], m08[m08.method.isin(["K0", "D"])])
    print(f"G2 {TAG}: rows {r['rows']}, duplicate keys {r['duplicates']}, unmatched "
          f"{r['unmatched']}, NaN mismatches {r['nan_mismatch']}, max |difference| "
          f"{r['max_abs_ms']:.3g} ms, bit-exact {r['bit_exact']} -> "
          f"{'numerical match; exact (bit-identical) reproduction not met' if r['ok'] and not r['bit_exact'] else 'exact match' if r['ok'] else 'FAIL'}")
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
