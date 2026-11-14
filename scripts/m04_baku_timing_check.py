"""M04 development check: registration error at WITHHELD official timing lines, Baku 2026 Q.

INTERNAL DEVELOPMENT EVIDENCE ONLY. Baku is the M03/M04 development session; leave-one-team-
out (LOTO) results here are not independent validation (docs/m02-validation-protocol.md).
Same design as M02b section 4.2 (Suzuka), reduced to the four M04 registration methods
(B, C, D, E-path without covariance): for each team, the reference and timing-line
stations come from the other teams' alignment-eligible laps; each eligible lap of the team
is registered with S1 (then S2) withheld and the predicted crossing time is compared with
the official one. It answers one question: does the Suzuka single-lap error level
(~35-40 ms at withheld lines) also describe Baku? It says nothing about accuracy between
timing lines.

Run from the repository root (about 20-25 min):  python scripts/m04_baku_timing_check.py
"""

from __future__ import annotations

import logging
import time
from pathlib import Path

import numpy as np
import pandas as pd

from apex.alignment.session import build_session_reference
from apex.alignment.types import RawLap
from apex.corners import fastf1_adapter as fa
from apex.corners.atlas import eligibility_table
from apex.corners.registration import DEFAULT_CONFIG, METHODS, register
from apex.corners.telemetry import LapTelemetry

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs" / "generated" / "m04" / "timing_check"
logging.getLogger("fastf1").setLevel(logging.ERROR)


def withheld(tel: LapTelemetry, which: str) -> LapTelemetry:
    raw = RawLap(**{**tel.raw.__dict__, "anchors": tel.raw.anchors.withhold(which)})
    return LapTelemetry(raw=raw, throttle_pct=tel.throttle_pct, brake=tel.brake,
                        gear=tel.gear, rpm=tel.rpm, meta=tel.meta)


def cluster_boot(df, col, stat, n=2000, seed=0):
    rng = np.random.default_rng(seed)
    groups = [g[col].dropna().to_numpy() for _, g in df.groupby("driver")]
    est = stat(np.concatenate(groups))
    bs = [stat(np.concatenate([groups[i] for i in rng.integers(0, len(groups), len(groups))]))
          for _ in range(n)]
    lo, hi = np.percentile(bs, [2.5, 97.5])
    return est, lo, hi


def main():
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    s = fa.load_session(2026, "Azerbaijan Grand Prix", "Q", cache_dir=ROOT / "data" / "cache",
                        offline=True)
    _, tels = fa.all_lap_telemetry(s)
    elig = eligibility_table(tels)
    el = elig[elig.eligible]
    rows = []
    for team in sorted(el.team.unique()):
        calib = [tels[(r.driver, r.lap_number)] for r in el[el.team != team].itertuples()]
        ref, lines = build_session_reference([c.raw for c in calib], DEFAULT_CONFIG)
        for r in el[el.team == team].itertuples():
            tel = tels[(r.driver, r.lap_number)]
            for w, s_line, t_line in (("s1", lines.s1, tel.raw.anchors.t_s1),
                                      ("s2", lines.s2, tel.raw.anchors.t_s2)):
                tw = withheld(tel, w)
                for m in METHODS:
                    try:
                        tr = register(tw, ref, lines, m)
                        err = 1e3 * (tr.time_at(np.array([s_line]))[0] - t_line)
                        note = ""
                    except Exception as e:  # noqa: BLE001 - recorded, never fatal
                        err, note = np.nan, type(e).__name__
                    rows.append(dict(driver=r.driver, lap_number=r.lap_number, team=team,
                                     line=w, method=m, err_ms=err, note=note))
        print(f"{team:16s} done ({time.time() - t0:.0f} s)", flush=True)
    H = pd.DataFrame(rows)
    H.to_csv(OUT / "baku_heldout_errors.csv", index=False)

    summ = []
    for m, g in H.groupby("method", sort=False):
        sd, lo, hi = cluster_boot(g, "err_ms", lambda x: np.std(x, ddof=1))
        e = g.err_ms.dropna()
        summ.append(dict(method=m, n=len(e), mean_ms=e.mean(), sd_ms=sd, sd_lo=lo, sd_hi=hi,
                         s1_bias_ms=g[g.line == "s1"].err_ms.mean(),
                         s2_bias_ms=g[g.line == "s2"].err_ms.mean(),
                         p90_abs_ms=e.abs().quantile(0.9), max_abs_ms=e.abs().max(),
                         failures=int(g.err_ms.isna().sum())))
    S = pd.DataFrame(summ)
    P = H.pivot_table(index=["driver", "lap_number", "line"], columns="method",
                      values="err_ms").dropna().reset_index()
    pr = []
    groups = [g for _, g in P.groupby("driver")]
    for m in ("B", "C", "E-path"):
        rng = np.random.default_rng(1)
        base = np.std(P[m], ddof=1) - np.std(P["D"], ddof=1)
        bs = []
        for _ in range(2000):
            pick = pd.concat([groups[i] for i in rng.integers(0, len(groups), len(groups))])
            bs.append(np.std(pick[m], ddof=1) - np.std(pick["D"], ddof=1))
        pr.append(dict(comparison=f"{m} - D", sd_difference_ms=base,
                       ci_lo=np.percentile(bs, 2.5), ci_hi=np.percentile(bs, 97.5),
                       n_events=len(P)))
    Pd = pd.DataFrame(pr)
    S.to_csv(OUT / "baku_heldout_summary.csv", index=False)
    Pd.to_csv(OUT / "baku_heldout_paired.csv", index=False)
    txt = [f"Baku 2026 Q LOTO held-out timing-line check (development only); "
           f"{len(el)} eligible laps, {el.driver.nunique()} drivers, {el.team.nunique()} teams",
           S.round(1).to_string(index=False), "", "Paired SD difference vs D "
           "(driver-cluster bootstrap, 2000 resamples):", Pd.round(1).to_string(index=False),
           f"runtime {time.time() - t0:.0f} s"]
    (OUT / "baku_heldout_summary.txt").write_text("\n".join(txt) + "\n", encoding="utf-8")
    print("\n".join(txt))


if __name__ == "__main__":
    main()
