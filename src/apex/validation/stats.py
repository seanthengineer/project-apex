"""M06 frozen statistics (proposal §6.1 and §10.1: R-fail, R-boot, R-adopt, R-mech, R-G2).

All errors in ms. Tables are long DataFrames with columns
  circuit, session, driver, lap_number, method, e (the scored quantity), fail ('' = success).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

SEED = 20261126
N_BOOT = 4000
FAIL_SET = ("D", "K0", "K1b", "K1c", "E-path", "E-dist")
ADOPT_ORDER = ("K0", "K1b", "K1c")          # simplest first (R-adopt)


def _failed(df):
    return df["fail"].fillna("").astype(str) != ""


def apply_rfail(df: pd.DataFrame, value: str = "e") -> tuple[pd.DataFrame, dict]:
    """R-fail. Failed laps stay in the cohort with error = 2 x the largest |e| of frozen D on
    that circuit's cohort (fallback: other FAIL_SET methods). Laps failed by EVERY method in
    FAIL_SET are removed for all methods; circuits with no success at all are removed."""
    df = df.copy()
    df["failed"] = _failed(df) | df[value].isna()
    key = ["circuit", "session", "driver", "lap_number"]
    fs = df[df.method.isin(FAIL_SET)]
    all_fail = fs.groupby(key)["failed"].all()
    drop = set(all_fail[all_fail].index)
    # circuits on which no FAIL_SET method succeeds on any lap: recorded BEFORE removal
    dead = [c for c, g in fs.groupby("circuit") if g["failed"].all()]
    report = dict(laps_removed_all_failed=len(drop), circuits_all_failed=dead)
    if drop:
        idx = df.set_index(key).index
        df = df[~idx.isin(list(drop))]
    pen, removed_circuits = {}, []
    for c, g in df.groupby("circuit"):
        ok = g[~g.failed]
        d = ok[ok.method == "D"][value].abs()
        if len(d):
            pen[c] = 2.0 * float(d.max())
        else:
            o = ok[ok.method.isin(FAIL_SET)][value].abs()
            if len(o):
                pen[c] = 2.0 * float(o.max())
            else:
                removed_circuits.append(c)
    removed_circuits = sorted(set(removed_circuits) | set(dead))
    df = df[~df.circuit.isin(removed_circuits)]
    df["e_scored"] = np.where(df.failed, df.circuit.map(pen), df[value])
    report.update(penalty_ms=pen, circuits_removed=removed_circuits,
                  failures=df[df.failed].groupby(["session", "method"]).size().to_dict())
    return df, report


def rms(x) -> float:
    x = np.asarray(x, float)
    return float(np.sqrt(np.mean(x * x))) if len(x) else np.nan


def session_table(df: pd.DataFrame) -> pd.DataFrame:
    """Per session x method: n, RMS of the scored quantity, bias, SD, failures."""
    out = []
    for (c, s, m), g in df.groupby(["circuit", "session", "method"]):
        e = g.e_scored.to_numpy(float)
        out.append(dict(circuit=c, session=s, method=m, n=len(e), rms=rms(e),
                        bias=float(np.mean(e)), sd=float(np.std(e, ddof=1)) if len(e) > 1
                        else np.nan, p90_abs=float(np.quantile(np.abs(e), 0.9)),
                        max_abs=float(np.max(np.abs(e))), failures=int(g.failed.sum())))
    return pd.DataFrame(out)


def circuit_table(st: pd.DataFrame) -> pd.DataFrame:
    """Sessions averaged within circuit (equal weight per session)."""
    return st.groupby(["circuit", "method"], as_index=False).agg(
        rms=("rms", "mean"), sessions=("session", "nunique"), n=("n", "sum"),
        failures=("failures", "sum"))


def circuit_weighted(ct: pd.DataFrame) -> pd.Series:
    """Equal-weight mean over circuits of per-circuit RMS, per method."""
    return ct.groupby("method").rms.mean()


def circuit_boot_diff(ct: pd.DataFrame, cand: str, base: str = "D", n=N_BOOT, seed=SEED):
    """R-boot circuit-cluster percentile CI of the equal-weight mean of (cand - base) RMS.

    The panel is the set of circuits on which EVERY method in ct has a value (complete
    panel), so the same circuit draws serve every comparison. Also reports the
    leave-one-circuit-out (LOCO) sensitivity of the mean difference."""
    p = ct.pivot(index="circuit", columns="method", values="rms").dropna()
    if len(p) == 0:
        return dict(diff=np.nan, lo=np.nan, hi=np.nan, k=0, note="empty panel")
    d = (p[cand] - p[base]).to_numpy()
    rng = np.random.default_rng(seed)
    k = len(d)
    bs = d[rng.integers(0, k, (n, k))].mean(axis=1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    loco = {c: float(np.delete(d, i).mean()) if k > 1 else np.nan
            for i, c in enumerate(p.index)}
    return dict(diff=float(d.mean()), lo=float(lo), hi=float(hi), k=k,
                per_circuit=dict(zip(p.index, d.round(2))), loco_mean_without=loco)


def r_adopt(st_session: pd.DataFrame, fails: pd.DataFrame | None = None) -> dict:
    """R-adopt on ONE session: simplest of {K0,K1b,K1c} within 1 ms of the set's best;
    pass if its RMS is >= 5 ms below frozen D's and its failures <= D's."""
    r = st_session.set_index("method")
    best = min(r.loc[m, "rms"] for m in ADOPT_ORDER)
    choice = next(m for m in ADOPT_ORDER if r.loc[m, "rms"] <= best + 1.0)
    gain = float(r.loc["D", "rms"] - r.loc[choice, "rms"])
    fail_ok = bool(r.loc[choice, "failures"] <= r.loc["D", "failures"])
    return dict(choice=choice, rms_choice=float(r.loc[choice, "rms"]),
                rms_D=float(r.loc["D", "rms"]), gain_ms=gain, failures_ok=fail_ok,
                passed=bool(gain >= 5.0 and fail_ok))


def _slope(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    vx = np.var(x)
    if not vx > 0:
        return np.nan
    return float(np.cov(x, y, bias=True)[0, 1] / vx)


def driver_boot(df: pd.DataFrame, stat, n=N_BOOT, seed=SEED):
    """R-boot driver-cluster percentile CI; undefined resamples discarded and counted."""
    groups = [g for _, g in df.groupby("driver")]
    rng = np.random.default_rng(seed)
    vals, disc = [], 0
    for _ in range(n):
        pick = pd.concat([groups[i] for i in rng.integers(0, len(groups), len(groups))])
        v = stat(pick)
        if np.isfinite(v):
            vals.append(v)
        else:
            disc += 1
    if not vals:
        return np.nan, np.nan, disc / n
    lo, hi = np.percentile(vals, [2.5, 97.5])
    return float(lo), float(hi), disc / n


def r_mech_session(m1: pd.DataFrame, m3: pd.DataFrame) -> dict:
    """R-mech for one session.

    m1 columns: driver, lap_number, line, resp (C point error, ms), tau (ms), comp (ms)
    m3 columns: driver, lap_number, line, resp (D single-withheld error), pred (ms), lev
    """
    out = {}
    n_missing_comp = int(m1.comp.isna().sum())
    m1 = m1.dropna(subset=["resp", "tau", "comp"])
    out["M1_rows_dropped_missing"] = n_missing_comp
    n_laps = m1[["driver", "lap_number"]].drop_duplicates().shape[0]
    n_drv = m1.driver.nunique()
    sse_p = float(np.sum((m1.resp - m1.tau) ** 2))
    sse_c = float(np.sum((m1.resp - m1.comp) ** 2))
    out["M1_stat"] = 1.0 - sse_p / sse_c if sse_c > 0 else np.nan
    out["M1_pass"] = bool(out["M1_stat"] >= 0.25)
    out["M2_slope"] = _slope(m1.tau, m1.resp)
    lo, hi, disc = driver_boot(m1, lambda d: _slope(d.tau, d.resp))
    out.update(M2_lo=lo, M2_hi=hi, M2_discarded=disc,
               M2_pass=bool(np.isfinite(lo) and lo >= 0.5 and hi <= 1.5))
    m3f = m3[np.abs(m3.lev) >= 0.15]
    out["M3_n"] = int(len(m3f))
    if len(m3f) >= 3 and m3f.driver.nunique() >= 2:
        out["M3_slope"] = _slope(m3f.pred, m3f.resp)
        lo3, hi3, d3 = driver_boot(m3f, lambda d: _slope(d.pred, d.resp))
        out.update(M3_lo=lo3, M3_hi=hi3, M3_discarded=d3,
                   M3_pass=bool(np.isfinite(lo3) and lo3 >= 0.5 and hi3 <= 1.5
                                and d3 <= 0.05))
    else:
        out.update(M3_slope=np.nan, M3_pass=False)
    inconclusive = n_laps < 30 or n_drv < 8 or disc > 0.05
    out.update(n_laps=n_laps, n_drivers=n_drv)
    out["outcome"] = ("inconclusive" if inconclusive else
                      "supported" if (out["M1_pass"] and out["M2_pass"]) else "not supported")
    return out


def r_mech_overall(outcomes: list[str]) -> str:
    """'supported' needs >= 2 sessions (the two development sessions), all supported."""
    if len(outcomes) >= 2 and all(o == "supported" for o in outcomes):
        return "supported"
    if any(o == "not supported" for o in outcomes):
        return "not supported"
    return "inconclusive"
