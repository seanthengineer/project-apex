"""M08A target-lap position integrity: label-free diagnostics against an evaluation-only truth.

Population: EVERY eligible lap (M07 cleaning and eligibility, never preselected by any screen
outcome) of the 20 development sessions and of the six M08 prospective sessions, which are
now previously exposed development data. For each lap (apex.integrity.target):
  label-free diagnostics  anchor (start/finish, leave-one-out), kinematic drift, consensus
                          support, feed lag
  evaluation-only truth   position at the official S1 and S2 times against the other laps
                          (the car is physically on the line); never used to exclude a lap
  consequences            K0's published per-lap errors at S1 and S2 (M06 panel and M08
                          prospective scores), with the error the displacement predicts,
                          -along / v at each line

Writes outputs/generated/m08a/target/laps.csv (git-ignored); the analysis tables are written
by --analyse to docs/research/m08a/results/target_laps/ (not "target/", which .gitignore
excludes as a build folder).

Run:  python scripts/m08a_target_laps.py            (diagnostics, all sessions)
      python scripts/m08a_target_laps.py --analyse  (tables from laps.csv)
"""

from __future__ import annotations

import argparse
import json
import pickle
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m08_common import CACHE, DEVELOPMENT, ROOT, tag  # noqa: E402

from apex.integrity.target import (  # noqa: E402
    TargetConfig,
    event_displacement,
    target_lap_integrity,
    wilson_interval,
)

GEN = ROOT / "outputs" / "generated" / "m08a"
OUT = ROOT / "docs" / "research" / "m08a" / "results" / "target_laps"
PROSPECTIVE = ((2018, "United States Grand Prix"), (2025, "Qatar Grand Prix"),
               (2022, "Miami Grand Prix"), (2020, "Eifel Grand Prix"),
               (2022, "Emilia Romagna Grand Prix"), (2021, "Turkish Grand Prix"))
M06_SCORES = ROOT / "docs" / "research" / "m06" / "results" / "cross_circuit" / "sessions"
M08_SCORES = ROOT / "outputs" / "generated" / "m08" / "prospective"
M08A_SCORES = ROOT / "outputs" / "generated" / "m08a" / "prospective"


def load_store(year: int, event: str):
    """M07 lap store (cleaning and eligibility). M08 stores are reused read-only; prospective
    stores are built once into the M08A scratch area. The firewall runs inside open_session
    before any data request, and (review cycle 3, item 29) the protected-circuit check runs
    BEFORE any cached store is reused."""
    from apex.validation.catalogue import reserved_circuit
    if reserved_circuit(event):
        raise PermissionError(f"{year} {event}: protected circuit; no store is reused")
    p8 = ROOT / "outputs" / "generated" / "m08" / "stores" / f"{tag(year, event)}.pkl"
    if p8.exists():
        return pickle.loads(p8.read_bytes())
    p = GEN / "stores" / f"{tag(year, event)}.pkl"
    if p.exists():
        return pickle.loads(p.read_bytes())
    from apex.comparison import fastf1_adapter as f1
    from apex.comparison.laps import prepare_laps
    from apex.corners import fastf1_adapter as cfa
    s = f1.open_session(year, event, cache_dir=CACHE, offline=True)
    _, tels = cfa.all_lap_telemetry(s)
    store = prepare_laps(tels)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(pickle.dumps(store))
    return store


def k0_scores(year: int, event: str) -> pd.DataFrame:
    t = f"{tag(year, event)}_Q"
    p6 = M06_SCORES / t / "scores_sf.csv"
    p8 = M08_SCORES / t / "scores.csv"
    p8a = M08A_SCORES / t / "scores.csv"           # the staged runner (reserve)
    if p6.exists():
        s = pd.read_csv(p6, float_precision="round_trip")
        s = s[s.method == "K0"]
    elif p8.exists() or p8a.exists():
        s = pd.read_csv(p8 if p8.exists() else p8a, float_precision="round_trip")
        s = s[s.method.isin(["K0", "K0-scr"])]
    else:
        return pd.DataFrame()
    s = s[s["mask"] == "sf"] if "mask" in s else s
    if s.duplicated(["driver", "lap_number", "method"]).any():
        raise ValueError(f"{t}: duplicate (driver, lap, method) score keys")
    for c in ("e_s1", "e_s2", "e_dur"):            # an all-failure table has none of these
        if c not in s:
            s = s.assign(**{c: np.nan})
    w = s.pivot_table(index=["driver", "lap_number"], columns="method",
                      values=["e_s1", "e_s2", "e_dur"], aggfunc="first")
    w.columns = [f"{m}_{v}" for v, m in w.columns]
    return w.reset_index()


