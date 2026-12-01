"""M08A R0 wrappers: run the frozen M08 counterfactual runner with a standard-fold root that
contains only checked folds (review cycle 1, finding 5).

The frozen runner (scripts/m08_timing_counterfactual.py) copies M06's cached fold files into
its --std-root without checking them, and the frozen preparation then loads any file of the
expected name. The wrappers therefore:
  - refuse a caller-supplied --std-root;
  - disable the runner's own unchecked copy (its M06 source is pointed at an empty folder);
  - build a fresh staging --std-root that holds only fold files with a matching verification
    record (apex.integrity.foldcache) or that pass the frozen M06 consistency rule
    (`frozen_fold_check`: every fold length within FOLD_LENGTH_TOL of the median, the
    check build_folds applies before it returns);
  - remove the staging folder afterwards.
A file that is missing, unreadable or fails the rule is not seeded; the frozen preparation
then rebuilds the folds with the unpatched builder, which raises FoldError instead of
accepting inconsistent folds.
"""

from __future__ import annotations

import pickle
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import m08_timing_counterfactual as tc  # noqa: E402

from apex.integrity import foldcache  # noqa: E402
from apex.validation.harness import FOLD_LENGTH_TOL  # noqa: E402


def frozen_fold_check(path: Path) -> bool:
    """The frozen M06 fold consistency rule, re-applied to a cached fold file."""
    folds = pickle.loads(Path(path).read_bytes())
    lengths = np.array([float(v[0].length) for v in folds.values()])
    if len(lengths) == 0 or not np.all(np.isfinite(lengths)):
        return False
    return bool(np.all(np.abs(lengths / np.median(lengths) - 1.0) <= FOLD_LENGTH_TOL))


def check_argv(argv: list[str]) -> list[str]:
    if any(a == "--std-root" or a.startswith("--std-root=") for a in argv):
        raise SystemExit("--std-root is set by the wrapper (checked staging folder only)")
    return argv


def prepare_std_root(gen_root: Path, tagname: str, sources) -> Path:
    """A fresh staging --std-root under gen_root/.staging with only checked folds."""
    stage = foldcache.staging_dir(Path(gen_root))
    seeded = foldcache.seed_checked(sources, stage / tagname, frozen_fold_check)
    print(f"checked folds seeded for {tagname}: {seeded}", flush=True)
    return stage


def run(argv: list[str], gen_root: Path, sources_of) -> None:
    """Run the frozen counterfactual runner for argv (year, event, options) with outputs
    under gen_root and a checked staging std-root seeded from sources_of(tagname)."""
    argv = check_argv(list(argv))
    year, event = int(argv[0]), argv[1]
    session = argv[argv.index("--session") + 1] if "--session" in argv else "Q"
    tagname = f"{year}_{event.replace(' ', '_')}_{session}"
    stage = prepare_std_root(gen_root, tagname, sources_of(tagname))
    tc.GEN = Path(gen_root)
    tc.M06_SESS = Path(gen_root) / ".no-unchecked-copy"      # the runner's copy finds nothing
    sys.argv = [sys.argv[0], *argv, "--std-root", str(stage)]
    try:
        tc.main()
    finally:
        foldcache.discard(stage)
