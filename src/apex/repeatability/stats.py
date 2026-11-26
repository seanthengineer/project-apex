"""Within- versus between-driver statistics with the LAP as the unit of replication.

Definitions (docs/research/m05/protocol.md, section 5). A = first driver, B = second.
  delta            median(A) - median(B)
  s_w              pooled within-driver standard deviation (df = n_A + n_B - 2); descriptive
  separation       +1 if every A lap lies above every B lap, -1 if every A lap lies below,
                   0 otherwise. Interval-valued observations (event brackets [lo, hi]) are
                   compared conservatively: +1 needs min(lo_A) > max(hi_B).
  p_separation     exact probability of complete separation in either direction when the
                   n_A + n_B lap labels are exchangeable: 2 / C(n_A + n_B, n_A). A reference
                   value: laps within a session are not truly exchangeable.
  loo_stable       the sign of delta survives removing any single lap of either driver.
A telemetry sample is never an observation here; one lap contributes one value.
"""

from __future__ import annotations

from math import comb

import numpy as np
import pandas as pd

MIN_PER_DRIVER = 2


def _clean(v, lo=None, hi=None):
    v = np.asarray(v, dtype=float)
    lo = v if lo is None else np.asarray(lo, dtype=float)
    hi = v if hi is None else np.asarray(hi, dtype=float)
    ok = np.isfinite(v) & np.isfinite(lo) & np.isfinite(hi)
    return v[ok], lo[ok], hi[ok]


def separation(a_lo, a_hi, b_lo, b_hi) -> int:
    """+1 / -1 / 0 as defined above (inputs already cleaned, non-empty)."""
    if np.min(a_lo) > np.max(b_hi):
        return 1
    if np.max(a_hi) < np.min(b_lo):
        return -1
    return 0


def p_separation(n_a: int, n_b: int) -> float:
    if n_a < 1 or n_b < 1:
        return np.nan
    return min(1.0, 2.0 / comb(n_a + n_b, n_a))


def pooled_sd(a, b) -> float:
    a, b = np.asarray(a, float), np.asarray(b, float)
    df = len(a) + len(b) - 2
    if df < 1:
        return np.nan
    ss = ((a - a.mean()) ** 2).sum() + ((b - b.mean()) ** 2).sum()
    return float(np.sqrt(ss / df))


