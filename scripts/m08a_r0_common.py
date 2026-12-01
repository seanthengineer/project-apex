"""M08A R0 wrappers: run the frozen M08 counterfactual runner with a standard-fold root that
contains only checked folds (review cycles 1 and 2, findings 5 and 18).

The frozen runner (scripts/m08_timing_counterfactual.py) copies fold files from its M06
source folder into its --std-root without checking them, and the frozen preparation then
loads any file of the expected name. The wrappers therefore:
  - refuse a caller-supplied --std-root;
  - create a fresh private staging folder, and point the runner's M06 source at an EMPTY
    folder created inside that stage, so its unchecked copy can find nothing;
  - seed the stage through apex.integrity.foldcache.seed_checked, which judges the STAGED
    bytes: a fold file is kept only if its bytes match a verification record, or, for a
    declared legacy source (M06's own runs, which never used the A1 patch), if the staged
    copy passes `frozen_fold_check`;
  - remove the staging folder afterwards.
Without a seeded file, the frozen preparation rebuilds the folds with the unpatched M06
builder, which raises FoldError instead of accepting inconsistent folds.
"""

from __future__ import annotations

import math
import pickle
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import m08_timing_counterfactual as tc  # noqa: E402

from apex.integrity import foldcache  # noqa: E402
from apex.validation.harness import FOLD_LENGTH_TOL  # noqa: E402


def frozen_fold_check(path: Path) -> bool:
    """A loadable LOTO fold payload that satisfies the frozen M06 consistency rule: at
    least two folds, each a (reference, line stations) pair with a positive finite length
    and finite S1/S2 stations, every length within FOLD_LENGTH_TOL of the median."""
    folds = pickle.loads(Path(path).read_bytes())
    if not isinstance(folds, dict) or len(folds) < 2:
        return False
    lengths = []
    for v in folds.values():
        if not (isinstance(v, tuple) and len(v) == 2) or v[1] is None:
            return False
        ref, lines = v
        L = float(getattr(ref, "length", float("nan")))
        s1 = float(getattr(lines, "s1", float("nan")))
        s2 = float(getattr(lines, "s2", float("nan")))
        if not (math.isfinite(L) and L > 0 and math.isfinite(s1) and math.isfinite(s2)):
            return False
        lengths.append(L)
    lengths = np.array(lengths)
    return bool(np.all(np.abs(lengths / np.median(lengths) - 1.0) <= FOLD_LENGTH_TOL))


def check_argv(argv: list[str]) -> list[str]:
    if any(a == "--std-root" or a.startswith("--std-root=") for a in argv):
        raise SystemExit("--std-root is set by the wrapper (checked staging folder only)")
    return argv


def prepare_std_root(gen_root: Path, tagname: str, sources, legacy: bool = True) -> Path:
    """A fresh staging --std-root under gen_root/.staging with only checked folds."""
    stage = foldcache.staging_dir(Path(gen_root))
    seeded = foldcache.seed_checked(sources, stage / tagname,
                                    frozen_fold_check if legacy else None)
    print(f"checked folds seeded for {tagname}: {seeded}", flush=True)
    return stage


def run(argv: list[str], gen_root: Path, sources_of, legacy: bool = True) -> None:
    """Run the frozen counterfactual runner for argv (year, event, options) with outputs
    under gen_root and a checked staging std-root seeded from sources_of(tagname).
    legacy=False accepts only fold files with a matching verification record."""
    argv = check_argv(list(argv))
    year, event = int(argv[0]), argv[1]
    session = argv[argv.index("--session") + 1] if "--session" in argv else "Q"
    tagname = f"{year}_{event.replace(' ', '_')}_{session}"
    stage = prepare_std_root(gen_root, tagname, sources_of(tagname), legacy)
    empty = stage / ".m06-source-empty"
    empty.mkdir()
    tc.GEN = Path(gen_root)
    tc.M06_SESS = empty                     # the runner's own copy loop finds nothing
    sys.argv = [sys.argv[0], *argv, "--std-root", str(stage)]
    try:
        tc.main()
    finally:
        foldcache.discard(stage)
