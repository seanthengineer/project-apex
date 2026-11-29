"""Official qualifying classification: exact-duration parsing, normalisation,
cross-source comparison and independent segment ranking.

All durations are integer milliseconds. Official F1 timing is published to 1 ms; parsing
never goes through binary floating point, so a margin of 1 ms stays exactly 1 ms.

Normalised classification table (one row per classified entry):
    driver          str   three-letter code
    driver_number   str   car number (stable key across sources)
    team            str
    position        Int64 official final qualifying position (not the starting grid)
    status          str   provider status text, may be empty
    <SEG>_ms        Int64 official best time in segment SEG (e.g. Q1_ms), <NA> if none
    <SEG>_set_utc   datetime64[ns, UTC], optional: when that time was set (tie-break evidence)
"""

from __future__ import annotations

import datetime as dt
import re
from collections.abc import Iterable, Mapping

import numpy as np
import pandas as pd
from apex.qualifying.numbers import car_number

_TIME_RE = re.compile(r"^\s*(?:(\d+):)?(\d{1,2})\.(\d{3})\s*$")
REQUIRED = ("driver", "driver_number", "team", "position")


def duration_to_ms(value) -> int | None:
    """Exact conversion of a lap duration to integer milliseconds.

    Accepts pandas/datetime timedeltas, 'M:SS.mmm' or 'SS.mmm' strings and integers (already
    ms). Missing values give None. Floats are rejected: seconds as binary floats are not exact.
    Sub-millisecond residues raise ValueError rather than being rounded silently.
    """
    if value is None or value is pd.NaT:
        return None
    if isinstance(value, str):
        if not value.strip():
            return None
        m = _TIME_RE.match(value)
        if not m:
            raise ValueError(f"unrecognised lap time {value!r}")
        minutes = int(m.group(1) or 0)
        return (minutes * 60 + int(m.group(2))) * 1000 + int(m.group(3))
    if isinstance(value, (bool, np.bool_)):
        raise TypeError("boolean is not a duration")
    # timedelta first: np.timedelta64 is a subclass of np.integer
    if isinstance(value, (pd.Timedelta, dt.timedelta, np.timedelta64)):
        td = pd.Timedelta(value)
        if pd.isna(td):
            return None
        ns = int(td.value)
        if ns % 1_000_000:
            raise ValueError(f"{value!r} is not a whole number of milliseconds")
        return ns // 1_000_000
    if isinstance(value, (int, np.integer)):
        return int(value)
    if isinstance(value, (float, np.floating)):
        if np.isnan(value):
            return None
        raise TypeError("float durations are not exact; pass a timedelta, string or integer ms")
    if pd.isna(value):
        return None
    raise TypeError(f"unsupported duration type {type(value).__name__}")


def format_ms(ms: int | None) -> str:
    """'1:43.615' style formatting of integer milliseconds."""
    if ms is None or pd.isna(ms):
        return "no time"
    ms = int(ms)
    sign = "-" if ms < 0 else ""
    ms = abs(ms)
    m, rem = divmod(ms, 60_000)
    s, f = divmod(rem, 1000)
    return f"{sign}{m}:{s:02d}.{f:03d}" if m else f"{sign}{s}.{f:03d}"


def _ms_series(col: pd.Series) -> pd.Series:
    return pd.array([duration_to_ms(v) for v in col], dtype="Int64")


def _int_ms_series(col: pd.Series) -> pd.Series:
    """Integer-millisecond column. pandas stores integers with missing values as float64,
    which is exact below 2**53; non-integral values are rejected, never rounded."""
    num = pd.to_numeric(col, errors="raise")
    vals = num.dropna()
    if len(vals) and not (vals == vals.round()).all():
        raise ValueError(f"non-integer millisecond values in {col.name}")
    return pd.array(num.round().astype("Int64"), dtype="Int64")


