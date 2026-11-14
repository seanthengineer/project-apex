"""Was a lap exposed to a local yellow flag? (marshal-sector timing check)

Race control announces sector flags ("YELLOW IN TRACK SECTOR 5", "CLEAR IN TRACK SECTOR 5")
with whole-second UTC times. This module turns them into flag intervals per marshal sector
on the session clock and asks whether a registered lap was inside that sector's station
span during the interval (with a time margin covering the whole-second resolution).
A "not exposed" result means the car was not in the (widened) sector while it was flagged;
it says nothing about driver behaviour.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

FLAG_ON = ("YELLOW", "DOUBLE YELLOW")


def sector_flag_intervals(rc: pd.DataFrame, *, session_end_s: float | None = None
                          ) -> pd.DataFrame:
    """rc columns: session_time_s, flag, scope, sector. Returns sector, flag, on_s, off_s."""
    m = rc[(rc["scope"].str.upper() == "SECTOR") & rc["sector"].notna()]
    m = m.sort_values("session_time_s", kind="stable")
    open_, rows = {}, []
    for r in m.itertuples(index=False):
        sec, flag = int(r.sector), str(r.flag).upper()
        if flag in FLAG_ON:
            if sec not in open_:
                open_[sec] = (float(r.session_time_s), flag)
            elif flag == "DOUBLE YELLOW":
                open_[sec] = (open_[sec][0], flag)
        elif flag == "CLEAR" and sec in open_:
            on, f = open_.pop(sec)
            rows.append(dict(sector=sec, flag=f, on_s=on, off_s=float(r.session_time_s)))
    for sec, (on, f) in open_.items():
        rows.append(dict(sector=sec, flag=f, on_s=on,
                         off_s=float(session_end_s) if session_end_s is not None else np.inf))
    return pd.DataFrame(rows, columns=["sector", "flag", "on_s", "off_s"])


def span_passage(track, start_m: float, end_m: float, length: float):
    """(t_in, t_out) of the lap through [start_m, end_m], trying the span shifted by
    0 and +/- length; None if the reconstructed track never covers it."""
    for shift in (0.0, length, -length):
        a, b = start_m + shift, end_m + shift
        lo, hi = max(a, track._sig_mono[0]), min(b, track._sig_mono[-1])
        if hi > lo:
            t = track.time_at(np.array([lo, hi]))
            return float(t[0]), float(t[1])
    return None


def exposure_table(track, spans: pd.DataFrame, intervals: pd.DataFrame, length: float, *,
                   margin_s: float = 1.0, driver: str = "") -> pd.DataFrame:
    """One row per flag interval: when the lap was in the flagged sector and the overlap."""
    rows = []
    for r in intervals.itertuples(index=False):
        sp = spans[spans["number"] == int(r.sector)]
        if sp.empty:
            rows.append(dict(driver=driver, sector=int(r.sector), status="sector not mapped"))
            continue
        sp = sp.iloc[0]
        p = span_passage(track, sp.start_m, sp.end_m, length)
        on, off = r.on_s - margin_s, r.off_s + margin_s
        if p is None:
            rows.append(dict(driver=driver, sector=int(r.sector), flag=r.flag, on_s=r.on_s,
                             off_s=r.off_s, status="lap does not cover sector"))
            continue
        overlap = max(0.0, min(p[1], off) - max(p[0], on))
        gap = 0.0 if overlap > 0 else min(abs(p[0] - off), abs(on - p[1]))
        rows.append(dict(driver=driver, sector=int(r.sector), flag=r.flag, on_s=r.on_s,
                         off_s=r.off_s, span_start_m=sp.start_m, span_end_m=sp.end_m,
                         t_in=p[0], t_out=p[1], overlap_s=overlap,
                         clearance_s=gap, exposed=overlap > 0,
                         status="exposed" if overlap > 0 else "not exposed"))
    return pd.DataFrame(rows)


def _merge(intervals):
    out = []
    for a, b in sorted(intervals):
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [(float(a), float(b)) for a, b in out]


def exposure_summary(exposure: pd.DataFrame) -> dict:
    """Condense exposure tables (any number of laps, `driver` column) for captions.

    Returns {"exposed": {driver: {"sectors": [(sector, flag), ...], "spans_m": [(a, b), ...]}},
    "clearance_s": {driver: smallest clearance among not-exposed rows}, "n_intervals": int}.
    Spans are the merged (widened) marshal-sector envelopes on the station axis; they may
    run past the finish line (end > lap length). Rows without a mapped or covered sector are
    ignored here and stay visible in the full table.
    """
    if exposure is None or exposure.empty or "exposed" not in exposure:
        return {"exposed": {}, "clearance_s": {}, "n_intervals": 0}
    e = exposure[exposure["exposed"].notna()].copy()
    e["exposed"] = e["exposed"].astype(bool)
    exposed, clear = {}, {}
    for drv, g in e.groupby("driver", sort=False):
        hit = g[g["exposed"]].sort_values("sector", kind="stable")
        if len(hit):
            exposed[drv] = dict(
                sectors=[(int(r.sector), str(r.flag)) for r in hit.itertuples(index=False)],
                spans_m=_merge(zip(hit["span_start_m"], hit["span_end_m"])))
        miss = g[~g["exposed"]]
        if len(miss):
            clear[drv] = float(miss["clearance_s"].min())
    return {"exposed": exposed, "clearance_s": clear, "n_intervals": int(len(e))}
