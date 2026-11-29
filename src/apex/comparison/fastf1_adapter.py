"""The only apex.comparison module that imports FastF1.

One Grand Prix qualifying session is loaded ONCE with everything both earlier packages need:
lap timing, car and position telemetry (apex.corners), race-control messages, track status
and weather (apex.qualifying). The session's event metadata (name, location) is checked by
the M06 firewall (apex.validation.catalogue.session_role) BEFORE any session data is
requested, so a reserved validation circuit or a sealed-test session is never opened.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from apex.validation.catalogue import ReservedAccessError, session_role
from apex.qualifying.numbers import car_number

SESSION = "Q"     # Grand Prix qualifying only (D-009 / D-010)


class SessionUnavailableError(RuntimeError):
    """The session could not be loaded (not in the offline cache, or the provider failed)."""


def open_session(year: int, event, *, cache_dir: str | Path, offline: bool = True):
    """Resolve the event, apply the firewall, then load the session. Returns the loaded
    fastf1 Session. Raises ReservedAccessError or SessionUnavailableError."""
    import fastf1

    if isinstance(event, str) and session_role(int(year), event, "", SESSION) != "development":
        raise ReservedAccessError(f"{year} {event} {SESSION} names a reserved circuit in the "
                                  "M06 dataset firewall; M07 never opens it")
    logging.getLogger("fastf1").setLevel(logging.ERROR)
    Path(cache_dir).mkdir(parents=True, exist_ok=True)
    fastf1.Cache.configure(cache_dir=str(cache_dir))
    fastf1.Cache.offline_mode(bool(offline))
    try:
        s = fastf1.get_session(int(year), event, SESSION)
    except Exception as e:  # noqa: BLE001 - schedule lookup failure is reported, not raised
        raise SessionUnavailableError(f"event lookup failed: {type(e).__name__}: {e}") from e
    name, loc = str(s.event["EventName"]), str(s.event["Location"])
    role = session_role(int(year), name, loc, SESSION)
    if role != "development":
        raise ReservedAccessError(f"{year} {name} ({loc}) {SESSION} has role '{role}' in the "
                                  "M06 dataset firewall; M07 never opens it")
    watch_results_origin(s)
    try:
        s.load(laps=True, telemetry=True, weather=True, messages=True)
    except Exception as e:  # noqa: BLE001
        raise SessionUnavailableError(f"session load failed: {type(e).__name__}: {e}") from e
    try:
        n = len(s.laps)
    except Exception as e:  # noqa: BLE001 - FastF1 raises DataNotLoadedError on empty loads
        raise SessionUnavailableError(f"no lap data: {type(e).__name__}: {e}") from e
    if n == 0:
        raise SessionUnavailableError("the session has no laps (not cached offline?)")
    return s


def has_telemetry(session) -> bool:
    try:
        return bool(session.car_data) and bool(session.pos_data)
    except Exception:  # noqa: BLE001
        return False


def event_info(session) -> dict:
    import fastf1

    e = session.event
    info = session.session_info
    return dict(fastf1=fastf1.__version__,
                year=int(pd.Timestamp(e["EventDate"]).year) if pd.notna(e["EventDate"])
                else None,
                round=int(e["RoundNumber"]), event=str(e["EventName"]),
                official_event_name=info.get("Meeting", {}).get("OfficialName"),
                location=str(e["Location"]), country=str(e["Country"]),
                event_format=str(e["EventFormat"]), session=session.name,
                session_date=str(session.date) if session.date is not None else None,
                entrants=int(len(session.results)))


def watch_results_origin(session) -> None:
    """Record whether FastF1 derives the qualifying classification from lap times.

    FastF1 3.9 takes positions and Q1/Q2/Q3 times from Jolpica-Ergast. When every position is
    missing it fills them from the lap table (Session._calculate_quali_like_session_results),
    which would make matching the deciding laps to the "official" times circular. This wraps
    that private method on the instance (called during Session.load) and stores the decision
    in session._apex_results_derived. Identifier columns are not used: FastF1 outer-joins
    live-timing and Ergast rows, so a missing identifier proves nothing (Codex cycle 2,
    finding 3). Depends on a private FastF1 method; if it is absent the origin stays unknown."""
    orig = getattr(session, "_calculate_quali_like_session_results", None)
    if orig is None:
        return

    def wrapped(*args, **kwargs):
        try:
            derived = bool(session.results["Position"].isna().all())
        except Exception:  # noqa: BLE001 - no results frame: nothing to derive from
            derived = None
        session._apex_results_derived = derived
        return orig(*args, **kwargs)

    session._calculate_quali_like_session_results = wrapped


def official_classification(session):
    """True: official classification; False: derived by FastF1 from lap times; None: unknown
    (the session was not loaded through open_session, or FastF1 changed)."""
    derived = getattr(session, "_apex_results_derived", None)
    return None if derived is None else not derived


def clock_counts(session) -> dict:
    """Counts of the events the session clock is built from (no estimate; never raises on a
    loaded session). An unloaded or empty feed counts as zero."""
    try:
        st = session.session_status["Status"].astype(str)
    except Exception:  # noqa: BLE001 - feed not loaded
        st = pd.Series([], dtype=str)
    try:
        msg = session.race_control_messages["Message"].astype(str).str.strip()
    except Exception:  # noqa: BLE001
        msg = pd.Series([], dtype=str)
    return dict(started=int((st == "Started").sum()), finished=int((st == "Finished").sum()),
                green_light=int((msg == "GREEN LIGHT - PIT EXIT OPEN").sum()),
                chequered=int((msg == "CHEQUERED FLAG").sum()), race_control_messages=len(msg))


def clock_evidence(session) -> dict:
    """clock_counts plus the M03 estimate (apex.qualifying.laps.estimate_session_clock).
    Raises ValueError when the estimate fails (fewer than two pairs, or a large spread)."""
    from apex.qualifying.fastf1_adapter import session_clock

    out = clock_counts(session)
    c = session_clock(session)
    out.update(n_pairs=int(c["n_pairs"]), spread_s=round(float(c["spread_s"]), 3),
               origin_utc=c["origin_utc"].isoformat())
    return out


def team_colours(session) -> dict[str, str]:
    """Official identity colour per team from the session's live-timing TeamColour field
    (FastF1 session.results['TeamColor'], six hex digits); teams without one are omitted."""
    r = session.results
    out = {}
    for team, col in zip(r["TeamName"].astype(str), r["TeamColor"].astype(str)):
        col = col.strip().lstrip("#")
        if len(col) == 6 and all(c in "0123456789abcdefABCDEF" for c in col):
            out.setdefault(team, f"#{col.upper()}")
    return out



def weather_frame(session) -> pd.DataFrame:
    """Official weather feed with UTC times: rainfall flag and air and track temperature."""
    cols = ["time_utc", "rainfall", "air_temp_c", "track_temp_c"]
    try:
        w = session.weather_data
    except Exception:  # noqa: BLE001 - weather not loaded: context unavailable, not an error
        return pd.DataFrame(columns=cols)
    if w is None or not len(w):
        return pd.DataFrame(columns=cols)
    from apex.qualifying.fastf1_adapter import session_clock

    # the laps' clock (apex.qualifying session clock), so a weather sample and a lap compare
    t = session_clock(session)["origin_utc"] + pd.to_timedelta(w["Time"])
    rain = w["Rainfall"].map(lambda v: None if pd.isna(v) else bool(v))
    return pd.DataFrame({"time_utc": t, "rainfall": rain.to_numpy(),
                         "air_temp_c": w["AirTemp"].astype(float).to_numpy(),
                         "track_temp_c": w["TrackTemp"].astype(float).to_numpy()})

def circuit_identity(session) -> dict:
    """Year, circuit key and location of the loaded session (F1 live-timing meeting data)."""
    c = session.session_info.get("Meeting", {}).get("Circuit", {})
    return dict(year=int(session.event.year), circuit_key=int(c["Key"]) if "Key" in c else None,
                circuit_short_name=c.get("ShortName"), location=str(session.event["Location"]))

def driver_names(session) -> dict[str, tuple[str, str]]:
    """Car number -> (full name, surname) from session.results, for the FIA identity check."""
    r = session.results
    return {car_number(n): (str(f), str(ln)) for n, f, ln in
            zip(r["DriverNumber"], r["FullName"], r["LastName"])}

__all__ = ["ReservedAccessError", "SessionUnavailableError", "open_session", "has_telemetry",
           "driver_names", "circuit_identity", "weather_frame",
           "event_info", "team_colours"]