def session_rows(year: int, event: str, role: str, cfg: TargetConfig) -> pd.DataFrame:
    st = load_store(year, event)
    el = st.eligibility[st.eligibility.eligible]
    keys = [(str(r.driver), int(r.lap_number)) for r in el.itertuples()]
    raws = [st.laps[k].raw for k in keys]
    res = target_lap_integrity(raws, cfg)
    d1, a1 = event_displacement(raws, "t_s1")
    d2, a2 = event_displacement(raws, "t_s2")
    rows = []
    for k, r, raw, x1, y1, x2, y2 in zip(keys, res, raws, d1, a1, d2, a2):
        v1 = float(np.interp(raw.anchors.t_s1, raw.car_t, raw.speed_ms)) \
            if np.isfinite(raw.anchors.t_s1) else np.nan
        v2 = float(np.interp(raw.anchors.t_s2, raw.car_t, raw.speed_ms)) \
            if np.isfinite(raw.anchors.t_s2) else np.nan
        rows.append(dict(session=tag(year, event), role=role, driver=k[0], lap_number=k[1],
                         team=st.team_of(k), **r.__dict__, flagged=r.flagged,
                         dev_s1_m=x1, along_s1_m=y1, v_s1_ms=v1,
                         dev_s2_m=x2, along_s2_m=y2, v_s2_ms=v2))
    d = pd.DataFrame(rows)
    sc = k0_scores(year, event)
    if len(sc):
        d = d.merge(sc, on=["driver", "lap_number"], how="left", validate="one_to_one")
    return d


def run(cfg: TargetConfig, only=None):
    """All 26 sessions, or one session (`only` = (year, event)) written to its own table
    (protocol v2 section 4.1: the reserve's post-hoc evaluation truth)."""
    GEN.joinpath("target").mkdir(parents=True, exist_ok=True)
    if only is not None:
        y, e = only
        role = "reserve" if f"{tag(y, e)}_Q" == "2023_Spanish_Grand_Prix_Q" else "single_session"
        d = session_rows(y, e, role, cfg)
        d.to_csv(GEN / "target" / f"laps_{tag(y, e)}.csv", index=False)
        print(f"{tag(y, e)}: laps {len(d)} flagged {int(d.flagged.sum())} truth "
              f"{int(d.truth_displaced.sum())}")
        return
    frames = []
    for role, sessions in (("development", DEVELOPMENT), ("prospective_exposed", PROSPECTIVE)):
        for y, e in sessions:
            t0 = time.time()
            d = session_rows(y, e, role, cfg)
            frames.append(d)
            print(f"{tag(y, e):36s} laps {len(d):4d} flagged {int(d.flagged.sum()):3d} truth "
                  f"{int(d.truth_displaced.sum()):3d} ({time.time() - t0:.0f} s)", flush=True)
    pd.concat(frames).to_csv(GEN / "target" / "laps.csv", index=False)


DIAGS = ("flag_anchor", "flag_kinematic", "flag_consensus", "flag_lag", "flagged")


def confusion(d: pd.DataFrame) -> pd.DataFrame:
    """Each label-free diagnostic against the evaluation truth, on laps where the truth is
    defined. Rates with Wilson intervals (descriptive: laps share sessions and drivers)."""
    # review cycle 3, item 28: only assessed laps with a complete truth enter the counts;
    # the rest are reported as unassessed, never as true negatives
    full = d["assessed"].astype(bool) & d["truth_complete"].astype(bool) \
        if {"assessed", "truth_complete"} <= set(d.columns) else np.isfinite(d.interior_dev_m)
    t = d[full & np.isfinite(d.interior_dev_m)]
    unassessed = int(len(d) - len(t))
    rows = []
    for g in DIAGS:
        tp = int((t[g] & t.truth_displaced).sum())
        fp = int((t[g] & ~t.truth_displaced).sum())
        fn = int((~t[g] & t.truth_displaced).sum())
        tn = int((~t[g] & ~t.truth_displaced).sum())
        fl, fh = wilson_interval(fp, fp + tn)
        sl, sh = wilson_interval(tp, tp + fn)
        rows.append(dict(diagnostic=g, laps=len(t), unassessed=unassessed, true_pos=tp,
                         false_pos=fp, false_neg=fn,
                         true_neg=tn, false_flag_rate=fp / max(fp + tn, 1),
                         false_flag_lo=fl, false_flag_hi=fh,
                         sensitivity=tp / (tp + fn) if tp + fn else np.nan,
                         sensitivity_lo=sl, sensitivity_hi=sh,
                         sessions_with_false_flag=int(t[t[g] & ~t.truth_displaced]
                                                      .session.nunique())))
    return pd.DataFrame(rows)


