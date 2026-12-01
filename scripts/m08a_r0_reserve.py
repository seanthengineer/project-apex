"""M08A: the M08 R0 counterfactual runner (A2 version, unchanged) on the reserve session,
reading the session's standard folds only through a verified staging seed.

The standard folds of the reserve are those published by scripts/m08a_prospective.py with a
verification record. They are copied into a private staging root that serves as the runner's
--std-root, so the frozen preparation inside the runner can load nothing unverified. A
missing or unverified file is never seeded; the frozen preparation then rebuilds the folds
with the unpatched M06 builder, which raises FoldError rather than accept bad folds.

Outputs: outputs/generated/m08a/r0reserve/r0/<tag>/<mode>/ (git-ignored).

Run:  python scripts/m08a_r0_reserve.py <year> "<event>" [--modes identity,consistent]
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import m08_timing_counterfactual as tc  # noqa: E402
from m08_common import ROOT  # noqa: E402

from apex.integrity import foldcache  # noqa: E402

PROS = ROOT / "outputs" / "generated" / "m08a" / "prospective"
OUT = ROOT / "outputs" / "generated" / "m08a" / "r0reserve"

if __name__ == "__main__":
    year, event = int(sys.argv[1]), sys.argv[2]
    tag = f"{year}_{event.replace(' ', '_')}_Q"
    stage = foldcache.staging_dir(PROS)
    seeded = foldcache.seed_verified(PROS / tag, stage / tag)
    print(f"verified folds seeded: {seeded}", flush=True)
    tc.GEN = OUT
    sys.argv += ["--std-root", str(stage)]
    try:
        tc.main()
    finally:
        foldcache.discard(stage)
