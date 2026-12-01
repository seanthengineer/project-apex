"""M08A prospective runner: the M08 runner's scientific steps, unchanged, with the frozen
preparation isolated in a private staging namespace (apex.integrity.foldcache).

Identical to scripts/m08_prospective.py (amendment A1-A3 version) in every scientific step:
the same frozen preparation (scripts/m06_session.prepare), the same A1 fold recording, the
same score / score_lo / screened_folds / fold_check functions (imported, not copied), the
same outputs. What changes is where the frozen preparation writes:
  - it runs with out_root = <root>/.staging/<pid>-<uuid>/, which no other consumer reads;
  - the staging folder is seeded only with fold files that carry a matching verification
    record (apex.integrity.foldcache.seed_verified);
  - after preparation, validated folds are published to <root>/<tag>/folds_<id>.pkl with a
    record, and diagnostic folds (A1, after a FoldError) to <root>/<tag>/diagnostic/ only;
  - the output folder is named from the preparation's own session tag, not the command line;
  - the M08 completion-record guard (quarantine_unverified) is unnecessary and not used.
In addition the M08A target-lap diagnostics (apex.integrity.target, frozen in protocol v2) are
written for every cohort lap, as metadata only (no eligibility change).

Run:  python scripts/m08a_prospective.py <year> "<event>" [--online] [--out-root DIR]
"""

from __future__ import annotations

import argparse
import json
import hashlib
import os
import shutil
import sys
import threading
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import m06_session  # noqa: E402
import m08_prospective as mp  # noqa: E402
from m06_session import prepare  # noqa: E402
from m08_common import CACHE, ROOT, environment, git_state  # noqa: E402
from m08_timing_counterfactual import branch, lo_table  # noqa: E402

from apex.integrity import foldcache  # noqa: E402
from apex.integrity.position import ScreenConfig, screen_laps  # noqa: E402
from apex.integrity.target import TargetConfig, target_lap_integrity  # noqa: E402
from apex.validation import fastf1_adapter as va  # noqa: E402

OUT_ROOT = ROOT / "outputs" / "generated" / "m08a" / "prospective"
_PREPARE_LOCK = threading.Lock()


