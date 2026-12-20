"""The only apex.qualifying module that knows FastF1 data structures.

Loads qualifying *metadata only* (results, lap timing, session status, track status,
race-control messages, weather): car and position telemetry are never requested.
FastF1 derives session.t0_date only from telemetry, so session-relative times are placed in
UTC with laps.estimate_session_clock instead: segment start/finish events in the session-status
feed are paired with the matching race-control messages (UTC). The clock is evidence to about
+/-1 s; lap durations themselves come from the timing feed and are unaffected.
"""

from __future__ import annotations

import threading
import weakref
from pathlib import Path

import numpy as np
import pandas as pd

from apex.qualifying.classification import duration_to_ms
from apex.qualifying.laps import estimate_session_clock, segment_windows
from apex.qualifying.numbers import car_number


def load_session(year: int, event: str | int, session: str = "Q", *,
                 cache_dir: str | Path | None = None, offline: bool = False):
    import fastf1

    if cache_dir is not None:
        Path(cache_dir).mkdir(parents=True, exist_ok=True)
        fastf1.Cache.configure(cache_dir=str(cache_dir))
    if offline:
        fastf1.Cache.offline_mode(True)
    s = fastf1.get_session(year, event, session)
    s.load(laps=True, telemetry=False, weather=True, messages=True)
    return s


class _LifetimeCache:
    """Memoise `fn(session)` for exactly the session's lifetime, keyed by identity.

    `functools.lru_cache` held strong references to its last eight sessions, so a session the
    service had evicted stayed in memory. Entries here hold a weak reference instead. Identity
    keys match the old behaviour (the session classes inherit object's hash and equality) and
    also admit unhashable sessions. An object that cannot be weakly referenced is computed
    each time. Errors are not cached.

    A weakref callback can run on any thread at any allocation, including inside this cache's
    critical section, when garbage collection frees another session. The callback therefore
    never takes the lock: it only appends to `_dead` (atomic), and the purge runs under the
    lock on the next call, removing an entry only if it still holds that same reference."""

    def __init__(self, fn):
        self._fn = fn
        self._entries: dict[int, tuple[weakref.ref, object]] = {}
        self._dead: list[tuple[int, weakref.ref]] = []
        self._lock = threading.Lock()
        self.__wrapped__ = fn
        self.__doc__ = fn.__doc__

    def _purge(self):
        while self._dead:
            key, ref = self._dead.pop()
            entry = self._entries.get(key)
            if entry is not None and entry[0] is ref:
                del self._entries[key]

    def __call__(self, session):
        key = id(session)
        with self._lock:
            self._purge()
            entry = self._entries.get(key)
            if entry is not None and entry[0]() is session:
                return entry[1]
        value = self._fn(session)
        dead = self._dead
        try:
            ref = weakref.ref(session, lambda r, key=key: dead.append((key, r)))
        except TypeError:
            return value
        with self._lock:
            self._purge()
            entry = self._entries.get(key)
            if entry is not None and entry[0]() is session:
                return entry[1]               # a concurrent caller stored it first
            self._entries[key] = (ref, value)
        return value

    def cache_clear(self):
        with self._lock:
            self._entries.clear()
            self._dead.clear()


def _session_clock(session) -> dict:
    st = session.session_status
    status = pd.DataFrame({"session_time": st["Time"].to_numpy(),
                           "status": st["Status"].astype(str).to_numpy()})
    return estimate_session_clock(status, race_control_frame(session))


session_clock = _LifetimeCache(_session_clock)


def _utc(session, td) -> pd.Timestamp:
    if td is None or pd.isna(td):
        return pd.NaT
    return session_clock(session)["origin_utc"] + pd.Timedelta(td)


def _utc_date(x) -> pd.Timestamp:
    if x is None or pd.isna(x):
        return pd.NaT
    t = pd.Timestamp(x)
    return t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")


def gmt_offset(session) -> pd.Timedelta:
    return pd.Timedelta(session.session_info["GmtOffset"])


def classification_from_session(session, segments=("Q1", "Q2", "Q3")) -> pd.DataFrame:
    """FastF1 session.results -> input for classification.normalize_classification."""
    r = session.results
    out = pd.DataFrame({
        "driver": r["Abbreviation"].astype(str).to_numpy(),
        "driver_number": r["DriverNumber"].map(car_number).to_numpy(),
        "team": r["TeamName"].astype(str).to_numpy(),
        "position": pd.to_numeric(r["Position"], errors="coerce").to_numpy(),
        "status": r["Status"].fillna("").astype(str).to_numpy(),
    })
    provider_cols = {"Q1": "Q1", "Q2": "Q2", "Q3": "Q3", "SQ1": "Q1", "SQ2": "Q2", "SQ3": "Q3"}
    for seg in segments:
        out[f"{seg}_ms"] = pd.array([duration_to_ms(v) for v in r[provider_cols[seg]]],
                                    dtype="Int64")
    return out


def segment_starts(session, segments=("Q1", "Q2", "Q3")) -> dict[str, pd.Timestamp]:
    """UTC start of each segment from the session-status feed ('Started' events, in order)."""
    st = session.session_status
    started = st[st["Status"] == "Started"]["Time"].tolist()
    if len(started) != len(segments):
        raise ValueError(f"expected {len(segments)} 'Started' events, found {len(started)}; "
                         "interrupted or restarted segments need a documented manual mapping")
    return {seg: _utc(session, t) for seg, t in zip(segments, started)}


