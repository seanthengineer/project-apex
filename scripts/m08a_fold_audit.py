"""M08A fold-cache impact audit: could any completed M06, M08 or M08A result have read
unchecked diagnostic folds?

For every fold pickle under the git-ignored scratch roots:
  namespace   validated path, quarantined (.unchecked/.unverified) or staging
  record      M08A verification record present and matching (apex.integrity.foldcache)
  fold check  the frozen M06 consistency rule re-applied to the stored folds: every fold
              length within FOLD_LENGTH_TOL (1 %) of the median fold length
  identity    SHA-256, and whether it equals a quarantined diagnostic file anywhere

A validated-path file that fails the fold check, or that equals a diagnostic file, would be a
contamination; the audit reports their count.

Run:  python scripts/m08a_fold_audit.py   (writes docs/research/m08a/results/foldcache/)
"""

from __future__ import annotations

import json
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m08_common import ROOT  # noqa: E402

from apex.integrity import foldcache as fc  # noqa: E402
from apex.validation.harness import FOLD_LENGTH_TOL  # noqa: E402

ROOTS = ("outputs/generated/m06/sessions_v2", "outputs/generated/m06/sessions",
         "outputs/generated/m08/prospective", "outputs/generated/m08/r0/std",
         "outputs/generated/m08/dryrun", "outputs/generated/m08a/r0dev/r0/std",
         "outputs/generated/m08a/dryrun", "outputs/generated/m08a/prospective",
         "outputs/generated/m08a/r0reserve")
OUT = ROOT / "docs" / "research" / "m08a" / "results" / "foldcache"


def fold_lengths(p: Path):
    try:
        folds = pickle.loads(p.read_bytes())
        return {str(t): float(v[0].length) for t, v in folds.items()}
    except Exception as ex:  # noqa: BLE001 - recorded, not raised
        return f"{type(ex).__name__}"


def main():
    rows = []
    for r in ROOTS:
        base = ROOT / r
        if not base.is_dir():
            continue
        for a in fc.audit(base):
            p = base / a["path"]
            L = fold_lengths(p)
            ok = None
            if isinstance(L, dict) and L:
                v = np.array(list(L.values()))
                ok = bool(np.all(np.abs(v / np.median(v) - 1.0) <= FOLD_LENGTH_TOL))
            try:
                digest = fc.sha256(p)
            except OSError as ex:          # unreadable or removed since enumeration
                digest, L = "", f"read failure: {type(ex).__name__}"
                ok = None
            rows.append(dict(root=r, **a, sha256=digest,
                             folds=len(L) if isinstance(L, dict) else 0,
                             load_error="" if isinstance(L, dict) else L,
                             passes_frozen_fold_check=ok,
                             min_fold_m=min(L.values()) if isinstance(L, dict) and L else None,
                             max_fold_m=max(L.values()) if isinstance(L, dict) and L else None))
    d = pd.DataFrame(rows)
    diag = {h for h in d[d.namespace == "quarantined"].sha256 if h}
    d["equals_a_diagnostic_file"] = d.sha256.isin(diag) & (d.namespace == "validated_path")
    OUT.mkdir(parents=True, exist_ok=True)
    d.to_csv(OUT / "audit.csv", index=False)
    v = d[d.namespace == "validated_path"]
    summary = dict(files=int(len(d)), validated_path=int(len(v)),
                   quarantined=int((d.namespace == "quarantined").sum()),
                   validated_path_failing_fold_check=int(
                       v.passes_frozen_fold_check.eq(False).sum()),
                   validated_path_equal_to_diagnostic=int(v.equals_a_diagnostic_file.sum()),
                   validated_path_with_m08a_record=int(v.verified.sum()),
                   unreadable_or_empty=int(((d.load_error != "") | (d.folds == 0)).sum()),
                   note="a snapshot of the surviving files; historical fold reads were not "
                        "recorded")
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    print(d[["root", "path", "namespace", "verified", "folds", "passes_frozen_fold_check",
             "equals_a_diagnostic_file"]].to_string(index=False))
    print(summary)


if __name__ == "__main__":
    main()
