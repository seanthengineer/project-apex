"""M06 Stage 0b, R-repro: the HISTORICAL single-line paths must reproduce published results.

  suzuka  M02b path (alignment adapter, no cleaning, MethodEConfig(path_model=True),
          cumulative-max time_at); every published per-event error to <= 0.5 ms
          (docs/research/m02b/results/suzuka_heldout_all_methods.csv)
  baku    M04 path (corners adapter, no cleaning, registration.DEFAULT_CONFIG); per method
          n exact and mean, SD, p90 |e|, max |e| to <= 0.5 ms
          (docs/research/m04/results/baku_heldout_summary.csv)

These are reproduction checks of the harness plumbing (guarded loading, LOTO folds, method
calls). They are NOT the M06 path (cleaned laps, masks, R-cross), which is never compared
with them. Development data only; nothing reserved is touched.

Run from the repository root:  python scripts/m06_stage0_repro.py suzuka|baku
"""

from __future__ import annotations

import json
import sys
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from apex.alignment.baselines import method_a, method_b, method_c, method_d
from apex.alignment.fastf1_adapter import lap_flags, raw_lap_from_fastf1
from apex.alignment.method_e import MethodEConfig, fit_method_e
from apex.alignment.quality import alignment_eligibility
from apex.alignment.session import build_session_reference
from apex.alignment.types import RawLap
from apex.validation.fastf1_adapter import load_session_guarded

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs" / "generated" / "m06" / "stage0"
CACHE = ROOT / "data" / "cache"
TOL_MS = 0.5


def withheld(raw: RawLap, which: str) -> RawLap:
    return replace(raw, anchors=raw.anchors.withhold(which))


def suzuka():
    base = MethodEConfig(path_model=True)
    nocov = replace(base, compute_cov=False)
    methods = {
        "A": lambda r, ref, ln: method_a(r, ref, ln, nocov),
        "B": lambda r, ref, ln: method_b(r, ref, ln, nocov),
        "C": lambda r, ref, ln: method_c(r, ref, ln, nocov),
        "D": lambda r, ref, ln: method_d(r, ref, ln, nocov),
        "E-time": lambda r, ref, ln: fit_method_e(r, ref, ln, replace(
            nocov, domain="time", path_model=False)),
        "E-dist": lambda r, ref, ln: fit_method_e(r, ref, ln, replace(nocov, path_model=False)),
        "E-path": lambda r, ref, ln: fit_method_e(r, ref, ln, nocov),
    }
    s, meta = load_session_guarded(2025, "Japanese Grand Prix", "Q", purpose="development",
                                   cache_dir=CACHE, offline=True, messages=False)  # as M02b
    raws, team = {}, {}
    for _, lap in s.laps.iterrows():
        key = (lap.Driver, int(lap.LapNumber))
        team[key] = lap.Team
        try:
            raw = raw_lap_from_fastf1(lap)
            ok, _ = alignment_eligibility(lap_flags(lap), raw)
        except Exception:  # noqa: BLE001 - as in M02b
            ok = False
        if ok:
            raws[key] = raw
    rows = []
    t0 = time.time()
    for tm in sorted(set(team[k] for k in raws)):
        ref, lines = build_session_reference([raws[k] for k in raws if team[k] != tm], base)
        for key in [k for k in raws if team[k] == tm]:
            raw = raws[key]
            for w, s_line, t_line in (("s1", lines.s1, raw.anchors.t_s1),
                                      ("s2", lines.s2, raw.anchors.t_s2)):
                r = withheld(raw, w)
                for name, fn in methods.items():
                    try:
                        err = 1e3 * (fn(r, ref, lines).time_at(np.array([s_line]))[0] - t_line)
                    except Exception:  # noqa: BLE001
                        err = np.nan
                    rows.append(dict(drv=key[0], lap=key[1], line=w, method=name, err_ms=err))
        print(f"{tm:18s} {time.time() - t0:6.0f} s", flush=True)
    H = pd.DataFrame(rows)
    H.to_csv(OUT / "repro_suzuka_events.csv", index=False)
    pub = pd.read_csv(ROOT / "docs/research/m02b/results/suzuka_heldout_all_methods.csv")
    j = pub.merge(H, on=["drv", "lap", "line", "method"], how="outer",
                  suffixes=("_pub", "_new"), indicator=True)
    both = j[j._merge == "both"]
    d = (both.err_ms_new - both.err_ms_pub).abs()
    nan_mismatch = int((both.err_ms_new.isna() != both.err_ms_pub.isna()).sum())
    res = dict(session="suzuka", rows_published=len(pub), rows_new=len(H),
               rows_unmatched=int((j._merge != "both").sum()), nan_mismatch=nan_mismatch,
               max_abs_diff_ms=float(d.max()), n_over_tol=int((d > TOL_MS).sum()),
               passed=bool(len(pub) == len(H) and (j._merge == "both").all()
                           and nan_mismatch == 0 and (d.fillna(0) <= TOL_MS).all()),
               runtime_s=round(time.time() - t0), meta=meta)
    return res


