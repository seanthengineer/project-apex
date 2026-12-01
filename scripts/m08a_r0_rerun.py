"""M08A: re-run the M08 R0 counterfactual runner (amendment A2 version, unchanged) on the
development panel into a separate output root, so that the calibration-only condition, the
scored-cohort key sets and the calibration-pool turnover exist for development sessions too.

The M08 runner (scripts/m08_timing_counterfactual.py) is imported and called unchanged; only
its output root moves to outputs/generated/m08a/r0dev/ (git-ignored), so the M08 records under
outputs/generated/m08/r0/ are never overwritten.

Run:  python scripts/m08a_r0_rerun.py <year> "<event>" --modes consistent
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import m08_timing_counterfactual as tc  # noqa: E402
from m08_common import ROOT  # noqa: E402

M08A_R0 = ROOT / "outputs" / "generated" / "m08a" / "r0dev"

if __name__ == "__main__":
    tc.GEN = M08A_R0          # root = GEN / "r0" / <tag>; std_root = GEN / "r0" / "std"
    tc.main()