def staged_prepare(year, event, session, *, online, final_root: Path, run_id: str):
    """Frozen preparation inside a private staging namespace; returns (P, final_out, pub)."""
    # Review cycle 2, finding 20: the A1 builder patch and its status are module-global in
    # the frozen code, so overlapping preparations in one process are serialised; the patch
    # is installed and removed, and the status captured, entirely inside the lock.
    with _PREPARE_LOCK:
        original_builder = m06_session.build_folds
        stage = None
        try:
            mp.FOLD_STATUS.clear()
            m06_session.build_folds = mp.build_folds_recording   # amendment A1 (records only)
            stage = foldcache.staging_dir(final_root)
            guess = f"{year}_{event.replace(' ', '_')}_{session}"
            seeded = foldcache.seed_verified(final_root / guess, stage / guess)
            P = prepare(year, event, session, online=online, out_root=stage)
            err = mp.FOLD_STATUS.get("error", "")
            final_out = final_root / P["tag"]
            final_out.mkdir(parents=True, exist_ok=True)
            pub = foldcache.publish(P["out"], final_out,
                                    "diagnostic" if err else "validated",
                                    run_id=run_id, error=err)
            for f in ("cohort.csv", "run.log"):
                if (P["out"] / f).exists():
                    shutil.copyfile(P["out"] / f, final_out / f)
        finally:
            m06_session.build_folds = original_builder
            mp.FOLD_STATUS.clear()
            if stage is not None:
                foldcache.discard(stage)
    pub["seeded"] = seeded
    return P, final_out, pub


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("year", type=int)
    ap.add_argument("event")
    ap.add_argument("--session", default="Q")
    ap.add_argument("--online", action="store_true")
    ap.add_argument("--out-root", default=None)
    a = ap.parse_args()
    t0 = time.time()
    final_root = Path(a.out_root) if a.out_root else OUT_ROOT
    run_id = f"{int(t0)}"
    P, out, pub = staged_prepare(a.year, a.event, a.session, online=a.online,
                                 final_root=final_root, run_id=run_id)

    def log(msg):
        print(msg, flush=True)
        with open(out / "run.log", "a", encoding="utf-8") as fh:
            fh.write(msg + "\n")

    P["out"], P["log"] = out, log
    # review cycle 3, item 25: a stale completion record never describes this run's files
    (out / "run_complete.json").unlink(missing_ok=True)
    fold_error = pub["error"]                  # recorded by staged_prepare before its reset
    (out / "fold_publication.json").write_text(json.dumps(pub, indent=1))
    marker = out / "fold_failure.json"
    if fold_error:
        marker.write_text(json.dumps(dict(error=fold_error, diagnostic_folds=[
            f["dest"] for f in pub["files"]]), indent=1))
    elif marker.exists():
        marker.unlink()
    (out / "gates.json").write_text(json.dumps(P["gates"], indent=1))
    keys = [(str(d), int(n)) for d, n in P["co"][["driver", "lap_number"]].to_numpy()]

    def failed(methods, why):
        return [dict(driver=k[0], lap_number=k[1], mask="sf", method=m,
                     team=P["team_of"][k], fail=why) for k in keys for m in methods]

    if fold_error:
        rows = failed(("K0", "D"), "fold failure (FoldError, frozen M06 check)")
    else:
        rows = mp.score(P, P["folds"], keys, ("K0", "D"), "")
    log(f"scored K0, D: {len(keys)} laps ({time.time() - t0:.0f} s)")
    lo = va.line_only_lap_boundaries(a.year, P["meta"]["event"], a.session, cache_dir=CACHE,
                                     offline=True)
    lo.to_csv(out / "line_only_boundaries.csv", index=False)
    _, tels_lo = branch(lo_table(P["s"].laps, lo), P["lab"])
    rows += (failed(("K0-LO", "D-LO"), "fold failure (FoldError, frozen M06 check)")
             if fold_error else mp.score_lo(P, tels_lo, keys))
    log(f"scored K0-LO, D-LO ({time.time() - t0:.0f} s)")
    sfolds, frec = mp.screened_folds(P, log)
    frec["published_m"] = np.nan
    frec.to_csv(out / "screened_folds.csv", index=False)
    changed = {t for t, r in zip(frec.team, frec.rebuilt) if r}
    bad_orig = mp.fold_check(P["folds"])
    bad_scr = mp.fold_check(sfolds) + sorted(set(P["folds"]) - set(sfolds))
    (out / "fold_checks.json").write_text(json.dumps(dict(
        original_error=fold_error, original_outside_tol=bad_orig,
        screened_outside_tol=bad_scr), indent=1))
    if bad_scr:
        rows += failed(("K0-scr", "D-scr"), "fold failure after the screen (FoldError rule)")
    else:
        rows += mp.score(P, sfolds, keys, ("K0", "D"), "-scr")
    log(f"scored screened folds ({len(changed)} rebuilt) ({time.time() - t0:.0f} s)")
    pd.DataFrame(rows).to_csv(out / "scores.csv", index=False)
    el = list(P["pool"])
    res = screen_laps([P["pool"][k].raw for k in el], ScreenConfig())
    pd.DataFrame([dict(driver=k[0], lap_number=k[1], team=P["team_of"].get(k), **r.__dict__)
                  for k, r in zip(el, res)]).to_csv(out / "position_survey.csv", index=False)
    # M08A target-lap diagnostics on the cohort (metadata only; protocol v2 section 5)
    tl = target_lap_integrity([P["ptels"][k].raw for k in keys], TargetConfig())
    pd.DataFrame([dict(driver=k[0], lap_number=k[1], team=P["team_of"][k], **r.__dict__,
                       flagged=r.flagged) for k, r in zip(keys, tl)]).to_csv(
        out / "target_integrity.csv", index=False)
    (out / "m08_manifest.json").write_text(json.dumps(dict(
        session=P["tag"], meta=P["meta"], git=git_state(), environment=environment(),
        argv=sys.argv, cohort=len(keys), gates=P["gates"], runtime_s=round(time.time() - t0),
        screen_config=ScreenConfig().__dict__, target_config=TargetConfig().__dict__,
        runner="m08a_prospective (staged fold namespace)"), indent=1, default=str))
    log(f"prospective {P['tag']} done ({time.time() - t0:.0f} s)")
    # Review cycle 2, findings 20 and 22: a completion record written LAST binds the run's
    # outputs by hash; an evaluator accepts a run only with a matching record.
    done = {f: hashlib.sha256((out / f).read_bytes()).hexdigest()
            for f in RUN_FILES if (out / f).exists()}
    tmp = out / f".run_complete.{run_id}.tmp"
    tmp.write_text(json.dumps(dict(session=P["tag"], run_id=run_id, cohort=len(keys),
                                   files=done), indent=1))
    os.replace(tmp, out / "run_complete.json")        # appears only when complete


RUN_FILES = ("scores.csv", "gates.json", "m08_manifest.json", "cohort.csv",
             "fold_checks.json", "fold_publication.json", "screened_folds.csv",
             "line_only_boundaries.csv", "position_survey.csv", "target_integrity.csv")


if __name__ == "__main__":
    main()
