"""M08 R0 experiments: label-error counterfactuals through FastF1 and the full M06 pipeline.

For one development session and each mode in --modes (apex.integrity.timing.MODES):
  1. the raw TimingData stream is rewritten (per-lap random errors, receipt times fixed for
     the label-error modes) and FastF1 re-derives the laps with its own parser;
  2. each lap is paired with the error actually applied to it (pair_laps);
  3. boundaries, flags, labels and cohorts are compared lap by lap (standard vs counterfactual);
  4. predictions are made for every lap in both cohorts under three conditions:
       std        standard target lap, standard LOTO folds          (M06 cached folds)
       cf_target  counterfactual target lap, STANDARD folds        (target-lap pathway only)
       cf_full    counterfactual target lap, counterfactual folds  (folds rebuilt: full pathway)
     for K0, D (start/finish only), D-all (positive control: S1/S2 anchors included),
     D-leak (positive control: deliberately leaky end anchor, Time + (S2T - median S2T)),
     and the label-free pathway: K0-LO and D-LO, whose boundaries come from FastF1's parser
     on the stream WITHOUT S1/S2 messages (line-only), derived separately for each condition.

Development sessions only (the guard runs before any data request). Writes
outputs/generated/m08/r0/<tag>/<mode>/ (git-ignored scratch).

Run:  python scripts/m08_timing_counterfactual.py <year> "<event>" [--modes consistent,...]
      [--seed N] [--no-rebuild]
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from dataclasses import astuple
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m06_session import prepare  # noqa: E402  (M06 frozen session preparation, unchanged)
from m08_common import CACHE, GEN, ROOT, environment, git_state  # noqa: E402

from apex.alignment.banded import use_banded  # noqa: E402
from apex.alignment.types import TimingAnchors  # noqa: E402
from apex.integrity import timing as it  # noqa: E402
from apex.validation import fastf1_adapter as va  # noqa: E402
from apex.validation.harness import build_cohort, build_folds, calibration_pool  # noqa: E402
from apex.validation.heldout import with_anchors  # noqa: E402

M06_SESS = ROOT / "outputs" / "generated" / "m06" / "sessions_v2"
LAP_FIELDS = ("LapStartTime", "Time", "Sector1SessionTime", "Sector2SessionTime",
              "Sector1Time", "Sector2Time", "Sector3Time", "LapTime")
FLAG_FIELDS = ("IsAccurate", "Deleted", "TrackStatus", "PitInTime", "PitOutTime")


def _sec(x):
    return np.nan if pd.isna(x) else float(pd.Timedelta(x).total_seconds())


def lap_table(laps) -> pd.DataFrame:
    d = dict(driver=laps["Driver"].astype(str).to_numpy(),
             lap_number=laps["LapNumber"].astype(int).to_numpy())
    for c in LAP_FIELDS:
        d[c] = [_sec(x) for x in laps[c]]
    for c in FLAG_FIELDS:
        d[c] = [str(x) if c in ("TrackStatus",) else (None if pd.isna(x) else
                (_sec(x) if "Time" in c else bool(x))) for x in laps[c]]
    return pd.DataFrame(d)


def stream_of(year, event, session):
    """The raw TimingData stream from FastF1's HTTP cache (adapter function)."""
    import fastf1
    import fastf1._api as api

    fastf1.Cache.configure(cache_dir=str(CACHE))
    fastf1.Cache.offline_mode(True)
    s = fastf1.get_session(year, event, session)
    return api.fetch_page(s.api_path, "timing_data")


def lo_table(base_laps, lo: pd.DataFrame):
    """base_laps with LapStartTime/Time replaced by line-only boundaries (NaT if absent)."""
    t = base_laps.copy()
    mm = lo.set_index(["driver", "lap_number"])
    idx = list(zip(t["Driver"].astype(str), t["LapNumber"].astype(int)))
    for col, src in (("LapStartTime", "lap_start_lo"), ("Time", "time_lo")):
        v = np.array([mm.loc[k, src] if k in mm.index else np.nan for k in idx], float)
        t[col] = pd.to_timedelta(v, unit="s")
    return t


