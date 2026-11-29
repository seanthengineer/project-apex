"""Lap-level evidence: segment assignment, race-control deletions, validity audit and
selection of the lap that set each official segment time.

Normalised lap table (one row per provider lap; produced by an adapter):
    driver, driver_number           str
    lap_number                      int   provider numbering (may differ from race control)
    lap_time_ms                     Int64 <NA> when the provider has no lap time
    start_utc, end_utc              datetime64[ns, UTC] lap start / line crossing at lap end
    provider_deleted                bool  provider's own deletion flag
    provider_deleted_reason         str
    is_accurate                     bool  provider timing-integrity flag (not sporting validity)
    track_status                    str   concatenated track-status codes seen during the lap
    compound, tyre_life, pit_in, pit_out

Validity rule (conservative): a lap is valid for selection only if no matched race-control
deletion stands against it AND the provider does not flag it deleted. Disagreements between
the two sources are reported as conflicts, never silently resolved.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field

import pandas as pd

from apex.qualifying.classification import duration_to_ms
from apex.qualifying.numbers import car_number

TRACK_STATUS = {"1": "green", "2": "yellow", "3": "unused", "4": "safety car", "5": "red flag",
                "6": "VSC deployed", "7": "VSC ending"}

_HEAD = re.compile(r"^CAR (?P<num>\d+(?:\.0+)?) \((?P<drv>[A-Z]{3})\) "
                   r"(?:TIME (?P<time>\d+:\d{2}\.\d{3}) |LAP )?(?P<kind>DELETED|REINSTATED)\b"
                   r"(?P<tail>.*)$")
_TAIL_LAP = re.compile(r"\bLAP (\d+)\b")
_TAIL_CLOCK = re.compile(r"\b(\d{2}):(\d{2}):(\d{2})\b")


def estimate_session_clock(status: pd.DataFrame, messages: pd.DataFrame,
                           max_spread_s: float = 1.5) -> dict:
    """UTC origin of the session clock from events present in both feeds.

    status: columns session_time (Timedelta) and status ('Started', 'Finished', ...).
    messages: race-control columns time_utc and message.
    The k-th 'Started' event is paired with the k-th 'GREEN LIGHT - PIT EXIT OPEN' message and
    the k-th 'Finished' with the k-th 'CHEQUERED FLAG'. Each pair gives utc - session_time;
    the median is the origin. Race-control times are whole seconds, so the origin is evidence
    to about +/-1 s even when the pairs agree more closely. Raises ValueError if fewer than two
    pairs exist or their spread exceeds max_spread_s.
    """
    msgs = messages.sort_values("time_utc")
    pairs = []
    for st, pattern in (("Started", "GREEN LIGHT - PIT EXIT OPEN"),
                        ("Finished", "CHEQUERED FLAG")):
        s_times = status.loc[status["status"] == st, "session_time"].tolist()
        m_times = pd.to_datetime(msgs.loc[msgs["message"].str.strip() == pattern, "time_utc"],
                                 utc=True).tolist()
        pairs += [(st, m, s) for s, m in zip(s_times, m_times)]
    if len(pairs) < 2:
        raise ValueError("fewer than two clock anchor pairs; cannot place laps in UTC")
    offsets = pd.Series([m - pd.Timedelta(s) for _, m, s in pairs])
    spread = (offsets.max() - offsets.min()).total_seconds()
    if spread > max_spread_s:
        raise ValueError(f"clock anchors disagree by {spread:.3f} s")
    origin = offsets.sort_values().iloc[len(offsets) // 2] if len(offsets) % 2 else (
        offsets.sort_values().iloc[len(offsets) // 2 - 1]
        + (offsets.sort_values().iloc[len(offsets) // 2]
           - offsets.sort_values().iloc[len(offsets) // 2 - 1]) / 2)
    return {"origin_utc": origin, "n_pairs": len(pairs), "spread_s": spread,
            "pairs": [(st, m.isoformat(), str(pd.Timedelta(s))) for st, m, s in pairs]}


class SegmentSequenceError(ValueError):
    """The session-status feed does not map onto the expected segments by documented rule."""


@dataclass(frozen=True)
class SegmentWindow:
    """One qualifying segment on the session clock (Timedeltas)."""
    segment: str
    start: pd.Timedelta                 # first 'Started' of the segment
    end: pd.Timedelta                   # its 'Finished' (chequered flag)
    restarts: int = 0                   # 'Started' events after an 'Aborted' (red flag)
    suspended: tuple = ()               # session times of the 'Aborted' events
    resumed: tuple = ()                 # the 'Started' that resumed each suspension

    @property
    def suspensions(self) -> tuple:
        """(aborted, resumed) session-time intervals during which the segment was stopped."""
        return tuple(zip(self.suspended, self.resumed))

    @property
    def interrupted(self) -> bool:
        return self.restarts > 0


def segment_windows(status: pd.DataFrame, segments, *,
                    allow_interruptions: bool = False) -> list[SegmentWindow]:
    """Map session-status events (columns session_time, status) onto the segments.

    M03 rule (default): every segment is exactly one 'Started' ... 'Finished' pair.
    M07 interruption rule (allow_interruptions=True): an 'Aborted' (red flag) suspends the
    running segment and the next 'Started' resumes THE SAME segment; the segment starts at its
    first 'Started' and ends at its 'Finished'. Other statuses ('Inactive', 'Finalised',
    'Ends') are ignored. Any other pattern raises SegmentSequenceError: a second 'Started'
    without an 'Aborted', a segment that finishes or a session that ends while suspended,
    more or fewer finished segments than expected, or events out of time order.
    Laps are then assigned by end time to the latest segment start (assign_segments), so a lap
    that ends during a suspension stays in the suspended segment.
    """
    segments = tuple(segments)
    t = pd.to_timedelta(status["session_time"]).tolist()
    ev = status["status"].astype(str).tolist()
    if any(b < a for a, b in zip(t, t[1:])):
        raise SegmentSequenceError("session-status events are not in time order")
    out: list[SegmentWindow] = []
    state, start, restarts, aborted, resumed = "idle", None, 0, [], []
    for ti, e in zip(t, ev):
        if e == "Started":
            if state == "running":
                raise SegmentSequenceError(f"'Started' at {ti} while segment "
                                           f"{len(out) + 1} is already running")
            if state == "idle":
                if len(out) >= len(segments):
                    raise SegmentSequenceError(f"a further segment starts at {ti} after "
                                               f"{len(segments)} segments")
                start, restarts, aborted, resumed = ti, 0, [], []
            else:                                   # suspended -> resumed
                restarts += 1
                resumed.append(ti)
            state = "running"
        elif e == "Aborted":
            if state != "running":
                raise SegmentSequenceError(f"'Aborted' at {ti} with no running segment")
            aborted.append(ti)
            state = "suspended"
        elif e == "Finished":
            if state == "suspended":
                raise SegmentSequenceError(f"segment {len(out) + 1} finished at {ti} while "
                                           "suspended (no restart after the red flag)")
            if state != "running":
                raise SegmentSequenceError(f"'Finished' at {ti} with no running segment")
            out.append(SegmentWindow(segments[len(out)], start, ti, restarts, tuple(aborted),
                                     tuple(resumed)))
            state = "idle"
    if state == "suspended":
        raise SegmentSequenceError("the session ends while a segment is suspended")
    if state == "running" or len(out) != len(segments):
        raise SegmentSequenceError(f"{len(out)} of {len(segments)} segments finished in the "
                                   "session-status feed")
    if not allow_interruptions and any(w.interrupted for w in out):
        raise SegmentSequenceError(
            "interrupted or restarted segments "
            f"({[w.segment for w in out if w.interrupted]}) need the documented M07 "
            "interruption rule (allow_interruptions=True)")
    return out


def decode_track_status(codes: str | None) -> str:
    if codes is None or pd.isna(codes) or not str(codes):
        return "unknown"
    return ", ".join(dict.fromkeys(TRACK_STATUS.get(c, f"code {c}") for c in str(codes)))


def assign_segments(laps: pd.DataFrame, segment_starts: Mapping[str, pd.Timestamp]) -> pd.Series:
    """Segment label for each lap: the segment whose start precedes the lap's end time and
    whose successor has not yet started. A lap begun before a chequered flag and completed
    after it therefore stays in its segment. Laps ending before the first start get None."""
    starts = sorted(((pd.Timestamp(t), s) for s, t in segment_starts.items()))
    out = []
    for end in laps["end_utc"]:
        label = None
        if pd.notna(end):
            for t, s in starts:
                if end >= t:
                    label = s
        out.append(label)
    return pd.Series(out, index=laps.index, dtype=object)


def parse_deletion_messages(messages: pd.DataFrame, gmt_offset: pd.Timedelta) -> pd.DataFrame:
    """Parse race-control deletion / reinstatement messages.

    messages: columns time_utc (message publication time) and message (text).
    The incident clock in the message text is circuit local time; it is converted to UTC with
    gmt_offset, on the local date of publication (stepping back one day across midnight).
    """
    rows = []
    for t, msg in zip(pd.to_datetime(messages["time_utc"], utc=True), messages["message"]):
        m = _HEAD.match(str(msg).strip())
        if not m:
            continue
        tail = m.group("tail")
        lap = _TAIL_LAP.search(tail)
        clock = _TAIL_CLOCK.search(tail)
        reason = tail.split(" - ", 1)[1] if " - " in tail else tail.lstrip(" -")
        reason = _TAIL_LAP.split(reason)[0].strip() if lap else reason.strip()
        incident = pd.NaT
        if clock:
            local_pub = t + gmt_offset
            hh, mm, ss = (int(x) for x in clock.groups())
            local = local_pub.normalize() + pd.Timedelta(hh * 3600 + mm * 60 + ss, unit="s")
            if local > local_pub + pd.Timedelta(5, unit="min"):
                local -= pd.Timedelta(1, unit="D")
            incident = local - gmt_offset
        rows.append({
            # canonical race number ("CAR 04" is car 4); the printed form is kept
            "message_utc": t, "driver_number": car_number(m.group("num")),
            "driver_number_raw": m.group("num"), "driver": m.group("drv"),
            "action": "deleted" if m.group("kind") == "DELETED" else "reinstated",
            "stated_time_ms": duration_to_ms(m.group("time")) if m.group("time") else None,
            "reason": reason, "rc_lap": int(lap.group(1)) if lap else None,
            "incident_utc": incident, "pit": "(PIT)" in tail, "message": str(msg).strip()})
    cols = ["message_utc", "driver_number", "driver_number_raw", "driver", "action",
            "stated_time_ms", "reason",
            "rc_lap", "incident_utc", "pit", "message"]
    out = pd.DataFrame(rows, columns=cols)
    out["stated_time_ms"] = pd.array(out["stated_time_ms"], dtype="Int64")
    out["rc_lap"] = pd.array(out["rc_lap"], dtype="Int64")
    return out


_INCIDENT_CARS = re.compile(r"\(([A-Z]{3})\)")
_INCIDENT_CLOCK = re.compile(r"\((\d{2}):(\d{2}):(\d{2})\)\s*$")
_OUTCOMES = ("NO FURTHER INVESTIGATION", "WILL BE INVESTIGATED AFTER THE SESSION",
             "UNDER INVESTIGATION", "NO FURTHER ACTION", "PENALTY", "NOTED")


def parse_incident_messages(messages: pd.DataFrame, gmt_offset: pd.Timedelta) -> pd.DataFrame:
    """Steward / incident messages ('INCIDENT INVOLVING ...') with drivers, outcome keyword and
    the incident clock time (local, in trailing parentheses) converted to UTC. Recorded as
    context only: M03 does not model incidents or their consequences."""
    rows = []
    for t, msg in zip(pd.to_datetime(messages["time_utc"], utc=True), messages["message"]):
        text = str(msg).strip()
        if "INCIDENT" not in text:
            continue
        clock = _INCIDENT_CLOCK.search(text)
        incident = pd.NaT
        if clock:
            local_pub = t + gmt_offset
            hh, mm, ss = (int(x) for x in clock.groups())
            local = local_pub.normalize() + pd.Timedelta(hh * 3600 + mm * 60 + ss, unit="s")
            if local > local_pub + pd.Timedelta(5, unit="min"):
                local -= pd.Timedelta(1, unit="D")
            incident = local - gmt_offset
        outcome = next((o for o in _OUTCOMES if o in text), "")
        rows.append({"message_utc": t, "drivers": ",".join(_INCIDENT_CARS.findall(text)),
                     "incident_utc": incident, "outcome": outcome.lower(), "message": text})
    return pd.DataFrame(rows, columns=["message_utc", "drivers", "incident_utc", "outcome",
                                       "message"])


def incidents_during(incidents: pd.DataFrame, driver: str, start: pd.Timestamp,
                     end: pd.Timestamp, tolerance_s: float = 2.0) -> pd.DataFrame:
    """Incident messages naming `driver` whose incident time falls within the lap."""
    tol = pd.Timedelta(tolerance_s, unit="s")
    if not len(incidents):
        return incidents
    named = incidents["drivers"].str.split(",").map(lambda xs: driver in xs)
    t = incidents["incident_utc"]
    return incidents[named & (t >= start - tol) & (t <= end + tol)]


def match_deletions(deletions: pd.DataFrame, laps: pd.DataFrame,
                    tolerance_s: float = 2.0) -> pd.DataFrame:
    """Attach each race-control message to one provider lap.

    Primary key: the incident time lies inside the lap's [start, end] interval (exactly, then
    within tolerance_s). A time stated in the message must equal the lap time to the
    millisecond, and also disambiguates boundary cases. If no interval matches, a stated time
    may match a lap of that driver directly (method 'stated_time'). Lap numbers are never used
    for matching; rc_lap - lap_number is reported so any numbering offset is visible.
    """
    tol = pd.Timedelta(tolerance_s, unit="s")
    out = []
    for _, d in deletions.iterrows():
        mine = laps[laps["driver_number"].map(car_number) == car_number(d["driver_number"])]
        cand, method = mine.iloc[0:0], "unmatched"
        if pd.notna(d["incident_utc"]):
            inside = mine[(mine["start_utc"] <= d["incident_utc"])
                          & (d["incident_utc"] <= mine["end_utc"])]
            near = mine[(mine["start_utc"] - tol <= d["incident_utc"])
                        & (d["incident_utc"] <= mine["end_utc"] + tol)]
            cand, method = (inside, "incident_time") if len(inside) else (near, "incident_time_tol")
        stated = d["stated_time_ms"]
        if pd.notna(stated):
            exact = cand[cand["lap_time_ms"] == stated]
            if len(exact):
                cand = exact
            elif not len(cand):
                cand, method = mine[mine["lap_time_ms"] == stated], "stated_time"
        rec = d.to_dict()
        if len(cand) == 1:
            lap = cand.iloc[0]
            rec.update(match_method=method, lap_number=int(lap["lap_number"]),
                       lap_time_ms=lap["lap_time_ms"],
                       stated_time_agrees=(None if pd.isna(stated)
                                           else False if pd.isna(lap["lap_time_ms"])
                                           else bool(lap["lap_time_ms"] == stated)),
                       rc_lap_offset=(None if pd.isna(d["rc_lap"])
                                      else int(d["rc_lap"]) - int(lap["lap_number"])))
        else:
            rec.update(match_method="ambiguous" if len(cand) > 1 else "unmatched",
                       lap_number=None, lap_time_ms=None, stated_time_agrees=None,
                       rc_lap_offset=None)
        out.append(rec)
    res = pd.DataFrame(out, columns=list(deletions.columns) + [
        "match_method", "lap_number", "lap_time_ms", "stated_time_agrees", "rc_lap_offset"])
    for c in ("lap_number", "lap_time_ms", "rc_lap_offset"):
        res[c] = pd.array(res[c], dtype="Int64")
    return res


def validity_audit(laps: pd.DataFrame, matched: pd.DataFrame) -> pd.DataFrame:
    """Per-lap validity from race control and provider flags, with conflicts marked.

    Race-control actions on a lap are applied in publication order, so a later reinstatement
    overrides an earlier deletion. Only laps with a provider lap time are timing candidates,
    but every lap is reported.
    """
    a = laps.copy()
    a["rc_deleted"] = False
    a["rc_reason"] = ""
    a["rc_messages"] = 0
    ok = matched[matched["lap_number"].notna()].sort_values("message_utc")
    for _, m in ok.iterrows():
        idx = a.index[(a["driver_number"].map(car_number) == car_number(m["driver_number"]))
                      & (a["lap_number"] == m["lap_number"])]
        a.loc[idx, "rc_deleted"] = m["action"] == "deleted"
        a.loc[idx, "rc_reason"] = m["reason"] if m["action"] == "deleted" else "reinstated"
        a.loc[idx, "rc_messages"] += 1
    a["valid"] = ~a["rc_deleted"] & ~a["provider_deleted"].astype(bool)
    a["validity_conflict"] = a["rc_deleted"] != a["provider_deleted"].astype(bool)

    def note(r):
        if not r["validity_conflict"]:
            return ""
        if r["rc_deleted"]:
            return "race control deleted this lap; provider flag missing"
        return "provider flags deletion with no matched race-control message"

    a["validity_note"] = a.apply(note, axis=1) if len(a) else pd.Series(dtype=object)
    return a


def no_time_category(audit: pd.DataFrame, driver_number: str, segment: str) -> str:
    """Approximate B2.4.3(a)(v) category for a driver without a time in a segment.

    From provider lap rows (an approximation, documented as such):
      'C' no lap row in the segment (did not leave the pits);
      'B' exactly one row (the out-lap only: left the pits, no flying lap started);
      'A' two or more rows (crossed the line after the out-lap, i.e. started a flying lap).
    Missing provider rows would mis-assign 'C'; results are cross-checked against official
    positions by the caller.
    """
    n = int(((audit["driver_number"] == str(driver_number))
             & (audit["segment"] == segment)).sum())
    return "C" if n == 0 else "B" if n == 1 else "A"


@dataclass(frozen=True)
class LapSelection:
    """The provider lap matched to an official segment time, with its evidence."""
    driver: str
    driver_number: str
    segment: str
    official_ms: int | None
    status: str  # matched | matched_with_conflict | ambiguous | unmatched | no_official_time
    lap_number: int | None = None
    lap_time_ms: int | None = None
    lap_start_utc: pd.Timestamp | None = None
    lap_end_utc: pd.Timestamp | None = None
    official_set_utc: pd.Timestamp | None = None
    set_time_offset_s: float | None = None
    set_time_check: str = "unavailable"  # confirmed | mismatch | unavailable
    rc_deleted: bool | None = None
    provider_deleted: bool | None = None
    is_accurate: bool | None = None
    track_status: str | None = None
    compound: str | None = None
    tyre_life: float | None = None
    candidate_laps: tuple[int, ...] = ()
    notes: tuple[str, ...] = field(default_factory=tuple)


def select_counted_lap(audit: pd.DataFrame, driver_number: str, segment: str,
                       official_ms: int | None, *, driver: str = "",
                       official_set_utc: pd.Timestamp | None = None,
                       set_time_tolerance_s: float = 2.0) -> LapSelection:
    """Find the provider lap that set an official segment time.

    The official classification time is authoritative; this only locates the telemetry lap.
    Matching is by exact lap time (integer ms) among that driver's laps in the segment. An
    official set time (e.g. the time of day on the FIA classification) confirms the match.
    Any of the following makes the status 'matched_with_conflict': the only lap carrying the
    official time is flagged deleted; a lap faster than the official time is not flagged
    deleted; the set time disagrees; the official set time selects none of several laps.
    """
    base = dict(driver=driver, driver_number=car_number(driver_number), segment=segment,
                official_ms=None if official_ms is None or pd.isna(official_ms)
                else int(official_ms),
                official_set_utc=official_set_utc if official_set_utc is not None
                and pd.notna(official_set_utc) else None)
    if base["official_ms"] is None:
        return LapSelection(status="no_official_time", notes=("no official time in segment",),
                            **base)
    off = base["official_ms"]
    mine = audit[(audit["driver_number"] == car_number(driver_number))
                 & (audit["segment"] == segment)
                 & audit["lap_time_ms"].notna()]
    exact = mine[mine["lap_time_ms"] == off]
    notes: list[str] = []
    cands = tuple(int(x) for x in exact["lap_number"])
    pool = exact[exact["valid"]]
    if len(pool) == 0 and len(exact):
        pool = exact
        notes.append("the only lap(s) with the official time are flagged deleted: "
                     + "; ".join(f"lap {int(r.lap_number)} (race control: {r.rc_deleted}, "
                                 f"provider: {bool(r.provider_deleted)})"
                                 for r in exact.itertuples()))
    if len(pool) > 1 and base["official_set_utc"] is not None:
        tol = pd.Timedelta(set_time_tolerance_s, unit="s")
        near = pool[(pool["end_utc"] - base["official_set_utc"]).abs() <= tol]
        if len(near) == 1:
            pool = near
    if len(pool) == 0:
        return LapSelection(status="unmatched", candidate_laps=cands,
                            notes=("no provider lap carries the official time",), **base)
    if len(pool) > 1:
        return LapSelection(status="ambiguous", candidate_laps=cands,
                            notes=(f"{len(pool)} laps carry the official time and the set "
                                   "time does not separate them",), **base)
    lap = pool.iloc[0]
    faster = mine[(mine["lap_time_ms"] < off) & mine["valid"]]
    if len(faster):
        notes.append("faster lap(s) not flagged deleted, so validity metadata is incomplete: "
                     + ", ".join(f"lap {int(r.lap_number)}" for r in faster.itertuples()))
    offset, check = None, "unavailable"
    if base["official_set_utc"] is not None and pd.notna(lap["end_utc"]):
        offset = (lap["end_utc"] - base["official_set_utc"]).total_seconds()
        check = "confirmed" if abs(offset) <= set_time_tolerance_s else "mismatch"
        if check == "mismatch":
            notes.append(f"lap end differs from official set time by {offset:+.1f} s")
    if not bool(lap["is_accurate"]):
        notes.append("provider IsAccurate=False (timing-integrity flag, not a sporting ruling)")
    conflict = any(not n.startswith("provider IsAccurate") for n in notes)
    return LapSelection(
        status="matched_with_conflict" if conflict else "matched",
        lap_number=int(lap["lap_number"]), lap_time_ms=int(lap["lap_time_ms"]),
        lap_start_utc=lap["start_utc"], lap_end_utc=lap["end_utc"],
        set_time_offset_s=offset, set_time_check=check, rc_deleted=bool(lap["rc_deleted"]),
        provider_deleted=bool(lap["provider_deleted"]), is_accurate=bool(lap["is_accurate"]),
        track_status=str(lap["track_status"]), compound=lap.get("compound"),
        tyre_life=None if pd.isna(lap.get("tyre_life")) else float(lap["tyre_life"]),
        candidate_laps=cands, notes=tuple(notes), **base)
