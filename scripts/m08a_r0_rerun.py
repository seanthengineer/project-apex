"""M08A: re-run the M08 R0 counterfactual runner (amendment A2 version, unchanged) on the
development panel into a separate output root, so that the calibration-only condition, the
scored-cohort key sets and the calibration-pool turnover exist for development sessions too.

The M08 runner (scripts/m08_timing_counterfactual.py) is imported and called unchanged; its
outputs go to outputs/generated/m08a/r0dev/ (git-ignored), so the M08 records under
outputs/generated/m08/r0/ are never overwritten. Its standard folds come only from a checked
staging folder (scripts/m08a_r0_common.py; review cycle 1, finding 5): M06's cached folds
are seeded only if they pass the frozen fold consistency rule.

Run:  python scripts/m08a_r0_rerun.py <year> "<event>" --modes consistent
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import m08a_r0_common as common  # noqa: E402
from m08_common import ROOT  # noqa: E402

M08A_R0 = ROOT / "outputs" / "generated" / "m08a" / "r0dev"
M06_SESS = ROOT / "outputs" / "generated" / "m06" / "sessions_v2"

if __name__ == "__main__":
    # review cycle 3, item 18: no legacy seeding; without a record the frozen builder rebuilds
    common.run(sys.argv[1:], M08A_R0, lambda tag: [M06_SESS / tag], legacy=False)
