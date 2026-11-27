"""M06 Stage 0a: official-field and clock audit (H11, H12), development sessions only.

Per session:
  1. Field consistency (s): LapStartTime vs previous lap Time; sector session times vs sector
     durations; lap time vs Time - LapStartTime; sum of sectors vs lap time.
  2. Grid phase (H12): distance from each official event to the nearest car and position
     sample; fraction coinciding with a sample to <= 1 ms (would suggest derived times).
  3. Anchor-free relative car/position lag (H10): for each eligible lap, the lag L that best
     matches position-derived speed |dxyz/dt| with the car Speed channel evaluated at t - L,
     on two disjoint windows (first and second half of the lap). No timing anchor is used.

Run:  python scripts/m06_stage0_audit.py <year> "<event>" <session> [--online]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from apex.validation.fastf1_adapter import (
    calibration_laps,
    field_audit,
    load_session_guarded,
)
from apex.validation.harness import calibration_eligibility, clean_lap

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs" / "generated" / "m06" / "stage0"
LAGS = np.round(np.arange(-0.60, 0.601, 0.01), 2)


def pos_speed(raw):
    t, p = raw.pos_t, np.column_stack([raw.x, raw.y, raw.z])
    v = np.linalg.norm(p[2:] - p[:-2], axis=1) / (t[2:] - t[:-2])
    return t[1:-1], v


def best_lag(raw, t_from, t_to):
    tp, vp = pos_speed(raw)
    m = (tp >= t_from) & (tp <= t_to)
    if m.sum() < 30:
        return np.nan
    tp, vp = tp[m], vp[m]
    sse = [np.mean((vp - np.interp(tp - L, raw.car_t, raw.speed_ms)) ** 2) for L in LAGS]
    i = int(np.argmin(sse))
    if i in (0, len(LAGS) - 1):
        return np.nan  # optimum on the search boundary: not identified
    # parabolic refinement
    y0, y1, y2 = sse[i - 1], sse[i], sse[i + 1]
    den = y0 - 2 * y1 + y2
    return float(LAGS[i] + (0.5 * (y0 - y2) / den * 0.01 if den > 0 else 0.0))


def best_lag_interval(raw, t_from, t_to):
    """Interval estimator (Codex cycle 1, finding 11): chord speed of each position interval
    [t_k, t_k+1] vs the car speed AVERAGED over [t_k - L, t_k+1 - L] (exact interval mean of
    the linearly interpolated car speed, via its cumulative integral). Same sign convention
    as best_lag: L > 0 means the car sample stamped t describes the car at t + L."""
    t, p = raw.pos_t, np.column_stack([raw.x, raw.y, raw.z])
    m = (t[:-1] >= t_from) & (t[1:] <= t_to)
    if m.sum() < 30:
        return np.nan
    ta, tb = t[:-1][m], t[1:][m]
    vp = np.linalg.norm(p[1:][m] - p[:-1][m], axis=1) / (tb - ta)
    tg = np.arange(raw.car_t[0], raw.car_t[-1], 0.005)
    U = np.concatenate([[0.0], np.cumsum(0.5 * np.diff(tg) * (
        np.interp(tg[1:], raw.car_t, raw.speed_ms) + np.interp(tg[:-1], raw.car_t,
                                                               raw.speed_ms)))])
    sse = []
    for L in LAGS:
        a, b = ta - L, tb - L
        ok = (a >= tg[0]) & (b <= tg[-1])
        vc = (np.interp(b, tg, U) - np.interp(a, tg, U)) / (b - a)
        sse.append(np.mean((vp[ok] - vc[ok]) ** 2) if ok.sum() > 20 else np.inf)
    i = int(np.argmin(sse))
    if i in (0, len(LAGS) - 1) or not np.isfinite(sse[i]):
        return np.nan
    y0, y1, y2 = sse[i - 1], sse[i], sse[i + 1]
    den = y0 - 2 * y1 + y2
    return float(LAGS[i] + (0.5 * (y0 - y2) / den * 0.01 if den > 0 else 0.0))


def main(year, event, session, online):
    s, meta = load_session_guarded(year, event, session, purpose="development",
                                   cache_dir=ROOT / "data" / "cache", offline=not online)
    tag = f"{year}_{meta['event'].replace(' ', '_')}_{session}"
    F = field_audit(s)
    F.to_csv(OUT / f"audit_fields_{tag}.csv", index=False)
    cal, _ = calibration_laps(s.laps)
    rows = []
    for key, tel in cal.items():
        raw = tel.raw
        a = raw.anchors
        ok, _ = calibration_eligibility(tel)
        rec = dict(driver=key[0], lap_number=key[1], team=tel.meta["team"], eligible=ok)
        for name, t in (("start", a.t_start), ("s1", a.t_s1), ("s2", a.t_s2), ("end", a.t_end)):
            if np.isfinite(t):
                rec[f"dpos_{name}"] = float(np.min(np.abs(raw.pos_t - t)))
                rec[f"dcar_{name}"] = float(np.min(np.abs(raw.car_t - t)))
        if ok:
            mid = 0.5 * (a.t_start + a.t_end)
            rec["lag_first"] = best_lag(raw, a.t_start, mid)
            rec["lag_second"] = best_lag(raw, mid, a.t_end)
            cl, _ = clean_lap(tel)                  # stale/frozen car samples removed
            if cl is not None:
                rec["lagI_first"] = best_lag_interval(cl.raw, a.t_start, mid)
                rec["lagI_second"] = best_lag_interval(cl.raw, mid, a.t_end)
            rec["pos_cadence"] = float(np.median(np.diff(raw.pos_t)))
            rec["car_cadence"] = float(np.median(np.diff(raw.car_t)))
        rows.append(rec)
    G = pd.DataFrame(rows)
    G.to_csv(OUT / f"audit_clock_{tag}.csv", index=False)

    def q(x):
        x = pd.Series(x).dropna()
        return dict(n=int(len(x)), median=float(x.median()) if len(x) else None,
                    p05=float(x.quantile(.05)) if len(x) else None,
                    p95=float(x.quantile(.95)) if len(x) else None,
                    max_abs=float(x.abs().max()) if len(x) else None)

    el = G[G.eligible]
    summ = dict(
        meta=meta, laps=int(len(F)), eligible=int(G.eligible.sum()),
        fields={c: dict(**q(F[c] * 1e3), n_over_1ms=int((F[c].abs() > 0.001).sum()))
                for c in ("start_vs_prev_end", "s1_dur_resid", "s2_dur_resid", "s3_dur_resid",
                          "lap_resid", "sum_sectors_resid")},
        missing_s1=int(F.s1_sessiontime_missing.sum()),
        missing_s2=int(F.s2_sessiontime_missing.sum()),
        grid_phase={f"{k}_{n}": dict(**q(el[f"{k}_{n}"] * 1e3), frac_le_1ms=float(
            (el[f"{k}_{n}"] <= 0.001).mean())) for k in ("dpos", "dcar")
            for n in ("start", "s1", "s2", "end")},
        relative_lag_interval_s=dict(first=q(el.lagI_first), second=q(el.lagI_second),
                                     within_lap_diff=q(el.lagI_second - el.lagI_first)),
        relative_lag_s=dict(first=q(el.lag_first), second=q(el.lag_second),
                            within_lap_diff=q(el.lag_second - el.lag_first),
                            by_team={t: float(g[["lag_first", "lag_second"]].stack().median())
                                     for t, g in el.groupby("team")}),
        cadence_s=dict(pos=q(el.pos_cadence), car=q(el.car_cadence)),
        note="field residuals in ms; lag in s (car sample at t describes the car at t + lag)")
    (OUT / f"audit_{tag}.json").write_text(json.dumps(summ, indent=1, default=str))
    print(json.dumps({k: v for k, v in summ.items() if k != "meta"}, indent=1, default=str))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    main(int(sys.argv[1]), sys.argv[2], sys.argv[3], "--online" in sys.argv)