def line_only(year, event, session, transform):
    laps = va.derived_laps(year, event, session, cache_dir=CACHE, offline=True,
                           transform=lambda r: va.strip_interior_sector_messages(transform(r)),
                           messages=False, telemetry=False)
    return pd.DataFrame(dict(driver=laps["Driver"].astype(str).to_numpy(),
                             lap_number=laps["LapNumber"].astype(int).to_numpy(),
                             lap_start_lo=[_sec(x) for x in laps["LapStartTime"]],
                             time_lo=[_sec(x) for x in laps["Time"]],
                             lap_time_lo=[_sec(x) for x in laps["LapTime"]]))


def branch(laps_table, lab):
    pred, notes = va.predictive_laps(va.mask_interior(laps_table))
    return build_cohort(lab, pred, notes)


def leaky(raw, s2t, med):
    """D-leak positive control: the end anchor carries the label (Time + S2T - median)."""
    a = raw.anchors
    return with_anchors(raw, TimingAnchors(a.t_start, np.nan, np.nan, a.t_end + (s2t - med)))


def predict_all(keys, conds, cfg, log):
    """conds: name -> dict(tels, tels_lo, folds, lab_i, s2t). Rows per lap x method x cond."""
    rows = []
    # D-leak recentres on the STANDARD median in every condition (review cycle 1, finding 5:
    # a per-condition median would move with the errors and cancel part of the leak)
    med = float(np.nanmedian([conds["std"]["s2t"].get(k, np.nan) for k in keys]))
    with use_banded():
        for name, c in conds.items():
            t0 = time.time()
            for k in keys:
                ref, lines = c["folds"][c["team_of"][k]]
                lr = c["lab_i"].loc[k]
                lab = (lr.t_s1, lr.t_s2)
                res = it.predict_crossings(c["tels"][k].raw, ref, lines, cfg, all_anchors=lab)
                res_leak = it.predict_crossings(leaky(c["tels"][k].raw, c["s2t"].get(k, np.nan),
                                                      med), ref, lines, cfg)
                res["D-leak"] = res_leak["D"]
                if k in c["tels_lo"]:
                    rlo = it.predict_crossings(c["tels_lo"][k].raw, ref, lines, cfg)
                    res["K0-LO"], res["D-LO"] = rlo["K0"], rlo["D"]
                else:
                    res["K0-LO"] = res["D-LO"] = "no line-only lap"
                for m, v in res.items():
                    r = dict(driver=k[0], lap_number=k[1], team=c["team_of"][k], cond=name,
                             method=m, label_t1=lab[0], label_t2=lab[1],
                             label_dur=lab[1] - lab[0])
                    if isinstance(v, str):
                        r.update(fail=v)
                    else:
                        r.update(h1=v[0], h2=v[1], dur=v[1] - v[0], fail="")
                    rows.append(r)
            log(f"    predicted {name}: {len(keys)} laps ({time.time() - t0:.0f} s)")
    return pd.DataFrame(rows)


