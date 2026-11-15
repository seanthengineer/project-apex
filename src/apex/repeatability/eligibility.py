"""Lap eligibility, comparability strata and the M05 feasibility gate.

Pure pandas: the per-lap facts (identity, timing, flags, telemetry quality, segment) are
assembled by a FastF1-facing script; this module only applies the pre-specified rules of
docs/research/m05/protocol.md and records every exclusion with its reason.

Rules (protocol section 2), applied per lap in order; a lap keeps every failing reason:
  R1 identity      lap time and three sectors present, sectors sum to the lap time (ms)
  R2 validity      not deleted (provider or race control), IsAccurate
  R3 running       not a pit-in / pit-out lap
  R4 push pace     lap time <= pace_ratio x the driver's fastest lap passing R1-R3
  R5 track status  no red / SC / VSC code; a yellow code only if the lap was not exposed
  R6 telemetry     timing events and position samples present, no zero rows,
                   largest car-sample gap <= max_gap_s
  R7 incidents     no race-control incident naming the driver during the lap
  R8 compound      primary cohort = the driver's majority compound among laps passing R1-R7
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

BLOCKING_STATUS = {"4": "safety car", "5": "red flag", "6": "VSC", "7": "VSC ending"}
REQUIRED = ("driver", "lap_number", "lap_time_ms", "sector1_ms", "sector2_ms", "sector3_ms",
            "deleted", "is_accurate", "pit_in", "pit_out", "track_status", "flag_exposed",
            "timing_issues", "max_car_gap_s", "incident", "compound", "segment")


@dataclass(frozen=True)
class FeasibilityCriteria:
    """Protocol section 4 (fixed before the audit)."""
    study_min_laps: int = 5          # per driver, same compound
    stratum_min_laps: int = 2        # per driver within a common segment
    study_min_segments: int = 2      # common segments meeting stratum_min_laps
    pilot_min_laps: int = 3          # per driver


def _num(x):
    try:
        return None if x is None or pd.isna(x) else int(x)
    except (TypeError, ValueError):
        return None


def audit_laps(laps: pd.DataFrame, *, pace_ratio: float = 1.03,
               max_gap_s: float = 1.5) -> pd.DataFrame:
    """Return `laps` with columns eligible (bool), push (bool), reasons (str), pace_ratio."""
    missing = [c for c in REQUIRED if c not in laps.columns]
    if missing:
        raise ValueError(f"lap table is missing columns: {missing}")
    df = laps.copy().reset_index(drop=True)
    pre = []          # reasons from rules that do not depend on other laps (R1-R3)
    for r in df.itertuples(index=False):
        why = []
        lt, s = _num(r.lap_time_ms), [_num(r.sector1_ms), _num(r.sector2_ms), _num(r.sector3_ms)]
        if lt is None or any(v is None for v in s):
            why.append("R1 missing lap or sector time")
        elif sum(s) != lt:
            why.append(f"R1 sectors sum to {sum(s)} ms, lap {lt} ms")
        if bool(r.deleted):
            why.append("R2 deleted")
        if not bool(r.is_accurate):
            why.append("R2 not IsAccurate")
        if bool(r.pit_in) or bool(r.pit_out):
            why.append("R3 pit in/out lap")
        pre.append(why)
    df["pre_reasons_"] = pre
    best = (df[df["pre_reasons_"].map(len) == 0].groupby("driver")["lap_time_ms"].min()
            .astype(float))
    reasons, push = [], []
    for r in df.itertuples(index=False):
        why = list(r.pre_reasons_)
        b = best.get(r.driver, np.nan)
        lt = _num(r.lap_time_ms)
        ratio = (lt / b) if (lt is not None and np.isfinite(b)) else np.nan
        is_push = bool(np.isfinite(ratio) and ratio <= pace_ratio)
        if not is_push:
            why.append(f"R4 pace {ratio:.3f} > {pace_ratio:.2f} of own best"
                       if np.isfinite(ratio) else "R4 no reference pace")
        push.append(is_push)
        codes = set(str(r.track_status or ""))
        block = sorted(BLOCKING_STATUS[c] for c in codes if c in BLOCKING_STATUS)
        if block:
            why.append("R5 " + ", ".join(block))
        if "2" in codes:
            if r.flag_exposed is None or pd.isna(r.flag_exposed):
                why.append("R5 yellow status, exposure not determined")
            elif bool(r.flag_exposed):
                why.append("R5 exposed to a local yellow")
        if r.timing_issues:
            why.append("R6 " + str(r.timing_issues))
        if not np.isfinite(r.max_car_gap_s) or r.max_car_gap_s > max_gap_s:
            why.append(f"R6 car-sample gap {r.max_car_gap_s:.2f} s > {max_gap_s} s")
        if bool(r.incident):
            why.append("R7 incident message during lap")
        reasons.append(why)
    df["pace_ratio"] = [(_num(lt) / best.get(d, np.nan)) if _num(lt) is not None else np.nan
                        for d, lt in zip(df["driver"], df["lap_time_ms"])]
    df["push"] = push
    df["reasons"] = reasons
    # R8: majority compound among laps passing R1-R7, per driver
    ok = df["reasons"].map(len) == 0
    major = df[ok].groupby("driver")["compound"].agg(lambda c: c.value_counts().index[0])
    for i, r in df.iterrows():
        if not r["reasons"] and r["compound"] != major.get(r["driver"]):
            df.at[i, "reasons"] = [f"R8 compound {r['compound']} (majority "
                                   f"{major.get(r['driver'])})"]
    df["eligible"] = df["reasons"].map(len) == 0
    df["reasons"] = df["reasons"].map("; ".join)
    return df.drop(columns="pre_reasons_")


def cohort_counts(audit: pd.DataFrame, drivers) -> pd.DataFrame:
    """Eligible laps per driver and segment (rows: segment incl. 'all')."""
    e = audit[audit["eligible"] & audit["driver"].isin(list(drivers))]
    t = pd.crosstab(e["segment"].fillna("?"), e["driver"]).reindex(columns=list(drivers),
                                                                    fill_value=0)
    t.loc["all"] = t.sum()
    return t


def classify_feasibility(audit: pd.DataFrame, drivers, crit: FeasibilityCriteria =
                         FeasibilityCriteria()) -> dict:
    """Outcome 'A' (study), 'B' (pilot) or 'C' (inadequate) with the evidence used."""
    drivers = list(drivers)
    if len(drivers) != 2:
        raise ValueError("feasibility is defined for exactly two drivers")
    t = cohort_counts(audit, drivers)
    n = {d: int(t.loc["all", d]) for d in drivers}
    segs = [s for s in t.index if s != "all"]
    common = [s for s in segs if all(t.loc[s, d] >= crit.stratum_min_laps for d in drivers)]
    if min(n.values()) < crit.pilot_min_laps:
        outcome, why = "C", (f"fewer than {crit.pilot_min_laps} eligible laps for "
                             f"{[d for d in drivers if n[d] < crit.pilot_min_laps]}")
    elif min(n.values()) >= crit.study_min_laps and len(common) >= crit.study_min_segments:
        outcome, why = "A", (f"each driver >= {crit.study_min_laps} eligible laps and "
                             f"{len(common)} common segments with >= "
                             f"{crit.stratum_min_laps} laps each ({', '.join(common)})")
    else:
        short = [d for d in drivers if n[d] < crit.study_min_laps]
        why = ("pilot: " + (f"fewer than {crit.study_min_laps} laps for {short}; " if short
                            else "") + f"{len(common)} common segment(s) with >= "
               f"{crit.stratum_min_laps} laps each" + (f" ({', '.join(common)})" if common
                                                         else ""))
        outcome = "B"
    return dict(outcome=outcome, reason=why, n=n, common_segments=common,
                counts=t, criteria=crit)
