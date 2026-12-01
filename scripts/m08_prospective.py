"""M08 prospective evaluation of one session with the FROZEN methods (protocol section 7).

For one prospective qualifying session (selected by the frozen rule, ledger entry written
before download):
  1. guarded load and M06 preparation (label, predictive and calibration branches, cohort,
     quality gates, LOTO folds), unchanged (scripts/m06_session.prepare);
  2. M06 primary scoring (start/finish-only fits, withheld S1->S2 duration) of K0 and frozen D
     with the frozen score_lap (R-cross, own crossing rates);
  3. the label-free pathway: K0-LO and D-LO from FastF1's line-only boundaries, same folds;
  4. the position screen: every fold's calibration laps screened (apex.integrity.position,
     'combined', frozen ScreenConfig); a fold with an excluded lap is rebuilt with the M06
     seed rule (K0-scr, D-scr); unchanged folds are reused (identical inputs);
  5. the session-wide position survey and per-fold reference diagnostics.

Writes outputs/generated/m08/prospective/<tag>/ (git-ignored); summary tables are copied to
docs/research/m08/results/prospective/ after review.

Run:  python scripts/m08_prospective.py <year> "<event>" [--online]
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import m06_session  # noqa: E402
from m06_session import prepare  # noqa: E402
from m08_common import CACHE, GEN, environment, git_state  # noqa: E402
from m08_timing_counterfactual import branch, lo_table  # noqa: E402

from apex.alignment.banded import use_banded  # noqa: E402
from apex.alignment.session import build_session_reference  # noqa: E402
from apex.integrity.position import ScreenConfig, apply_screen, screen_laps  # noqa: E402
from apex.integrity.timing import predict_crossings  # noqa: E402
from apex.validation import fastf1_adapter as va  # noqa: E402
from apex.validation import harness  # noqa: E402
from apex.validation.harness import (  # noqa: E402
    FOLD_LENGTH_TOL,
    SEED_PATH_TOL,
    FoldError,
    _path_length,
    score_lap,
)

OUT_ROOT = GEN / "prospective"
FOLD_STATUS: dict = {}


def build_folds_recording(pool, team_of, teams, cfg, log=print):
    """Protocol amendment A1 (30 Nov 2026): the FROZEN M06 fold builder, unchanged; when its
    consistency check raises FoldError the failure is recorded (protocol section 9, gate P6)
    and the same folds are rebuilt without the check, for diagnostics and as the base of the
    per-fold screen. Methods on the original folds are then scored as failed."""
    try:
        folds = harness.build_folds(pool, team_of, teams, cfg, log=log)
        FOLD_STATUS.update(error="")
        return folds
    except FoldError as ex:
        FOLD_STATUS.update(error=str(ex))
        log(f"FOLD FAILURE (frozen M06 check): {ex}")
        return {t: build_session_reference([pool[k].raw for k in fold_keys(pool, team_of, t)],
                                           cfg) for t in sorted(teams)}


def quarantine_unverified(out_dir: Path) -> list:
    """Review cycle 2, finding 7: the frozen preparation writes folds to the validated cache
    path before this runner can classify them. A fold file without this runner's completion
    record (fold_checks.json) may come from an interrupted diagnostic build, so it is renamed
    out of the cache before preparation and rebuilt from scratch."""
    if not out_dir.is_dir() or (out_dir / "fold_checks.json").exists():
        return []
    moved = []
    for f in sorted(out_dir.glob("folds_*.pkl")):
        if f.name.endswith((".unchecked.pkl", ".unverified.pkl")):
            continue
        f.replace(f.with_name(f.name[:-len(".pkl")] + ".unverified.pkl"))
        moved.append(f.name)
    return moved


def fold_check(folds) -> list:
    """Teams whose fold length lies outside FOLD_LENGTH_TOL of the median (harness rule)."""
    fl = np.array([f[0].length for f in folds.values()])
    return [t for t, f in folds.items() if abs(f[0].length / np.median(fl) - 1.0)
            > FOLD_LENGTH_TOL]


def fold_keys(pool, team_of, team):
    """Calibration keys of a LOTO fold in build_folds order, with the M06 seed rule."""
    keys = [k for k in pool if team_of[k] != team]
    L = {k: _path_length(pool[k].raw) for k in keys}
    med = float(np.nanmedian(list(L.values())))
    ok = [k for k in keys if abs(L[k] / med - 1.0) <= SEED_PATH_TOL]
    if ok and ok[0] != keys[0]:
        keys.remove(ok[0])
        keys.insert(0, ok[0])
    return keys


def screened_folds(P, log):
    """{team: (ref, lines)} after the per-fold screen, plus a per-fold record."""
    pool, team_of, folds, cfg = P["pool"], P["team_of"], P["folds"], P["cfg"]
    out, recs = {}, []
    for team in sorted(folds):
        keys = [k for k in pool if team_of[k] != team]
        _, kept, res = apply_screen([pool[k].raw for k in keys], "combined")
        excl = [keys[i] for i in range(len(keys)) if i not in kept]
        rec = dict(team=team, calibration_laps=len(keys), excluded=len(excl),
                   excluded_laps=";".join(f"{d} {n}" for d, n in excl),
                   length_original_m=folds[team][0].length)
        if not excl:
            out[team] = folds[team]
            rec.update(length_screened_m=folds[team][0].length, rebuilt=False)
        else:
            sub = {k: pool[k] for k in pool if k not in set(excl)}
            ks = fold_keys(sub, team_of, team)
            t0 = time.time()
            try:
                out[team] = build_session_reference([sub[k].raw for k in ks], cfg)
            except (ValueError, RuntimeError) as ex:   # recorded for P6 (review cycle 1)
                rec.update(length_screened_m=np.nan, rebuilt=True,
                           build_error=f"{type(ex).__name__}: {ex}")
                recs.append(rec)
                continue
            rec.update(length_screened_m=out[team][0].length, rebuilt=True, build_error="")
            log(f"  screened fold {team}: excluded {len(excl)}, L {folds[team][0].length:.1f}"
                f" -> {out[team][0].length:.1f} m ({time.time() - t0:.0f} s)")
        recs.append(rec)
    return out, pd.DataFrame(recs)


def score(P, folds, keys, methods, label):
    rows = []
    with use_banded():
        for key in keys:
            team = P["team_of"][key]
            ref, lines = folds[team]
            lr = P["lab_i"].loc[key]
            lrec = type("L", (), dict(driver=key[0], lap_number=key[1], t_s1=lr.t_s1,
                                      t_s2=lr.t_s2))
            rr, _ = score_lap(P["ptels"][key], lrec, ref, lines, P["cfg"], methods=methods,
                              secondary=False, canary=False)
            for x in rr:
                x.update(team=team, method=x["method"] + label)
            rows += rr
    return rows


def score_lo(P, tels_lo, keys):
    rows = []
    with use_banded():
        for key in keys:
            team = P["team_of"][key]
            ref, lines = P["folds"][team]
            lr = P["lab_i"].loc[key]
            if key not in tels_lo:
                for m in ("K0-LO", "D-LO"):
                    rows.append(dict(driver=key[0], lap_number=key[1], mask="sf", method=m,
                                     team=team, fail="no line-only lap in the cohort"))
                continue
            res = predict_crossings(tels_lo[key].raw, ref, lines, P["cfg"])
            for src, m in (("K0", "K0-LO"), ("D", "D-LO")):
                v = res[src]
                r = dict(driver=key[0], lap_number=key[1], mask="sf", method=m, team=team)
                if isinstance(v, str):
                    r["fail"] = v
                else:
                    r.update(e_s1=1e3 * (v[0] - lr.t_s1), e_s2=1e3 * (v[1] - lr.t_s2),
                             e_dur=1e3 * ((v[1] - v[0]) - (lr.t_s2 - lr.t_s1)), fail="")
                rows.append(r)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("year", type=int)
    ap.add_argument("event")
    ap.add_argument("--session", default="Q")
    ap.add_argument("--online", action="store_true")
    ap.add_argument("--out-root", default=None,
                    help="dry runs on development sessions (default: the prospective folder)")
    a = ap.parse_args()
    t0 = time.time()
    m06_session.build_folds = build_folds_recording          # amendment A1 (records only)
    guess = (Path(a.out_root) if a.out_root else OUT_ROOT) / \
        f"{a.year}_{a.event.replace(' ', '_')}_{a.session}"
    moved = quarantine_unverified(guess)
    if moved:
        print(f"quarantined fold cache without a completion record: {moved}")
    P = prepare(a.year, a.event, a.session, online=a.online,
                out_root=Path(a.out_root) if a.out_root else OUT_ROOT)
    out, log = P["out"], P["log"]
    # Review cycle 1, finding 12: diagnostic (unchecked) folds never stay in the validated
    # fold cache, and the failure marker belongs to this preparation only. A cached load means
    # the frozen builder validated the folds in an earlier run.
    marker = out / "fold_failure.json"
    if FOLD_STATUS.get("error"):
        P["fpath"].replace(P["fpath"].with_suffix(".unchecked.pkl"))
        marker.write_text(json.dumps(dict(error=FOLD_STATUS["error"],
                                          fold_cache=P["fpath"].name), indent=1))
    elif marker.exists():
        marker.unlink()
    fold_error = FOLD_STATUS.get("error", "")
    (out / "gates.json").write_text(json.dumps(P["gates"], indent=1))
    keys = [tuple(k) for k in P["co"][["driver", "lap_number"]].to_numpy()]
    keys = [(str(d), int(n)) for d, n in keys]
    def failed(methods, why):
        return [dict(driver=k[0], lap_number=k[1], mask="sf", method=m,
                     team=P["team_of"][k], fail=why) for k in keys for m in methods]

    if fold_error:
        rows = failed(("K0", "D"), "fold failure (FoldError, frozen M06 check)")
    else:
        rows = score(P, P["folds"], keys, ("K0", "D"), "")
    log(f"scored K0, D: {len(keys)} laps ({time.time() - t0:.0f} s)")
    lo = va.line_only_lap_boundaries(a.year, P["meta"]["event"], a.session, cache_dir=CACHE,
                                     offline=True)
    lo.to_csv(out / "line_only_boundaries.csv", index=False)
    _, tels_lo = branch(lo_table(P["s"].laps, lo), P["lab"])
    rows += (failed(("K0-LO", "D-LO"), "fold failure (FoldError, frozen M06 check)")
             if fold_error else score_lo(P, tels_lo, keys))
    log(f"scored K0-LO, D-LO ({time.time() - t0:.0f} s)")
    sfolds, frec = screened_folds(P, log)
    frec["published_m"] = np.nan
    frec.to_csv(out / "screened_folds.csv", index=False)
    changed = {t for t, r in zip(frec.team, frec.rebuilt) if r}
    bad_orig = fold_check(P["folds"])
    bad_scr = fold_check(sfolds) + sorted(set(P["folds"]) - set(sfolds))   # build failures
    (out / "fold_checks.json").write_text(json.dumps(dict(
        original_error=fold_error, original_outside_tol=bad_orig,
        screened_outside_tol=bad_scr), indent=1))
    if bad_scr:
        rows += failed(("K0-scr", "D-scr"), "fold failure after the screen (FoldError rule)")
    else:
        rows += score(P, sfolds, keys, ("K0", "D"), "-scr")
    log(f"scored screened folds ({len(changed)} rebuilt) ({time.time() - t0:.0f} s)")
    df = pd.DataFrame(rows)
    df.to_csv(out / "scores.csv", index=False)
    el = list(P["pool"])                 # eligible, cleaned calibration laps (the screen's domain)
    res = screen_laps([P["pool"][k].raw for k in el], ScreenConfig())
    pd.DataFrame([dict(driver=k[0], lap_number=k[1], team=P["team_of"].get(k), **r.__dict__)
                  for k, r in zip(el, res)]).to_csv(out / "position_survey.csv", index=False)
    (out / "m08_manifest.json").write_text(json.dumps(dict(
        session=P["tag"], meta=P["meta"], git=git_state(), environment=environment(),
        argv=sys.argv, cohort=len(keys), gates=P["gates"], runtime_s=round(time.time() - t0),
        screen_config=ScreenConfig().__dict__), indent=1, default=str))
    log(f"prospective {P['tag']} done ({time.time() - t0:.0f} s)")



if __name__ == "__main__":
    main()
