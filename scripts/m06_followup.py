"""M06 continuation experiments P1-P3 (pre-registered in docs/research/m06/progress.md,
27 Nov 2026). Development sessions only; reuses m06_session.prepare (same cohort, branches and
cached LOTO folds) and the harness functions unchanged.

  canary    P1: R-canary for E-path / E-dist at s_anchor in {1e-3 (frozen), 1e-4, 1e-5} s,
            plus the negative control (interior anchors +5 ms at 1e-5 s).
  offsets   P2: common shift delta of both target anchors (folds fixed): K0, K1b, K1c, D on a
            5 ms grid over P = -65..+65 ms; E-path, E-dist at {+-65, +-50, +-20, 0} ms.
  lineonly  P3: lap boundaries re-derived by FastF1 without interior sector messages; the
            predictive branch is rebuilt end to end and all methods are rescored (standard,
            line-only, line-only centred). Labels and calibration folds fixed.

Outputs: outputs/generated/m06/followup/<tag>/ (git-ignored scratch).
Run:  python scripts/m06_followup.py <canary|offsets|lineonly> <year> "<event>" <session>
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m06_session import CACHE, ROOT, prepare  # noqa: E402

from apex.alignment.banded import use_banded  # noqa: E402
from apex.validation import fastf1_adapter as va  # noqa: E402
from apex.validation.harness import build_cohort, score_lap  # noqa: E402
from apex.validation.heldout import (  # noqa: E402
    anchor_list,
    c_trajectory,
    candidates_from_c,
    crossings,
    e_variant,
    masked_anchors,
    with_anchors,
)

OUT = ROOT / "outputs" / "generated" / "m06" / "followup"
SIX = ("K0", "K1b", "K1c", "D", "E-path", "E-dist")


def _keys(co):
    return [tuple(k) for k in co[["driver", "lap_number"]].to_numpy()]


def run_canary(P, out, log):
    co, ptels, folds, team_of, lab_i, cfg = (P[k] for k in ("co", "ptels", "folds", "team_of",
                                                            "lab_i", "cfg"))
    rows = []
    settings = [(1e-3, 0.0), (1e-4, 0.0), (1e-5, 0.0), (1e-5, 0.005)]
    with use_banded():
        for i, key in enumerate(_keys(co)):
            ref, lines = folds[team_of[key]]
            raw = ptels[key].raw
            lr = lab_i.loc[key]
            for s_anchor, bump in settings:
                anc = masked_anchors(raw.anchors.t_start, raw.anchors.t_end, lr.t_s1 + bump,
                                     lr.t_s2 + bump, "all")
                rr = with_anchors(raw, anc)
                c2 = replace(cfg, s_anchor=s_anchor)
                for m in ("E-path", "E-dist"):
                    try:
                        h1, h2 = crossings(*e_variant(rr, ref, lines, c2, m), lines)
                        rows.append(dict(driver=key[0], lap_number=key[1], method=m,
                                         s_anchor=s_anchor, bump_ms=1e3 * bump,
                                         e_s1=1e3 * (h1 - lr.t_s1), e_s2=1e3 * (h2 - lr.t_s2),
                                         fail=""))
                    except Exception as ex:  # noqa: BLE001 - failures count against the canary
                        rows.append(dict(driver=key[0], lap_number=key[1], method=m,
                                         s_anchor=s_anchor, bump_ms=1e3 * bump,
                                         fail=type(ex).__name__))
            if i % 25 == 0:
                log(f"  canary {i + 1}/{len(co)}")
    df = pd.DataFrame(rows)
    df.to_csv(out / "canary_dose.csv", index=False)
    summ = {}
    for (m, sa, b), g in df.groupby(["method", "s_anchor", "bump_ms"]):
        e = np.abs(np.concatenate([g.e_s1.to_numpy(float), g.e_s2.to_numpy(float)]))
        ok = np.isfinite(e)
        summ[f"{m}|{sa:g}|{b:+.0f}"] = dict(
            events=int(len(e)), within_1ms=float(np.mean(np.where(ok, e, np.inf) <= 1.0)),
            median_abs=float(np.nanmedian(e)), max_abs=float(np.nanmax(e)),
            failures=int((g.fail != "").sum()))
    (out / "canary_dose.json").write_text(json.dumps(summ, indent=1))
    log(f"canary dose-response: {json.dumps(summ, indent=1)}")


def run_offsets(P, out, log):
    co, ptels, folds, team_of, lab_i, cfg = (P[k] for k in ("co", "ptels", "folds", "team_of",
                                                            "lab_i", "cfg"))
    grid = [round(x, 3) for x in np.arange(-0.065, 0.0651, 0.005)]   # covers P = +-65 ms
    egrid = (-0.065, -0.05, -0.02, 0.0, 0.02, 0.05, 0.065)
    rows = []
    t1 = time.time()
    with use_banded():
        for i, key in enumerate(_keys(co)):
            ref, lines = folds[team_of[key]]
            raw = ptels[key].raw
            lr = lab_i.loc[key]
            lab_dur = lr.t_s2 - lr.t_s1
            for dlt in grid:
                a0 = raw.anchors
                anc_t = masked_anchors(a0.t_start + dlt, a0.t_end + dlt, np.nan, np.nan, "sf")
                rr = replace(raw, anchors=anc_t)
                tr = {}
                try:
                    tc, sc = c_trajectory(rr, ref, cfg)
                    cand, _, fails = candidates_from_c(tc, sc, anchor_list(anc_t, lines), cfg,
                                                       return_failures=True)
                    tr.update({m: cand[m] for m in ("K0", "K1b", "K1c", "D") if m in cand})
                except Exception as ex:  # noqa: BLE001
                    fails = {m: type(ex).__name__ for m in ("K0", "K1b", "K1c", "D")}
                if any(abs(dlt - x) < 1e-9 for x in egrid):
                    for m in ("E-path", "E-dist"):
                        try:
                            tr[m] = e_variant(rr, ref, lines, cfg, m)
                        except Exception as ex:  # noqa: BLE001
                            fails[m] = type(ex).__name__
                for m, f in fails.items():
                    rows.append(dict(driver=key[0], lap_number=key[1], team=team_of[key],
                                     method=m, delta_ms=round(1e3 * dlt), fail=f))
                for m, tt in tr.items():
                    try:
                        h = crossings(*tt, lines)
                        rows.append(dict(driver=key[0], lap_number=key[1], team=team_of[key],
                                         method=m, delta_ms=round(1e3 * dlt),
                                         e_dur=1e3 * ((h[1] - h[0]) - lab_dur), fail=""))
                    except Exception as ex:  # noqa: BLE001
                        rows.append(dict(driver=key[0], lap_number=key[1], team=team_of[key],
                                         method=m, delta_ms=round(1e3 * dlt),
                                         fail=f"R-cross: {type(ex).__name__}"))
            if i % 20 == 0:
                log(f"  offsets {i + 1}/{len(co)} ({time.time() - t1:.0f} s)")
    pd.DataFrame(rows).to_csv(out / "offset_grid.csv", index=False)
    log(f"offset grid: {len(rows)} rows")


def _score_variant(P, laps_table, keys_base, log, label):
    """Rebuild the predictive branch from `laps_table` (interior fields masked first) and score
    the primary mask for every lap that stays in the cohort; labels and folds fixed."""
    lab, folds, team_of, lab_i, cfg = (P[k] for k in ("lab", "folds", "team_of", "lab_i",
                                                      "cfg"))
    pred, notes = va.predictive_laps(va.mask_interior(laps_table))
    coh, ptels = build_cohort(lab, pred, notes)
    kv = set(map(tuple, coh[coh.cohort][["driver", "lap_number"]].to_numpy()))
    info = dict(cohort=len(kv), lost=sorted(map(list, keys_base - kv)),
                gained=sorted(map(list, kv - keys_base)))
    rows = []
    with use_banded():
        for key in sorted(keys_base & kv):
            ref, lines = folds[team_of[key]]
            lr = lab_i.loc[key]
            lrec = type("L", (), dict(driver=key[0], lap_number=key[1], t_s1=lr.t_s1,
                                      t_s2=lr.t_s2))
            rr, _ = score_lap(ptels[key], lrec, ref, lines, cfg, methods=SIX,
                              secondary=False, canary=False)
            for x in rr:
                x.update(team=team_of[key], variant=label)
            rows += rr
    log(f"  {label}: cohort {info['cohort']}, lost {len(info['lost'])}, "
        f"gained {len(info['gained'])}, scored {len(keys_base & kv)}")
    return rows, info


def run_lineonly(P, out, log, session):
    s, co = P["s"], P["co"]
    lo = va.line_only_lap_boundaries(P["meta"]["year"], P["meta"]["event"], session,
                                     cache_dir=CACHE, offline=True)
    std = pd.DataFrame(dict(driver=s.laps["Driver"].astype(str).to_numpy(),
                            lap_number=s.laps["LapNumber"].astype(int).to_numpy(),
                            lap_start=[va._td(x) for x in s.laps["LapStartTime"]],
                            time=[va._td(x) for x in s.laps["Time"]],
                            lap_time=[va._td(x) for x in s.laps["LapTime"]]))
    m = std.merge(lo, on=["driver", "lap_number"], how="left")
    m["d_start_ms"] = 1e3 * (m.lap_start - m.lap_start_lo)
    m["d_end_ms"] = 1e3 * (m.time - m.time_lo)
    m["lap_time_equal"] = (m.lap_time - m.lap_time_lo).abs() < 5e-4
    keys_base = set(_keys(co))
    m["in_cohort"] = [k in keys_base for k in zip(m.driver, m.lap_number)]
    m.to_csv(out / "lineonly_boundaries.csv", index=False)
    mc = m[m.in_cohort]
    med = float(np.nanmedian(mc.d_end_ms))
    log(f"line-only boundaries: cohort laps {len(mc)}; d_end median {med:.1f} ms, q05/q95 "
        f"{np.nanquantile(mc.d_end_ms, 0.05):.1f}/{np.nanquantile(mc.d_end_ms, 0.95):.1f}; "
        f"d_start median {np.nanmedian(mc.d_start_ms):.1f} ms; missing {mc.time_lo.isna().sum()}")

    def table(shift_ms):
        t = s.laps.copy()
        mm = m.set_index(["driver", "lap_number"])
        idx = list(zip(t["Driver"].astype(str), t["LapNumber"].astype(int)))
        for col, src in (("LapStartTime", "lap_start_lo"), ("Time", "time_lo")):
            v = np.array([mm.loc[k, src] if k in mm.index else np.nan for k in idx], float)
            t[col] = pd.to_timedelta(v + shift_ms / 1e3, unit="s")
        return t

    rows, info = [], {}
    for label, laps_table in (("standard", s.laps), ("line_only", table(0.0)),
                              ("line_only_centred", table(med))):
        r, inf = _score_variant(P, laps_table, keys_base, log, label)
        rows += r
        info[label] = inf
    pd.DataFrame(rows).to_csv(out / "lineonly_scores.csv", index=False)
    (out / "lineonly_info.json").write_text(json.dumps(dict(median_d_end_ms=med, **info),
                                                       indent=1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=("canary", "offsets", "lineonly"))
    ap.add_argument("year", type=int)
    ap.add_argument("event")
    ap.add_argument("session")
    a = ap.parse_args()
    root = os.environ.get("M06_SESS")       # session root shared with m06_analyse
    P = prepare(a.year, a.event, a.session, online=False, out_root=Path(root) if root else None)
    out = OUT / P["tag"]
    out.mkdir(parents=True, exist_ok=True)

    def log(msg):
        print(msg, flush=True)
        with open(out / f"{a.what}.log", "a", encoding="utf-8") as fh:
            fh.write(msg + "\n")

    t0 = time.time()
    log(f"== {a.what} {P['tag']} (cohort {len(P['co'])}; folds {P['fpath'].name})")
    if a.what == "canary":
        run_canary(P, out, log)
    elif a.what == "offsets":
        run_offsets(P, out, log)
    else:
        run_lineonly(P, out, log, a.session)
    log(f"done in {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
