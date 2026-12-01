"""M08A: the M08 R0 counterfactual runner (A2 version, unchanged) on the reserve session,
reading the session's standard folds only through a checked staging folder.

The standard folds of the reserve are those published by scripts/m08a_prospective.py with a
verification record (apex.integrity.foldcache). scripts/m08a_r0_common.py seeds a fresh
staging --std-root with them (or with a fold file that passes the frozen consistency rule),
disables the runner's unchecked M06 copy and refuses a caller-supplied --std-root (review
cycle 1, finding 5). Without a seeded file, the frozen preparation rebuilds the folds with
the unpatched M06 builder, which raises FoldError rather than accept inconsistent folds.

Outputs: outputs/generated/m08a/r0reserve/r0/<tag>/<mode>/ (git-ignored).

Run:  python scripts/m08a_r0_reserve.py <year> "<event>" [--modes identity,consistent]
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import m08a_r0_common as common  # noqa: E402
from m08_common import ROOT  # noqa: E402

PROS = ROOT / "outputs" / "generated" / "m08a" / "prospective"
OUT = ROOT / "outputs" / "generated" / "m08a" / "r0reserve"

if __name__ == "__main__":
    # reserve folds come from the staged runner and must carry a verification record
    common.run(sys.argv[1:], OUT, lambda tag: [PROS / tag], legacy=False)
