"""On-track conditions as context, separated from measurement failures (M07 final corrections).

Owner decision, 28 November 2026: a red flag, a yellow flag or wet weather is contextual
evidence. It does not by itself downgrade an otherwise valid comparison. Four questions are kept
apart:

  1. Did the official result and its deciding laps remain valid?  (engine.lap_evidence_reasons:
     a deciding lap overlapping a suspension, deleted or unidentified is still rejected.)
  2. Did the telemetry support the measurements?  (cleaning, gaps, coverage: unchanged.)
  3. Did the event demonstrably affect a driver's opportunity to set another lap?
     (red_flag_timeline: what happened, in order, without claiming an improvement.)
  4. Did the event affect a particular corner or interpretation?  (flag_regions: the zones a
     flagged marshal sector overlaps, on the lap that passed it; conditions: compounds and
     rainfall during each lap.)

Everything here is reported as notes and per-zone annotations; nothing is suppressed.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from apex.comparison.contracts import Reason
from apex.qualifying.numbers import car_number

WET_COMPOUNDS = ("INTERMEDIATE", "WET")


def _compound(x):
    c = "" if x is None or (isinstance(x, float) and np.isnan(x)) else str(x).strip().upper()
    return None if c in ("", "NAN", "NONE", "UNKNOWN") else c


def _t(x) -> str:
    return pd.Timestamp(x).strftime("%H:%M:%S UTC")


# ------------------------------------------------------------------ 3. red flags
def red_flag_timeline(b, disc) -> tuple[pd.DataFrame, list[Reason]]:
    """Each red-flag suspension of the battle segment against the two drivers' laps.

    For every suspension [aborted, resumed]: whether each deciding lap was completed before
    the flag or after the restart; which lap, if any, each battle driver had started but not
    finished when the flag was shown (an interrupted attempt); and how many laps each driver
    started after the restart. The sequence is reported; no claim is made that an interrupted
    attempt would have improved the driver's time."""
    w = disc.windows.get(b.segment, {})
    sus = list(zip(w.get("suspended_utc", []), w.get("resumed_utc", [])))
    rows, reasons = [], []
    if not sus:
        return pd.DataFrame(rows), reasons
    audit = disc.audit
    for k, (ab, re_) in enumerate(sus, start=1):
        restarted = re_ is not None and pd.notna(re_)
        parts = [f"{b.segment} red flag {k} at {_t(ab)}"
                 + (f", restarted {_t(re_)}" if restarted else ", not restarted")]
        interrupted = []
        for side in ("a", "b"):
            lap = getattr(b, f"lap_{side}")
            who = getattr(b, f"driver_{side}")
            num = getattr(b, f"number_{side}")
            if lap is None or lap.lap_end_utc is None:
                continue
            when = ("before the red flag" if lap.lap_end_utc <= ab else
                    "after the restart" if restarted and lap.lap_start_utc >= re_
                    else "across the suspension")
            mine = audit[audit.driver_number.map(car_number) == car_number(num)]
            timed = {"start_utc", "end_utc"} <= set(mine.columns)
            if timed:
                # laps by time, not by segment label: an attempt cut short has no end time
                # and therefore no segment label (Codex final check)
                lo, hi = w.get("start_utc"), w.get("end_utc")
                keep = mine.start_utc.notna()
                if lo is not None:
                    keep &= mine.start_utc >= lo - pd.Timedelta(5, unit="min")
                if hi is not None:
                    keep &= mine.start_utc <= hi
                mine = mine[keep]
                open_ = mine[(mine.start_utc < ab)
                             & ((mine.end_utc > ab) | mine.end_utc.isna())]
                after = mine[mine.start_utc >= re_] if restarted else mine.iloc[0:0]
                in_progress = ", ".join(str(int(x)) for x in open_.lap_number)
            else:                       # lap times unknown: say so, never guess
                in_progress, after = "", None
            rows.append(dict(suspension=k, aborted_utc=ab, resumed_utc=re_, role=side.upper(),
                             driver=who, deciding_lap=lap.lap_number,
                             deciding_lap_end_utc=lap.lap_end_utc, deciding_lap_completed=when,
                             lap_in_progress=in_progress or None,
                             laps_started_after_restart=None if after is None
                             else int(len(after))))
            parts.append(f"{who}'s deciding lap {lap.lap_number} was completed {when}")
            if in_progress:
                interrupted.append(f"{who} was on lap {in_progress} when the red flag was shown "
                                   f"and started {len(after)} lap(s) after the restart")
        reasons.append(Reason("red_flag_context", "; ".join(parts)))
        if interrupted:
            reasons.append(Reason("red_flag_interrupted_attempt", "; ".join(interrupted)
                                  + ". The official result stands on the laps completed; no "
                                    "claim is made about what an interrupted lap would have "
                                    "achieved"))
    return pd.DataFrame(rows), reasons