def loo_stable(a, b) -> bool:
    """Sign of median(a) - median(b) is unchanged (and non-zero) after dropping any one lap."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    s0 = np.sign(np.median(a) - np.median(b))
    if s0 == 0 or len(a) < 2 or len(b) < 2:
        return False
    for i in range(len(a)):
        if np.sign(np.median(np.delete(a, i)) - np.median(b)) != s0:
            return False
    for j in range(len(b)):
        if np.sign(np.median(a) - np.median(np.delete(b, j))) != s0:
            return False
    return True


def summary(v) -> dict:
    v = np.asarray(v, float)
    v = v[np.isfinite(v)]
    if len(v) == 0:
        return dict(n=0, median=np.nan, min=np.nan, max=np.nan, range=np.nan, iqr=np.nan)
    q = np.percentile(v, [25, 75]) if len(v) >= 5 else (np.nan, np.nan)
    return dict(n=int(len(v)), median=float(np.median(v)), min=float(v.min()),
                max=float(v.max()), range=float(np.ptp(v)), iqr=float(q[1] - q[0]))


def contrast(a, b, a_lo=None, a_hi=None, b_lo=None, b_hi=None) -> dict:
    """Between-driver contrast of one descriptor (A minus B). NaN laps are dropped."""
    av, alo, ahi = _clean(a, a_lo, a_hi)
    bv, blo, bhi = _clean(b, b_lo, b_hi)
    sa, sb = summary(av), summary(bv)
    out = {f"{k}_a": v for k, v in sa.items()} | {f"{k}_b": v for k, v in sb.items()}
    if len(av) < MIN_PER_DRIVER or len(bv) < MIN_PER_DRIVER:
        return out | dict(delta=np.nan, s_w=np.nan, ratio=np.nan, separation=np.nan,
                          p_separation=np.nan, loo_stable=False, status="too few laps")
    delta = sa["median"] - sb["median"]
    sw = pooled_sd(av, bv)
    return out | dict(delta=float(delta), s_w=sw,
                      ratio=float(abs(delta) / sw) if sw > 0 else np.inf,
                      separation=separation(alo, ahi, blo, bhi),
                      p_separation=p_separation(len(av), len(bv)),
                      loo_stable=loo_stable(av, bv), status="ok")


def contrast_table(long: pd.DataFrame, descriptors: dict, *, drivers, group_cols=("zone_id",
                   "method"), driver_col="driver") -> pd.DataFrame:
    """Contrasts for every descriptor and group.

    descriptors: name -> (value_col, lo_col or None, hi_col or None).
    """
    a_d, b_d = drivers
    rows = []
    for keys, g in long.groupby(list(group_cols), sort=True):
        keys = keys if isinstance(keys, tuple) else (keys,)
        A, B = g[g[driver_col] == a_d], g[g[driver_col] == b_d]
        for name, (col, lo, hi) in descriptors.items():
            if col not in g:
                continue
            c = contrast(A[col], B[col], A[lo] if lo else None, A[hi] if hi else None,
                         B[lo] if lo else None, B[hi] if hi else None)
            rows.append(dict(zip(group_cols, keys)) | dict(descriptor=name) | c)
    return pd.DataFrame(rows)


def verdicts(ct: pd.DataFrame, *, station_descriptors=(), method_col="method",
             primary="D", key_cols=("zone_id", "descriptor"), min_abs: dict | None = None,
             required_methods: int | None = None) -> pd.DataFrame:
    """One verdict per descriptor and zone, combining methods.

    'exceeds'      separated in the same direction under every method present (station
                   descriptors) or under the primary method (others), LOO-stable under the
                   primary, and |delta| >= min_abs[descriptor] when given
    'overlapping'  otherwise ('too few laps' if the primary has no valid contrast)
    'unsupported'  (only with required_methods, M05 correction 26 Nov 2026) a station
                   descriptor for which fewer than required_methods methods have a valid
                   contrast: an all-method statement cannot be made either way
    """
    min_abs = min_abs or {}
    rows = []
    for keys, g in ct.groupby(list(key_cols), sort=True):
        prim = g[g[method_col] == primary]
        if prim.empty or prim["status"].iloc[0] != "ok":
            rows.append(dict(zip(key_cols, keys)) | dict(verdict="too few laps"))
            continue
        p = prim.iloc[0]
        desc = keys[list(key_cols).index("descriptor")]
        use = g if desc in station_descriptors else prim
        n_ok = int((use["status"] == "ok").sum())
        if (required_methods is not None and desc in station_descriptors
                and n_ok < required_methods):
            rows.append(dict(zip(key_cols, keys)) | dict(
                verdict="unsupported", direction=0, delta=p["delta"], s_w=p["s_w"],
                ratio=p["ratio"], n_a=p["n_a"], n_b=p["n_b"],
                p_separation=p["p_separation"], loo_stable=bool(p["loo_stable"]),
                methods_separated=int(np.sum(use["separation"].fillna(0) != 0)),
                methods=len(use), methods_supported=n_ok,
                delta_min_methods=float(use["delta"].min()),
                delta_max_methods=float(use["delta"].max())))
            continue
        seps = use["separation"].to_numpy(float)
        same = bool(np.all(seps == seps[0]) and seps[0] != 0)
        big = abs(p["delta"]) >= min_abs.get(desc, 0.0)
        verdict = "exceeds" if (same and bool(p["loo_stable"]) and big) else "overlapping"
        rows.append(dict(zip(key_cols, keys)) | dict(
            verdict=verdict, direction=int(seps[0]) if same else 0, delta=p["delta"],
            s_w=p["s_w"], ratio=p["ratio"], n_a=p["n_a"], n_b=p["n_b"],
            p_separation=p["p_separation"], loo_stable=bool(p["loo_stable"]),
            methods_separated=int(np.sum(seps != 0)), methods=len(seps),
            **({"methods_supported": n_ok} if required_methods is not None else {}),
            delta_min_methods=float(use["delta"].min()),
            delta_max_methods=float(use["delta"].max())))
    return pd.DataFrame(rows)


def stratified_signs(long: pd.DataFrame, value_col: str, *, drivers, strata_col="segment",
                     min_per_driver=2) -> dict:
    """Sign of median(A) - median(B) within each stratum with enough laps of both drivers."""
    a_d, b_d = drivers
    out = {}
    for s, g in long.groupby(strata_col, sort=True):
        a = g.loc[g["driver"] == a_d, value_col].dropna()
        b = g.loc[g["driver"] == b_d, value_col].dropna()
        if len(a) >= min_per_driver and len(b) >= min_per_driver:
            out[s] = float(np.median(a) - np.median(b))
    return out


def relabelings(is_a, strata=None) -> np.ndarray:
    """Every assignment of the driver labels to the same laps that keeps the number of A laps
    (within each stratum, if strata are given). Rows: assignments (bool, True = A); the
    observed assignment is one of the rows. Exact enumeration: for 8 + 7 laps there are
    C(15, 7) = 6435 assignments, or 1200 when the Q1 / Q2 / Q3 counts are kept."""
    from itertools import combinations, product

    is_a = np.asarray(is_a, bool)
    strata = np.zeros(len(is_a), int) if strata is None else np.asarray(strata)
    groups = [np.flatnonzero(strata == s) for s in pd.unique(strata)]
    choices = [list(combinations(g, int(is_a[g].sum()))) for g in groups]
    rows = []
    for combo in product(*choices):
        m = np.zeros(len(is_a), bool)
        for c in combo:
            m[list(c)] = True
        rows.append(m)
    return np.array(rows)


def separation_under(masks, lo, hi) -> np.ndarray:
    """Vectorised `separation` for every relabeling (rows of masks; laps with NaN are
    ignored). Returns +1 / -1 / 0 per row, and 0 where either group has < 2 valid laps."""
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    ok = np.isfinite(lo) & np.isfinite(hi)
    A, B = masks & ok, ~masks & ok
    big = np.inf
    a_lo = np.where(A, lo, big).min(1)
    a_hi = np.where(A, hi, -big).max(1)
    b_lo = np.where(B, lo, big).min(1)
    b_hi = np.where(B, hi, -big).max(1)
    out = np.where(a_lo > b_hi, 1, np.where(a_hi < b_lo, -1, 0))
    enough = (A.sum(1) >= MIN_PER_DRIVER) & (B.sum(1) >= MIN_PER_DRIVER)
    return np.where(enough, out, 0)


def theil_sen(x, y) -> float:
    """Median of pairwise slopes (robust trend); NaN with fewer than two distinct x."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    ok = np.isfinite(x) & np.isfinite(y)
    x, y = x[ok], y[ok]
    sl = [(y[j] - y[i]) / (x[j] - x[i]) for i in range(len(x)) for j in range(i + 1, len(x))
          if x[j] != x[i]]
    return float(np.median(sl)) if sl else np.nan


def spearman(x, y) -> float:
    x, y = pd.Series(x, dtype=float), pd.Series(y, dtype=float)
    ok = x.notna() & y.notna()
    if ok.sum() < 3:
        return np.nan
    rx, ry = x[ok].rank(), y[ok].rank()
    if rx.std() == 0 or ry.std() == 0:
        return np.nan
    return float(np.corrcoef(rx, ry)[0, 1])