def normalize_classification(df: pd.DataFrame, segments: Iterable[str]) -> pd.DataFrame:
    """Validate and normalise an official classification table (see module docstring).

    Segment times may be given as columns named SEG (timedelta/str) or SEG_ms (int).
    """
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise ValueError(f"classification is missing columns {missing}")
    out = pd.DataFrame({
        "driver": df["driver"].astype(str).to_numpy(),
        "driver_number": df["driver_number"].map(car_number).to_numpy(),
        "team": df["team"].astype(str).to_numpy(),
        "position": pd.array(pd.to_numeric(df["position"], errors="coerce"), dtype="Int64"),
        "status": (df["status"].fillna("").astype(str).to_numpy() if "status" in df.columns
                   else np.full(len(df), "", dtype=object)),
    })
    for seg in segments:
        if f"{seg}_ms" in df.columns:
            out[f"{seg}_ms"] = _int_ms_series(df[f"{seg}_ms"])
        elif seg in df.columns:
            out[f"{seg}_ms"] = _ms_series(df[seg])
        else:
            raise ValueError(f"classification has no column for segment {seg}")
        if f"{seg}_set_utc" in df.columns:
            out[f"{seg}_set_utc"] = pd.to_datetime(df[f"{seg}_set_utc"], utc=True).to_numpy()
    for key in ("driver", "driver_number"):
        dup = out[key][out[key].duplicated()].tolist()
        if dup:
            raise ValueError(f"duplicate {key} in classification: {dup}")
    pos = out["position"].dropna()
    if pos.duplicated().any():
        raise ValueError(f"duplicate official positions: {sorted(pos[pos.duplicated()].tolist())}")
    return out.sort_values("position", na_position="last", kind="stable").reset_index(drop=True)


def classification_from_fia_transcription(df: pd.DataFrame, *, local_date: str,
                                          gmt_offset: pd.Timedelta,
                                          segments: Iterable[str] = ("Q1", "Q2", "Q3"),
                                          team_column: str = "entrant") -> pd.DataFrame:
    """Normalise a transcribed FIA classification (data/reference/fia/*.csv format).

    Set times are printed as circuit local time of day to the second; they are converted to
    UTC on `local_date` (YYYY-MM-DD) using `gmt_offset`. A printed time of day is truncated
    or rounded to the second by the timing provider, so it is evidence to about +/-1 s.
    """
    segments = tuple(segments)
    raw = pd.DataFrame({"driver": df["driver"], "driver_number": df["driver_number"],
                        "team": df[team_column], "position": df["position"]})
    day = pd.Timestamp(local_date)
    for seg in segments:
        low = seg.lower()
        raw[seg] = df[low].where(df[low].notna(), None)
        sets = []
        for v in df.get(f"{low}_set_local", pd.Series([None] * len(df))):
            if v is None or pd.isna(v) or not str(v).strip():
                sets.append(pd.NaT)
            else:
                h, m, s = (int(x) for x in str(v).split(":"))
                local = day + pd.Timedelta(h * 3600 + m * 60 + s, unit="s")
                sets.append((local - gmt_offset).tz_localize("UTC"))
        raw[f"{seg}_set_utc"] = pd.to_datetime(sets, utc=True)
    return normalize_classification(raw, segments)


def compare_classifications(primary: pd.DataFrame, reference: pd.DataFrame,
                            segments: Iterable[str], key: str = "driver_number") -> pd.DataFrame:
    """Field-by-field comparison of two normalised classifications (all fields, not only
    disagreements), keyed on car number. Missing entries are reported as disagreements."""
    fields = ["position"] + [f"{s}_ms" for s in segments]
    a, b = primary.set_index(key), reference.set_index(key)
    rows = []
    for k in sorted(set(a.index) | set(b.index), key=lambda x: (len(x), x)):
        drv = a.loc[k, "driver"] if k in a.index else b.loc[k, "driver"]
        for f in fields:
            va = a.loc[k, f] if k in a.index else pd.NA
            vb = b.loc[k, f] if k in b.index else pd.NA
            na_a, na_b = pd.isna(va), pd.isna(vb)
            agree = bool(na_a and na_b) or (not na_a and not na_b and int(va) == int(vb))
            rows.append({key: k, "driver": drv, "field": f,
                         "primary": None if na_a else int(va),
                         "reference": None if na_b else int(vb), "agree": agree})
    return pd.DataFrame(rows)


NO_TIME_CATEGORIES = ("A", "B", "C")  # B2.4.3(a)(v): flying lap started / left pits / stayed


