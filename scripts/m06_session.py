"""M06 per-session scoring run (proposal §6.1 scoring contract; development sessions only).

For one session:
  1. guarded load (development purpose; reserved circuits refused);
  2. label branch from pristine fields; predictive branch from the interior-masked table;
     calibration branch (full anchors) for the fold references;
  3. cohort = label availability AND predictive eligibility (fixed before any method runs);
  4. LOTO folds from cleaned calibration laps (build_session_reference defaults, frozen D cfg);
  5. per cohort lap: primary mask (start/finish only) for all methods, secondary single-line
     masks, anchor canary (score_lap); open fits through the banded solver (equivalence
     tested in tests/alignment/test_banded.py and re-checked here on --check-banded laps);
  6. optional: cross-fold C point errors (M1 comparator, H4) and the R-perturb test.

Outputs: outputs/generated/m06/sessions/<tag>/  (git-ignored scratch; reviewed summaries are
copied into docs/research/m06/results/).

Run:  python scripts/m06_session.py <year> "<event>" <Q|SQ> [--online] [--cross] [--perturb]
                                   [--check-banded N]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pickle
import platform
import subprocess
import time
from dataclasses import astuple, replace
from pathlib import Path

import numpy as np
import pandas as pd

from apex.alignment.banded import use_banded
from apex.validation import fastf1_adapter as va
from apex.validation.harness import (
    build_cohort,
    build_folds,
    calibration_pool,
    frozen_d_config,
    score_lap,
)
from apex.validation.heldout import (
    CrossingError,
    anchor_list,
    c_trajectory,
    candidates_from_c,
    crossings,
    e_variant,
    masked_anchors,
)

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "cache"


def git_state():
    def run(*a):
        return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout
    return dict(commit=run("rev-parse", "HEAD").strip(), branch=run("branch", "--show-current")
                .strip(), dirty_files=len(run("status", "--porcelain").splitlines()))


def prepare(year: int, event: str, session: str, *, online: bool = False,
            out_root: Path | None = None):
    """Guarded load, three branches, cohort, quality gates and LOTO folds (fold cache keyed
    by calibration content). Shared by the scoring run and the follow-up experiments."""
    t0 = time.time()
    cfg = frozen_d_config()
    s, meta = va.load_session_guarded(year, event, session, purpose="development",
                                      cache_dir=CACHE, offline=not online)
    tag = f"{year}_{meta['event'].replace(' ', '_')}_{session}"
    out = (out_root or ROOT / "outputs" / "generated" / "m06" / "sessions") / tag
    out.mkdir(parents=True, exist_ok=True)

    def log(msg):
        print(msg, flush=True)
        with open(out / "run.log", "a", encoding="utf-8") as fh:
            fh.write(msg + "\n")

    log(f"== {tag}  ({meta['location']})  role={meta['role']}")
    lab = va.labels(s.laps)                                   # LABEL branch (pristine)
    ctx = va.lap_context(s)
    pred, pnotes = va.predictive_laps(va.mask_interior(s.laps))   # PREDICTIVE branch
    calib, _ = va.calibration_laps(s.laps)                     # CALIBRATION branch
    cohort, ptels = build_cohort(lab, pred, pnotes)
    cohort = cohort.merge(ctx[["driver", "lap_number", "part", "compound", "lap_time"]],
                          on=["driver", "lap_number"], how="left")
    team_of = {k: t.meta["team"] for k, t in {**calib, **pred}.items()}
    cohort["team"] = [team_of.get((r.driver, r.lap_number)) for r in cohort.itertuples()]
    cohort.to_csv(out / "cohort.csv", index=False)
    pool = calibration_pool(calib)
    co = cohort[cohort.cohort]
    log(f"laps {len(cohort)}; label-available {int(cohort.label_available.sum())}; "
        f"predictive-eligible {int(cohort.pred_eligible.sum())}; cohort {len(co)} "
        f"({co.driver.nunique()} drivers, {co.team.nunique()} teams); calibration pool "
        f"{len(pool)}")

    # F1 section 5 quality gates and the wet rule (recorded for every session, never tuned)
    timed = s.laps[s.laps["LapTime"].notna()]
    wet = float(timed["Compound"].astype(str).str.upper().isin(["INTERMEDIATE", "WET"]).mean())
    has12 = float((timed["Sector1SessionTime"].notna() & timed["Sector2SessionTime"].notna())
                  .mean())
    cad = float(np.median([np.median(np.diff(t.raw.pos_t)) for t in ptels.values()]))         if ptels else float("nan")
    gates = dict(cohort_laps=int(len(co)), cohort_teams=int(co.team.nunique()),
                 interior_times_frac=has12, median_pos_cadence_s=cad, wet_frac=wet,
                 removed_samples_total=int(cohort.removed_samples.fillna(0).sum()))
    gates["passed"] = bool(len(co) >= 40 and co.team.nunique() >= 8 and has12 >= 0.9
                           and cad <= 0.35 and wet < 0.2)
    log(f"quality gates: {gates}")
    # fold-cache identity: calibration telemetry content, team assignment, cleaning, config
    hsh = hashlib.sha256(repr(cfg).encode() + b"clean=M05-D1"
                         + repr(sorted(co.team.unique())).encode())
    for k in pool:                                  # insertion order (reference seed lap)
        r = pool[k].raw
        hsh.update(repr((k, team_of[k], astuple(r.anchors))).encode())
        for f in ("car_t", "speed_ms", "pos_t", "x", "y"):
            hsh.update(np.ascontiguousarray(getattr(r, f)).tobytes())
    pool_id = hsh.hexdigest()[:12]
    fpath = out / f"folds_{pool_id}.pkl"
    if fpath.exists():
        folds = pickle.loads(fpath.read_bytes())
    else:
        folds = build_folds(pool, team_of, co.team.unique(), cfg, log=log)
        fpath.write_bytes(pickle.dumps(folds))
    lab_i = lab.set_index(["driver", "lap_number"])
    return dict(t0=t0, cfg=cfg, s=s, meta=meta, tag=tag, out=out, log=log, lab=lab, ctx=ctx,
                pred=pred, pnotes=pnotes, calib=calib, cohort=cohort, ptels=ptels,
                team_of=team_of, pool=pool, co=co, gates=gates, folds=folds, fpath=fpath,
                lab_i=lab_i)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("year", type=int)
    ap.add_argument("event")
    ap.add_argument("session")
    ap.add_argument("--online", action="store_true")
    ap.add_argument("--cross", action="store_true")
    ap.add_argument("--perturb", action="store_true")
    ap.add_argument("--check-banded", type=int, default=0)
    ap.add_argument("--no-secondary", action="store_true")
    ap.add_argument("--offset-test", action="store_true")
    ap.add_argument("--boundary-test", action="store_true")
    ap.add_argument("--out-root", default=None,
                    help="alternative output root (default outputs/generated/m06/sessions)")
    a = ap.parse_args()

    P = prepare(a.year, a.event, a.session, online=a.online,
                out_root=Path(a.out_root) if a.out_root else None)
    (t0, cfg, s, meta, tag, out, log, lab, cohort, ptels, team_of, co, gates, folds, fpath,
     lab_i) = (P[k] for k in ("t0", "cfg", "s", "meta", "tag", "out", "log", "lab",
                              "cohort", "ptels", "team_of", "co", "gates", "folds",
                              "fpath", "lab_i"))

    rows, ests = [], []
    with use_banded():
        for team in sorted(co.team.unique()):
            ref, lines = folds[team]
            t1 = time.time()
            for r in co[co.team == team].itertuples():
                key = (r.driver, r.lap_number)
                lr = lab_i.loc[key]
                lrec = type("L", (), dict(driver=key[0], lap_number=key[1], t_s1=lr.t_s1,
                                          t_s2=lr.t_s2))
                rr, est = score_lap(ptels[key], lrec, ref, lines, cfg,
                                    secondary=not a.no_secondary)
                for x in rr:
                    x["team"] = team
                est.update(team=team, fold_L=ref.length, fold_s1=lines.s1, fold_s2=lines.s2)
                rows += rr
                ests.append(est)
            log(f"  scored {team}: {int((co.team == team).sum())} laps "
                f"({time.time() - t1:.0f} s)")
    pd.DataFrame(rows).to_csv(out / "scores.csv", index=False)
    pd.DataFrame(ests).to_csv(out / "estimates.csv", index=False)

    checks = {}
    if a.check_banded:
        # banded vs dense on real laps: SF durations of C and D must agree to < 1e-3 ms
        rng = np.random.default_rng(20261126)
        keys = [tuple(k) for k in co[["driver", "lap_number"]].to_numpy()]
        pick = [keys[i] for i in rng.choice(len(keys), min(a.check_banded, len(keys)),
                                            replace=False)]
        diffs, ddur = [], []
        for key in pick:
            ref, lines = folds[team_of[key]]
            raw = ptels[key].raw
            anc = anchor_list(masked_anchors(raw.anchors.t_start, raw.anchors.t_end, np.nan,
                                             np.nan, "sf"), lines)
            tc, sc = c_trajectory(raw, ref, cfg)
            cd = candidates_from_c(tc, sc, anc, cfg)[0]
            with use_banded():
                tb, sb = c_trajectory(raw, ref, cfg)
                cb = candidates_from_c(tb, sb, anc, cfg)[0]
            diffs.append(float(np.max(np.abs(sc - sb))))
            def dur(c, m):
                try:
                    h = crossings(*c[m], lines)
                    return h[1] - h[0]
                except (KeyError, CrossingError):    # not built, or R-cross failure
                    return None

            for m in ("K0", "D"):
                d_d, d_b = dur(cd, m), dur(cb, m)
                if (d_d is None) != (d_b is None):  # a solver-dependent failure is a mismatch
                    ddur.append(float("inf"))
                elif d_d is not None:               # both failed: nothing to compare
                    ddur.append(1e3 * abs(d_d - d_b))
        checks["banded_max_station_diff_m"] = max(diffs)
        checks["banded_max_duration_diff_ms_C_D"] = max(ddur)
        checks["banded_laps_checked"] = len(pick)
        log(f"banded check: max |station diff| {max(diffs):.2e} m, max |C/D duration diff| "
            f"{max(ddur):.2e} ms over {len(pick)} laps")

    if a.cross:
        # C point errors of EVERY cohort lap under EVERY fold (M1 comparator; H4)
        crows = []
        with use_banded():
            for team in sorted(co.team.unique()):
                ref, lines = folds[team]
                for r in co.itertuples():
                    key = (r.driver, r.lap_number)
                    lr = lab_i.loc[key]
                    try:
                        tc, sc = c_trajectory(ptels[key].raw, ref, cfg)
                        h1, h2 = crossings(tc, sc, lines)          # full R-cross window
                        e1, e2 = h1 - lr.t_s1, h2 - lr.t_s2
                        crows.append(dict(fold=team, driver=key[0], lap_number=key[1],
                                          team=r.team, e_s1=1e3 * e1, e_s2=1e3 * e2))
                    except Exception as e:  # noqa: BLE001
                        crows.append(dict(fold=team, driver=key[0], lap_number=key[1],
                                          team=r.team, fail=type(e).__name__))
        pd.DataFrame(crows).to_csv(out / "crossfold_c.csv", index=False)
        log(f"cross-fold C table: {len(crows)} rows")

    if a.perturb:
        # R-perturb: predictive branch rebuilt from RANDOM interior fields must be identical
        pred2, pnotes2 = va.predictive_laps(va.mask_interior(
            s.laps, rng=np.random.default_rng(20261126)))
        cohort2, ptels2 = build_cohort(lab, pred2, pnotes2)
        same_cohort = bool((cohort2.pred_eligible.to_numpy()
                            == cohort.pred_eligible.to_numpy()).all()
                           and (cohort2.cohort.to_numpy() == cohort.cohort.to_numpy()).all())
        same_raw = all(
            all(np.array_equal(getattr(ptels[k].raw, f), getattr(ptels2[k].raw, f),
                               equal_nan=True) for f in ("car_t", "speed_ms", "pos_t", "x", "y"))
            and np.array_equal(np.array(astuple(ptels[k].raw.anchors)),
                               np.array(astuple(ptels2[k].raw.anchors)), equal_nan=True)
            for k in ptels) and set(ptels) == set(ptels2)
        rng = np.random.default_rng(7)
        keys = [tuple(k) for k in co[["driver", "lap_number"]].to_numpy()]
        sub = [keys[i] for i in rng.choice(len(keys), min(15, len(keys)), replace=False)]
        same_traj = True
        with use_banded():
            for key in sub:
                ref, lines = folds[team_of[key]]
                lr = lab_i.loc[key]
                lrec = type("L", (), dict(driver=key[0], lap_number=key[1], t_s1=lr.t_s1,
                                          t_s2=lr.t_s2))
                r1, e1 = score_lap(ptels[key], lrec, ref, lines, cfg, secondary=False,
                                   canary=False)
                r2, e2 = score_lap(ptels2[key], lrec, ref, lines, cfg, secondary=False,
                                   canary=False)
                c1 = c_trajectory(ptels[key].raw, ref, cfg)
                c2 = c_trajectory(ptels2[key].raw, ref, cfg)
                same_traj &= (pd.DataFrame(r1).equals(pd.DataFrame(r2))
                              and pd.Series(e1).equals(pd.Series(e2))
                              and all(np.array_equal(x, y) for x, y in zip(c1, c2)))
        checks.update(perturb_same_cohort=same_cohort, perturb_same_raw=same_raw,
                      perturb_same_scores=bool(same_traj), perturb_laps_scored=len(sub))
        log(f"R-perturb: cohort {same_cohort}, raw {same_raw}, scores {same_traj}")

    if a.offset_test:
        # Codex cycle-1 finding 1: FastF1 sets the lap start/finish session times from the
        # earliest-received of the lap's S1/S2/S3 messages plus exact sector durations, so the
        # start/finish clock offset of a lap depends on interior message latency. The label
        # (S2T) is not recoverable from start and finish, but a common clock offset of both
        # anchors could move each method's prediction. Quantify: shift BOTH anchors by delta.
        orows = []
        rng = np.random.default_rng(11)
        keys = [tuple(k) for k in co[["driver", "lap_number"]].to_numpy()]
        epath_keys = set(keys[i] for i in rng.choice(len(keys), min(30, len(keys)),
                                                     replace=False))
        with use_banded():
            for key in keys:
                ref, lines = folds[team_of[key]]
                raw = ptels[key].raw
                base = {}
                for dlt in (0.0, -0.05, -0.02, 0.02, 0.05):
                    a0 = raw.anchors
                    anc_t = masked_anchors(a0.t_start + dlt, a0.t_end + dlt, np.nan, np.nan,
                                           "sf")
                    rr = replace(raw, anchors=anc_t)
                    try:
                        tc, sc = c_trajectory(rr, ref, cfg)
                        cand = candidates_from_c(tc, sc, anchor_list(anc_t, lines), cfg)[0]
                        tr = {m: cand[m] for m in ("K0", "K1b", "K1c", "D")}
                        if key in epath_keys and abs(dlt) in (0.0, 0.02):
                            tr["E-path"] = e_variant(rr, ref, lines, cfg, "E-path")
                        for m, tt in tr.items():
                            h = crossings(*tt, lines)
                            dur = 1e3 * (h[1] - h[0])
                            if dlt == 0.0:
                                base[m] = dur
                            else:
                                orows.append(dict(driver=key[0], lap_number=key[1], method=m,
                                                  delta_ms=1e3 * dlt,
                                                  dur_change_ms=dur - base[m]))
                    except Exception as ex:  # noqa: BLE001
                        orows.append(dict(driver=key[0], lap_number=key[1], delta_ms=1e3 * dlt,
                                          fail=type(ex).__name__))
        off = pd.DataFrame(orows)
        off.to_csv(out / "offset_test.csv", index=False)
        summ = (off.dropna(subset=["dur_change_ms"]).groupby(["method", "delta_ms"])
                .dur_change_ms.apply(lambda x: float(np.sqrt(np.mean(x * x)))).round(3))
        checks["offset_test_rms_duration_change_ms"] = {f"{m}|{d:+.0f}": v for (m, d), v
                                                       in summ.items()}
        log(f"offset test (RMS duration change, ms): {summ.to_dict()}")

    if a.boundary_test:
        # Codex cycle-2 finding 12: end-to-end boundary perturbation BEFORE FastF1 slicing.
        # LapStartTime and Time of every lap are shifted by delta in the masked table; the
        # predictive branch (slicing, padding, zero rows, eligibility, cleaning, seed, anchors)
        # is rebuilt; folds are held fixed; K0/K1b/D start/finish-only durations are rescored.
        brows, bco = [], {}
        base_keys = set(map(tuple, co[["driver", "lap_number"]].to_numpy()))
        for dlt in (-0.02, 0.02):
            mt = va.mask_interior(s.laps)
            for col in ("LapStartTime", "Time"):
                mt[col] = mt[col] + pd.to_timedelta(dlt, unit="s")
            predb, nb = va.predictive_laps(mt)
            cohb, ptb = build_cohort(lab, predb, nb)
            kb = set(map(tuple, cohb[cohb.cohort][["driver", "lap_number"]].to_numpy()))
            bco[f"{dlt * 1e3:+.0f}"] = dict(cohort=len(kb), lost=len(base_keys - kb),
                                            gained=len(kb - base_keys))
            with use_banded():
                for key in sorted(base_keys & kb):
                    ref, lines = folds[team_of[key]]
                    lr = lab_i.loc[key]
                    for tag_, tel in (("base", ptels[key]), ("shifted", ptb[key])):
                        raw = tel.raw
                        anc = anchor_list(masked_anchors(raw.anchors.t_start, raw.anchors.t_end,
                                                         np.nan, np.nan, "sf"), lines)
                        try:
                            tc, sc = c_trajectory(raw, ref, cfg)
                            cand = candidates_from_c(tc, sc, anc, cfg)[0]
                            for m in ("K0", "K1b", "D"):
                                h = crossings(*cand[m], lines)
                                brows.append(dict(driver=key[0], lap_number=key[1],
                                                  delta_ms=dlt * 1e3, version=tag_, method=m,
                                                  e_dur=1e3 * ((h[1] - h[0])
                                                               - (lr.t_s2 - lr.t_s1))))
                        except Exception as ex:  # noqa: BLE001
                            brows.append(dict(driver=key[0], lap_number=key[1],
                                              delta_ms=dlt * 1e3, version=tag_,
                                              fail=type(ex).__name__))
        bt = pd.DataFrame(brows)
        bt.to_csv(out / "boundary_test.csv", index=False)
        ok = bt.dropna(subset=["e_dur"])
        pv = ok.pivot_table(index=["driver", "lap_number", "delta_ms", "method"],
                            columns="version", values="e_dur").dropna()
        ch = (pv["shifted"] - pv["base"]).groupby(level=["method", "delta_ms"]).apply(
            lambda x: float(np.sqrt(np.mean(x * x)))).round(3)
        rmsv = ok.groupby(["delta_ms", "version", "method"]).e_dur.apply(
            lambda x: float(np.sqrt(np.mean(x * x)))).round(2)
        checks["boundary_test"] = dict(
            cohort=bco, rms_duration_change_ms={f"{m}|{d:+.0f}": v for (m, d), v in ch.items()},
            rms_by_version={f"{d:+.0f}|{v}|{m}": x for (d, v, m), x in rmsv.items()})
        log(f"boundary test: cohort {bco}; RMS duration change {ch.to_dict()}")

    manifest = dict(
        tag=tag, meta=meta, git=git_state(), python=platform.python_version(),
        numpy=np.__version__, pandas=pd.__version__,
        config=repr(cfg), config_sha256=hashlib.sha256(repr(cfg).encode()).hexdigest(),
        configuration_id=f"{meta['location']}|{meta['event']}|{a.year}",
        fold_reference_defaults="build_session_reference(n_iter=2, step=2.5, lam=200)",
        cleaning="M05 amendment D1 (unreliable_samples + suspect fixed point)",
        banded_solver=True, masks=["sf", "s1w", "s2w", "all"], seeds=[20261126, 7],
        cohort=int(len(co)), folds_file=fpath.name, quality_gates=gates, checks=checks, runtime_s=round(time.time() - t0))
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1, default=str))
    log(f"done in {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