def baku():
    from apex.corners import fastf1_adapter as fa
    from apex.corners.atlas import eligibility_table
    from apex.corners.registration import DEFAULT_CONFIG, METHODS, register
    from apex.corners.telemetry import LapTelemetry

    s, meta = load_session_guarded(2026, "Azerbaijan Grand Prix", "Q", purpose="development",
                                   cache_dir=CACHE, offline=True, messages=True)  # as M04
    _, tels = fa.all_lap_telemetry(s)
    elig = eligibility_table(tels)
    el = elig[elig.eligible]
    rows = []
    t0 = time.time()
    for tm in sorted(el.team.unique()):
        calib = [tels[(r.driver, r.lap_number)] for r in el[el.team != tm].itertuples()]
        ref, lines = build_session_reference([c.raw for c in calib], DEFAULT_CONFIG)
        for r in el[el.team == tm].itertuples():
            tel = tels[(r.driver, r.lap_number)]
            for w, s_line, t_line in (("s1", lines.s1, tel.raw.anchors.t_s1),
                                      ("s2", lines.s2, tel.raw.anchors.t_s2)):
                tw = LapTelemetry(raw=withheld(tel.raw, w), throttle_pct=tel.throttle_pct,
                                  brake=tel.brake, gear=tel.gear, rpm=tel.rpm, meta=tel.meta)
                for m in METHODS:
                    try:
                        err = 1e3 * (register(tw, ref, lines, m).time_at(
                            np.array([s_line]))[0] - t_line)
                    except Exception:  # noqa: BLE001
                        err = np.nan
                    rows.append(dict(driver=r.driver, lap_number=r.lap_number, team=tm,
                                     line=w, method=m, err_ms=err))
        print(f"{tm:18s} {time.time() - t0:6.0f} s", flush=True)
    H = pd.DataFrame(rows)
    H.to_csv(OUT / "repro_baku_events.csv", index=False)
    pub = pd.read_csv(ROOT / "docs/research/m04/results/baku_heldout_summary.csv")
    checks = []
    for p in pub.itertuples():
        e = H[H.method == p.method].err_ms.dropna()
        new = dict(n=len(e), mean_ms=e.mean(), sd_ms=e.std(ddof=1),
                   p90_abs_ms=e.abs().quantile(0.9), max_abs_ms=e.abs().max())
        diffs = {k: abs(new[k] - getattr(p, k)) for k in ("mean_ms", "sd_ms", "p90_abs_ms",
                                                         "max_abs_ms")}
        checks.append(dict(method=p.method, n_pub=p.n, n_new=new["n"], **{
            f"d_{k}": v for k, v in diffs.items()},
            ok=bool(new["n"] == p.n and max(diffs.values()) <= TOL_MS)))
    C = pd.DataFrame(checks)
    C.to_csv(OUT / "repro_baku_check.csv", index=False)
    return dict(session="baku", checks=C.to_dict("records"), passed=bool(C.ok.all()),
                runtime_s=round(time.time() - t0), meta=meta)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    which = sys.argv[1]
    res = suzuka() if which == "suzuka" else baku()
    (OUT / f"repro_{which}.json").write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps({k: v for k, v in res.items() if k != "meta"}, indent=1, default=str))