def per_session(d: pd.DataFrame) -> pd.DataFrame:
    g = d.groupby(["role", "session"])
    return pd.DataFrame(dict(
        laps=g.size(), flagged=g.flagged.sum(), flag_anchor=g.flag_anchor.sum(),
        flag_kinematic=g.flag_kinematic.sum(), flag_consensus=g.flag_consensus.sum(),
        flag_lag=g.flag_lag.sum(), truth_displaced=g.truth_displaced.sum(),
        truth_defined=g.interior_dev_m.apply(lambda s: int(np.isfinite(s).sum())),
        retained_if_screened=1 - g.flagged.mean(),
        median_abs_lag_s=g.feed_lag_s.apply(lambda s: float(np.nanmedian(np.abs(s)))),
        p99_abs_lag_s=g.feed_lag_s.apply(lambda s: float(np.nanpercentile(np.abs(s), 99))),
        median_interior_dev_m=g.interior_dev_m.median(),
        max_interior_dev_m=g.interior_dev_m.max())).reset_index()


def consequences(d: pd.DataFrame) -> pd.DataFrame:
    """K0 per-line errors against the error the measured line displacement predicts
    (-along / v, ms), by flag state. Laps scored in M06 or M08 only."""
    rows = []
    for col_pref in ("K0", "K0-scr"):
        if f"{col_pref}_e_s1" not in d:
            continue
        for line in ("s1", "s2"):
            e = d[f"{col_pref}_e_{line}"]
            pred = -1e3 * d[f"along_{line}_m"] / d[f"v_{line}_ms"]
            ok = np.isfinite(e) & np.isfinite(pred)
            for state, m in (("all", ok), ("flagged", ok & d.flagged),
                             ("unflagged", ok & ~d.flagged),
                             ("truth_displaced", ok & d.truth_displaced),
                             ("truth_clean", ok & ~d.truth_displaced)):
                x, y = pred[m].to_numpy(), e[m].to_numpy()
                if len(x) < 3:
                    rows.append(dict(method=col_pref, line=line, subset=state, laps=len(x)))
                    continue
                r = float(np.corrcoef(x, y)[0, 1]) if np.std(x) > 0 and np.std(y) > 0 \
                    else np.nan
                b = float(np.polyfit(x, y, 1)[0]) if np.std(x) > 0 else np.nan
                rows.append(dict(method=col_pref, line=line, subset=state, laps=len(x),
                                 sessions=int(d[m].session.nunique()),
                                 rms_error_ms=float(np.sqrt(np.mean(y ** 2))),
                                 median_abs_error_ms=float(np.median(np.abs(y))),
                                 rms_predicted_ms=float(np.sqrt(np.mean(x ** 2))),
                                 corr=r, slope=b,
                                 rms_residual_ms=float(np.sqrt(np.mean((y - x) ** 2)))))
    return pd.DataFrame(rows)


def analyse():
    d = pd.read_csv(GEN / "target" / "laps.csv")
    for c in DIAGS + ("truth_displaced",):
        d[c] = d[c].astype(bool)
    OUT.mkdir(parents=True, exist_ok=True)
    conf = pd.concat([confusion(d[d.role == r]).assign(population=r)
                      for r in ("development", "prospective_exposed")]
                     + [confusion(d).assign(population="all")])
    conf.to_csv(OUT / "confusion.csv", index=False)
    per_session(d).to_csv(OUT / "per_session.csv", index=False)
    cons = consequences(d)
    cons.to_csv(OUT / "consequences.csv", index=False)
    cota = d[d.session == "2018_United_States_Grand_Prix"]
    cons_cota = consequences(cota)
    cons_cota.to_csv(OUT / "cota_consequences.csv", index=False)
    keep = ["session", "driver", "lap_number", "team", "anchor_dev_m", "max_drift_m",
            "min_support", "feed_lag_s", "lag_corr", "interior_dev_m", "dev_s1_m",
            "along_s1_m", "dev_s2_m", "along_s2_m", "v_s1_ms", "v_s2_ms", "flag_anchor",
            "flag_kinematic", "flag_consensus", "flag_lag", "flagged", "truth_displaced"]
    keep += [c for c in cota.columns if c.startswith("K0")]
    cota[keep].to_csv(OUT / "cota_laps.csv", index=False)
    summ = dict(laps=int(len(d)), sessions=int(d.session.nunique()),
                truth_defined=int(np.isfinite(d.interior_dev_m).sum()),
                config=TargetConfig().__dict__)
    (OUT / "summary.json").write_text(json.dumps(summ, indent=1))
    print(conf.to_string(index=False))
    print(cons.to_string(index=False))
    print(cons_cota.to_string(index=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--analyse", action="store_true")
    ap.add_argument("--session", nargs=2, metavar=("YEAR", "EVENT"),
                    help="one session only (for example the reserve), own output table")
    a = ap.parse_args()
    if a.analyse:
        analyse()
    else:
        run(TargetConfig(), (int(a.session[0]), a.session[1]) if a.session else None)