def rank_segment(table: pd.DataFrame, segment: str, participants: Iterable[str],
                 set_times: Mapping[str, pd.Timestamp] | None = None, *,
                 previous_rank: Mapping[str, int] | None = None,
                 no_time_category: Mapping[str, str] | None = None) -> pd.DataFrame:
    """Rank one segment independently, using only that segment's official times.

    Rules: FIA 2026 F1 Sporting Regulations, Section B, Issue 08 (05 Aug 2026), Art. B2.4.3.

    participants: car numbers of the drivers taking part in this segment.
    set_times: optional car number -> UTC time the official time was set; used only to apply
        the identical-time rule. A `<segment>_set_utc` column in `table` is used otherwise.
    previous_rank: car number -> rank in the previous segment. None means this is the first
        segment (Q1), where Art. B2.4.3(a)(v) does not apply.
    no_time_category: car number -> 'A' (started a flying lap), 'B' (left the pits but did not
        start a flying lap) or 'C' (did not leave the pits), for drivers without a time.

    Ordering:
      1. timed drivers by official time (integer ms);
      2. identical times (B2.4.3(a)(iv)) by who set the time first, if every tied driver's set
         time is known and distinct (tie_resolution='set_time'); otherwise by official position
         (tie_resolution='official_order', flagged for review);
      3. drivers without a time, after all timed drivers:
         - one such driver: tie_resolution='no_time';
         - several, in Q2/Q3, with every category and previous rank known: B2.4.3(a)(v), i.e.
           category A, then B, then C, each in previous-period order ('no_time_rule_v');
         - several, otherwise (categories unknown, or Q1 where such drivers are unclassified
           under B2.4.3(b) and ordered by an earlier lap-time classification session this
           package does not load): official-position order ('no_time_official_order').
    gap_to_previous_ms is the exact difference to the previous timed driver (0 for a tie).
    """
    parts = list(participants)
    t = table.set_index("driver_number")
    unknown = [p for p in parts if p not in t.index]
    if unknown:
        raise KeyError(f"participants not in classification: {unknown}")
    sub = t.loc[parts].copy()
    sub["time_ms"] = sub[f"{segment}_ms"]
    st = {}
    if set_times is not None:
        st = {k: pd.Timestamp(v) for k, v in set_times.items() if v is not None and pd.notna(v)}
    elif f"{segment}_set_utc" in sub.columns:
        st = {k: pd.Timestamp(v) for k, v in sub[f"{segment}_set_utc"].items() if pd.notna(v)}
    sub["set_utc"] = [st.get(k, pd.NaT) for k in sub.index]
    pos_key = sub["position"].astype("Float64").fillna(np.inf)

    timed = sub[sub["time_ms"].notna()]
    untimed = sub[sub["time_ms"].isna()]
    order: list[tuple[str, str, int]] = []  # (car, resolution, tie group size)
    for _, grp in timed.groupby("time_ms", sort=True):
        if len(grp) == 1:
            order.append((grp.index[0], "none", 1))
            continue
        sets = grp["set_utc"]
        if sets.notna().all() and not sets.duplicated().any():
            ordered, how = sets.sort_values().index, "set_time"
        else:
            ordered, how = pos_key.loc[grp.index].sort_values(kind="stable").index, "official_order"
        order += [(k, how, len(grp)) for k in ordered]
    cats = dict(no_time_category or {})
    prev_r = dict(previous_rank or {})
    bad = {v for v in cats.values()} - set(NO_TIME_CATEGORIES)
    if bad:
        raise ValueError(f"unknown no-time categories {sorted(bad)}")
    keys = list(untimed.index)
    if len(keys) == 1:
        order.append((keys[0], "no_time", 1))
    elif keys:
        rule_v = (previous_rank is not None and all(k in cats for k in keys)
                  and all(k in prev_r for k in keys))
        if rule_v:
            ordered = sorted(keys, key=lambda k: (NO_TIME_CATEGORIES.index(cats[k]), prev_r[k]))
            how = "no_time_rule_v"
        else:
            ordered = list(pos_key.loc[keys].sort_values(kind="stable").index)
            how = "no_time_official_order"
        order += [(k, how, len(keys)) for k in ordered]

    rows, prev = [], None
    for rank, (k, how, size) in enumerate(order, start=1):
        r = sub.loc[k]
        tm = None if pd.isna(r["time_ms"]) else int(r["time_ms"])
        gap = None if tm is None or prev is None else tm - prev
        rows.append({"segment": segment, "segment_rank": rank, "driver": r["driver"],
                     "driver_number": k, "team": r["team"], "time_ms": tm,
                     "timed": tm is not None, "official_position": r["position"],
                     "set_utc": r["set_utc"], "tie_group_size": size, "tie_resolution": how,
                     "no_time_category": cats.get(k) if tm is None else None,
                     "gap_to_previous_ms": gap})
        if tm is not None:
            prev = tm
    out = pd.DataFrame(rows)
    out["time_ms"] = pd.array(out["time_ms"], dtype="Int64")
    out["gap_to_previous_ms"] = pd.array(out["gap_to_previous_ms"], dtype="Int64")
    out["official_position"] = pd.array(out["official_position"], dtype="Int64")
    return out