def run_mode(P, mode, seed, rebuild, out, log, year, event, session):
    t0 = time.time()
    out.mkdir(parents=True, exist_ok=True)
    stream = stream_of(year, event, session)
    pairs = it.sector_pairs(stream)
    errors = it.draw_errors(pairs, seed)

    def transform(r):
        return it.counterfactual_stream(r, mode, errors)

    paired = it.pair_laps(pairs, P["s"].laps, errors)
    paired.to_csv(out / "pairs.csv", index=False)
    cf_laps = va.derived_laps(year, event, session, cache_dir=CACHE, offline=True,
                              transform=transform, messages=True, telemetry=True)
    log(f"  [{mode}] re-derived {len(cf_laps)} laps; pairs {len(pairs)}, paired "
        f"{int((paired.pair_status == 'paired').sum())} ({time.time() - t0:.0f} s)")
    # lap-by-lap comparison (index, boundaries, flags, labels, cohorts)
    std_t, cf_t = lap_table(P["s"].laps), lap_table(cf_laps)
    cmp = std_t.merge(cf_t, on=["driver", "lap_number"], how="outer",
                      suffixes=("_std", "_cf"), indicator=True)
    lab_cf = va.labels(cf_laps)
    coh_cf, tel_cf = branch(cf_laps, lab_cf)
    lab_std = P["lab"]
    cmp = cmp.merge(lab_std[["driver", "lap_number", "label_duration", "label_available"]],
                    on=["driver", "lap_number"], how="left").merge(
        lab_cf[["driver", "lap_number", "label_duration", "label_available"]].rename(
            columns={"label_duration": "label_duration_cf",
                     "label_available": "label_available_cf"}),
        on=["driver", "lap_number"], how="left")
    cstd = P["cohort"][["driver", "lap_number", "cohort"]]
    ccf = coh_cf[["driver", "lap_number", "cohort"]].rename(columns={"cohort": "cohort_cf"})
    cmp = cmp.merge(cstd, on=["driver", "lap_number"], how="left").merge(
        ccf, on=["driver", "lap_number"], how="left")
    cmp = cmp.merge(paired[paired.pair_status == "paired"][["driver", "lap_number", "e_s"]],
                    on=["driver", "lap_number"], how="left")
    cmp.to_csv(out / "laps.csv", index=False)
    # line-only boundaries for each condition
    lo_std = line_only(year, event, session, lambda r: r)
    lo_cf = line_only(year, event, session, transform)
    lo_eq = lo_std.merge(lo_cf, on=["driver", "lap_number"], suffixes=("", "_cf"), how="outer",
                         indicator=True)
    lo_same = bool((lo_eq._merge == "both").all() and np.array_equal(
        lo_eq[["lap_start_lo", "time_lo", "lap_time_lo"]].to_numpy(float),
        lo_eq[["lap_start_lo_cf", "time_lo_cf", "lap_time_lo_cf"]].to_numpy(float),
        equal_nan=True))
    _, tel_lo_std = branch(lo_table(P["s"].laps, lo_std), lab_std)
    _, tel_lo_cf = branch(lo_table(cf_laps, lo_cf), lab_cf)
    # folds
    team_of = P["team_of"]
    folds_cf, fold_error, pool_cf_n = P["folds"], "", len(P["pool"])
    pool_turnover = dict(only_std=0, only_cf=0, anchors_changed=0)
    if rebuild:
        calib_cf, _ = va.calibration_laps(cf_laps)
        pool_cf = calibration_pool(calib_cf)
        pool_cf_n = len(pool_cf)
        both = set(P["pool"]) & set(pool_cf)
        pool_turnover = dict(
            only_std=len(set(P["pool"]) - set(pool_cf)), only_cf=len(set(pool_cf) - set(P["pool"])),
            anchors_changed=sum(1 for k in both if not np.array_equal(
                np.array(astuple(P["pool"][k].raw.anchors)),
                np.array(astuple(pool_cf[k].raw.anchors)), equal_nan=True)))
        log(f"  [{mode}] calibration pool: standard {len(P['pool'])}, counterfactual "
            f"{pool_cf_n}")
        t1 = time.time()
        try:
            folds_cf = build_folds(pool_cf, {**team_of, **{k: v.meta["team"] for k, v in
                                                         calib_cf.items()}},
                                   P["co"].team.unique(), P["cfg"], log=log)
            log(f"  [{mode}] counterfactual folds rebuilt ({time.time() - t1:.0f} s)")
        except (ValueError, RuntimeError) as ex:     # a collapsed pool is a RESULT, recorded
            folds_cf, fold_error = None, f"{type(ex).__name__}: {ex}"
            log(f"  [{mode}] counterfactual folds NOT buildable: {fold_error}")
    fold_shift = {} if folds_cf is None else {
        t: dict(dL=folds_cf[t][0].length - P["folds"][t][0].length,
                ds1=folds_cf[t][1].s1 - P["folds"][t][1].s1,
                ds2=folds_cf[t][1].s2 - P["folds"][t][1].s2) for t in P["folds"]}
    # evaluated laps: the SCORED cohort (label available and predictive-eligible) in both
    # derivations (review cycle 1, finding 3), not every predictive-eligible lap
    co_std = {(r.driver, int(r.lap_number)) for r in P["cohort"].itertuples() if r.cohort}
    co_cf = {(r.driver, int(r.lap_number)) for r in coh_cf.itertuples() if r.cohort}
    keys = sorted(co_std & co_cf & set(P["ptels"]) & set(tel_cf))
    s2_std = dict(zip(zip(std_t.driver, std_t.lap_number), std_t.Sector2Time))
    s2_cf = dict(zip(zip(cf_t.driver, cf_t.lap_number), cf_t.Sector2Time))
    lab_cf_i = lab_cf.set_index(["driver", "lap_number"])
    conds = dict(
        std=dict(tels=P["ptels"], tels_lo=tel_lo_std, folds=P["folds"], lab_i=P["lab_i"],
                 s2t=s2_std, team_of=team_of),
        cf_target=dict(tels=tel_cf, tels_lo=tel_lo_cf, folds=P["folds"], lab_i=lab_cf_i,
                       s2t=s2_cf, team_of=team_of))
    if folds_cf is not None:
        conds["cf_full"] = dict(tels=tel_cf, tels_lo=tel_lo_cf, folds=folds_cf, lab_i=lab_cf_i,
                                s2t=s2_cf, team_of=team_of)
        if rebuild:     # calibration pathway only: standard target lap, counterfactual folds
            conds["cf_calib"] = dict(tels=P["ptels"], tels_lo=tel_lo_std, folds=folds_cf,
                                     lab_i=P["lab_i"], s2t=s2_std, team_of=team_of)
    pred = predict_all(keys, conds, P["cfg"], log)
    pred.to_csv(out / "predictions.csv", index=False)
    common = set(P["ptels"]) & set(tel_cf)
    raw_same = sum(1 for k in common if all(
        np.array_equal(getattr(P["ptels"][k].raw, f), getattr(tel_cf[k].raw, f))
        for f in ("car_t", "speed_ms", "pos_t", "x", "y", "z")) and np.array_equal(
        np.array(astuple(P["ptels"][k].raw.anchors)), np.array(astuple(tel_cf[k].raw.anchors)),
        equal_nan=True))
    key_sets_equal = set(P["ptels"]) == set(tel_cf)
    info = dict(mode=mode, seed=seed, pairs=len(pairs),
                pair_status=paired.pair_status.value_counts().to_dict(),
                laps_std=int(len(std_t)), laps_cf=int(len(cf_t)),
                laps_only_std=int((cmp._merge == "left_only").sum()),
                laps_only_cf=int((cmp._merge == "right_only").sum()),
                cohort_std=int(P["cohort"].cohort.sum()), cohort_cf=int(coh_cf.cohort.sum()),
                evaluated=len(keys), predictive_keys_std=len(P["ptels"]),
                predictive_keys_cf=len(tel_cf), predictive_key_sets_equal=key_sets_equal,
                predictive_keys_common=len(common), raw_inputs_identical_laps=raw_same,
                calibration_pool_turnover=pool_turnover,
                line_only_boundaries_identical=lo_same, folds_rebuilt=bool(rebuild),
                calibration_pool_std=len(P["pool"]), calibration_pool_cf=pool_cf_n,
                fold_error=fold_error, fold_shift=fold_shift,
                runtime_s=round(time.time() - t0, 1))
    (out / "info.json").write_text(json.dumps(info, indent=1, default=str))
    log(f"  [{mode}] done: evaluated {len(keys)}, raw-identical {raw_same}, line-only "
        f"identical {lo_same} ({time.time() - t0:.0f} s)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("year", type=int)
    ap.add_argument("event")
    ap.add_argument("--session", default="Q")
    ap.add_argument("--modes", default="identity,consistent")
    ap.add_argument("--seed", type=int, default=20261130)
    ap.add_argument("--no-rebuild", action="store_true")
    ap.add_argument("--std-root", default=None,
                    help="folder holding this session's standard M06 preparation and folds "
                         "(prospective sessions: outputs/generated/m08/prospective)")
    a = ap.parse_args()
    tagname = f"{a.year}_{a.event.replace(' ', '_')}_{a.session}"
    root = GEN / "r0" / tagname
    std_root = Path(a.std_root) if a.std_root else GEN / "r0" / "std"
    (std_root / tagname).mkdir(parents=True, exist_ok=True)
    for f in (M06_SESS / tagname).glob("folds_*.pkl"):      # reuse M06's cached folds
        dst = std_root / tagname / f.name
        if not dst.exists():
            shutil.copy2(f, dst)
    P = prepare(a.year, a.event, a.session, out_root=std_root)
    log = P["log"]
    root.mkdir(parents=True, exist_ok=True)
    (root / "manifest.json").write_text(json.dumps(dict(
        session=tagname, git=git_state(), environment=environment(), seed=a.seed,
        modes=a.modes, errors_ms=list(it.ERRORS_MS), argv=sys.argv), indent=1))
    for mode in a.modes.split(","):
        run_mode(P, mode, a.seed, not a.no_rebuild and mode != "identity", root / mode, log,
                 a.year, P["meta"]["event"], a.session)


if __name__ == "__main__":
    main()