# ------------------------------------------------------------------ 4. yellow flags
def flag_regions(exp: pd.DataFrame, zones, length: float) -> pd.DataFrame:
    """One row per zone overlapped by a marshal sector that an exposed lap passed under a flag.

    Spans are the M04 widened marshal-sector spans (previous to next marker), so the marking is
    conservative; a span past the finish line wraps to the start of the lap."""
    cols = ["zone_id", "zone", "driver", "sector", "flag", "span_start_m", "span_end_m"]
    if "exposed" not in exp:
        return pd.DataFrame(columns=cols)
    hits = exp[exp["exposed"].fillna(False).astype(bool)]
    rows = []
    for h in hits.itertuples():
        spans = [(h.span_start_m, h.span_end_m)]
        if h.span_end_m > length:
            spans = [(h.span_start_m, length), (0.0, h.span_end_m - length)]
        if h.span_start_m < 0:
            spans = [(0.0, h.span_end_m), (length + h.span_start_m, length)]
        for z in zones:
            if any(a < z.end_m and z.start_m < c for a, c in spans):
                rows.append(dict(zone_id=z.zone_id, zone=z.name, driver=h.driver,
                                 sector=int(h.sector), flag=h.flag, span_start_m=h.span_start_m,
                                 span_end_m=h.span_end_m))
    return pd.DataFrame(rows, columns=cols).drop_duplicates()


def flag_region_reason(regions: pd.DataFrame, n_zones: int) -> list[Reason]:
    if not len(regions):
        return []
    by = regions.groupby(["driver", "sector", "flag"]).zone.agg(
        lambda z: ", ".join(sorted(set(z))))
    parts = [f"{d}: MS{s} {f} (zones {zs})" for (d, s, f), zs in by.items()]
    nz = regions.zone_id.nunique()
    return [Reason("yellow_flag_regions",
                   "; ".join(parts) + f". Comparisons in these {nz} of {n_zones} zones are not "
                   "like-for-like and are marked in the corner tables; the other zones and the "
                   "official result are unaffected")]


def mark_zones(table: pd.DataFrame, regions: pd.DataFrame) -> pd.DataFrame:
    """Add flag_context (text, empty when unaffected) to a table with a zone_id column."""
    if "zone_id" not in table.columns:
        return table
    if len(regions):
        lab = (regions.assign(t=[f"{r.driver}: MS{r.sector} {r.flag}"
                                 for r in regions.itertuples()])
               .groupby("zone_id").t.agg(lambda x: "; ".join(sorted(set(x)))))
    else:
        lab = pd.Series(dtype=str)
    return table.assign(flag_context=table.zone_id.map(lab).fillna(""))


# ------------------------------------------------------------------ 4. wet conditions
def conditions(laps: dict, weather: pd.DataFrame | None) -> tuple[pd.DataFrame, list[Reason]]:
    """Compound, tyre age and the weather feed's readings during each deciding lap.

    laps: role -> (meta dict, lap start UTC, lap end UTC). Rainfall is the official weather
    feed (FastF1 weather_data), sampled about once a minute; 'reported' means the last sample
    before the lap or a sample inside it said Rainfall=True."""
    rows = []
    for r, (meta, t0, t1) in laps.items():
        rec = dict(role=r, driver=meta.get("driver"), lap=meta.get("lap_number"),
                   compound=_compound(meta.get("compound")),
                   tyre_life=meta.get("tyre_life"), rainfall_reported=None,
                   air_temp_c=None, track_temp_c=None)
        if weather is not None and len(weather) and t0 is not None:
            during = pd.concat([weather[weather.time_utc <= t0].tail(1),
                                weather[(weather.time_utc > t0) & (weather.time_utc <= t1)]])
            if len(during):
                rain = during.rainfall.dropna()
                rec.update(rainfall_reported=None if not len(rain)
                           else bool(rain.astype(bool).any()),
                           air_temp_c=float(np.nanmean(during.air_temp_c)),
                           track_temp_c=float(np.nanmean(during.track_temp_c)))
        rows.append(rec)
    df = pd.DataFrame(rows)
    reasons = []
    if not len(df):
        return df, reasons
    wet = df.compound.isin(WET_COMPOUNDS)
    rain = df.rainfall_reported.fillna(False).astype(bool)
    if wet.any() or rain.any():
        reasons.append(Reason("wet_conditions", "; ".join(
            f"{x.driver} lap {x.lap} on "
            + (x.compound if isinstance(x.compound, str) else "an unknown compound")
            + (", rainfall reported" if x.rainfall_reported else "")
            for x in df.itertuples()) + ". Weather does not invalidate the telemetry; speeds "
            "and events compare laps driven in these conditions"))
    if len(df) == 2 and df.compound.notna().all() and df.compound.nunique() == 2 \
            and wet.any():
        reasons.append(Reason("tyre_compounds_differ",
                              f"{df.driver.iloc[0]} on {df.compound.iloc[0]}, "
                              f"{df.driver.iloc[1]} on {df.compound.iloc[1]}: a speed or event "
                              "difference is not a like-for-like comparison of driving"))
    return df, reasons