def segment_windows_utc(session, segments=("Q1", "Q2", "Q3"), *,
                        allow_interruptions: bool = False) -> dict[str, dict]:
    """Segment windows in UTC from the session-status feed (laps.segment_windows; M07).

    Returns {segment: {start_utc, end_utc, restarts, suspended_utc, resumed_utc}}. Unlike
    segment_starts (which only counts 'Started' events) it also validates the 'Finished' events."""
    st = session.session_status
    status = pd.DataFrame({"session_time": st["Time"].to_numpy(),
                           "status": st["Status"].astype(str).to_numpy()})
    out = {}
    for w in segment_windows(status, segments, allow_interruptions=allow_interruptions):
        out[w.segment] = {"start_utc": _utc(session, w.start), "end_utc": _utc(session, w.end),
                          "restarts": w.restarts,
                          "suspended_utc": [_utc(session, s) for s in w.suspended],
                          "resumed_utc": [_utc(session, s) for s in w.resumed]}
    return out


def session_status_utc(session) -> pd.DataFrame:
    st = session.session_status
    return pd.DataFrame({"time_utc": [_utc(session, t) for t in st["Time"]],
                         "status": st["Status"].astype(str).to_numpy()})


def laps_from_session(session) -> pd.DataFrame:
    """FastF1 session.laps -> normalised lap table (see apex.qualifying.laps)."""
    L = session.laps
    end = [_utc(session, t) for t in L["Time"]]
    start = [_utc(session, t) for t in L["LapStartTime"]]
    try:
        q = L.split_qualifying_sessions()
        prov_seg = pd.Series(None, index=L.index, dtype=object)
        for name, part in zip(("Q1", "Q2", "Q3"), q):
            if part is not None:
                prov_seg.loc[part.index] = name
    except Exception:  # provider helper is a cross-check only; never fatal
        prov_seg = pd.Series(None, index=L.index, dtype=object)
    return pd.DataFrame({
        "driver": L["Driver"].astype(str).to_numpy(),
        "driver_number": L["DriverNumber"].map(car_number).to_numpy(),
        "lap_number": L["LapNumber"].astype("Int64").to_numpy(),
        "lap_time_ms": pd.array([duration_to_ms(v) for v in L["LapTime"]], dtype="Int64"),
        "sector1_ms": pd.array([duration_to_ms(v) for v in L["Sector1Time"]], dtype="Int64"),
        "sector2_ms": pd.array([duration_to_ms(v) for v in L["Sector2Time"]], dtype="Int64"),
        "sector3_ms": pd.array([duration_to_ms(v) for v in L["Sector3Time"]], dtype="Int64"),
        "start_utc": pd.to_datetime(start, utc=True),
        "end_utc": pd.to_datetime(end, utc=True),
        "provider_deleted": L["Deleted"].fillna(False).astype(bool).to_numpy(),
        "provider_deleted_reason": L["DeletedReason"].fillna("").astype(str).str.strip()
                                    .to_numpy(),
        "is_accurate": L["IsAccurate"].fillna(False).astype(bool).to_numpy(),
        "track_status": L["TrackStatus"].fillna("").astype(str).to_numpy(),
        "compound": L["Compound"].astype(str).to_numpy(),
        "tyre_life": pd.to_numeric(L["TyreLife"], errors="coerce").to_numpy(),
        "fresh_tyre": L["FreshTyre"].to_numpy(),
        "pit_in": L["PitInTime"].notna().to_numpy(),
        "pit_out": L["PitOutTime"].notna().to_numpy(),
        "provider_segment": prov_seg.to_numpy(),
    }).reset_index(drop=True)


def race_control_frame(session) -> pd.DataFrame:
    m = session.race_control_messages
    return pd.DataFrame({"time_utc": [_utc_date(t) for t in m["Time"]],
                         "category": m["Category"].astype(str).to_numpy(),
                         "flag": m["Flag"].fillna("").astype(str).to_numpy(),
                         "message": m["Message"].astype(str).to_numpy()})


def track_status_utc(session) -> pd.DataFrame:
    ts = session.track_status
    return pd.DataFrame({"time_utc": [_utc(session, t) for t in ts["Time"]],
                         "status": ts["Status"].astype(str).to_numpy(),
                         "message": ts["Message"].astype(str).to_numpy()})


def weather_utc(session) -> pd.DataFrame:
    w = session.weather_data.copy()
    w.insert(0, "time_utc", [_utc(session, t) for t in w["Time"]])
    return w.drop(columns=["Time"])


def provenance(session) -> dict:
    import fastf1

    info = session.session_info
    return {
        "provider": "FastF1 (Formula 1 live-timing archive)",
        "fastf1_version": fastf1.__version__,
        "event": str(session.event["EventName"]),
        "official_event_name": info.get("Meeting", {}).get("OfficialName"),
        "location": str(session.event["Location"]),
        "session": session.name,
        "meeting_key": info.get("Meeting", {}).get("Key"),
        "session_key": info.get("Key"),
        "archive_path": info.get("Path"),
        "archive_status": (info.get("ArchiveStatus") or {}).get("Status"),
        "gmt_offset": str(gmt_offset(session)),
        "session_clock_origin_utc": session_clock(session)["origin_utc"].isoformat(),
        "session_clock_anchor_pairs": session_clock(session)["n_pairs"],
        "session_clock_anchor_spread_s": round(session_clock(session)["spread_s"], 3),
        "session_clock_method": "median of race-control UTC minus session-status time over "
                                "paired segment start / chequered-flag events; RC times are "
                                "whole seconds (about +/-1 s)",
        "channels_loaded": ["results", "laps", "session_status", "track_status",
                            "race_control_messages", "weather"],
        "telemetry_loaded": False,
        "n_laps": int(len(session.laps)),
        "n_drivers": int(np.unique(session.laps["DriverNumber"]).size),
    }
