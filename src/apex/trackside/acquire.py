"""Open a FastF1 qualifying session for Trackside.

This follows `apex.comparison.fastf1_adapter.open_session` step for step, without its M06
dataset firewall: Trackside is an exploratory product and may open every Grand Prix
qualifying session. The research adapter and its firewall are unchanged and still govern
Research Lab. What stays is source integrity: the event, season and session name FastF1
returned must be the ones requested, and an online acquisition must supply car and
position data.
"""
import logging
from pathlib import Path

from apex.comparison import fastf1_adapter as adapter
from apex.comparison.fastf1_adapter import SessionUnavailableError, has_telemetry

SESSION = "Q"


def open_session(year: int, event: str, *, cache_dir: str | Path, offline: bool = True):
    """Resolve the event and load the session. Raises SessionUnavailableError."""
    import fastf1

    logging.getLogger("fastf1").setLevel(logging.ERROR)
    Path(cache_dir).mkdir(parents=True, exist_ok=True)
    fastf1.Cache.configure(cache_dir=str(cache_dir))
    fastf1.Cache.offline_mode(bool(offline))
    try:
        session = fastf1.get_session(int(year), event, SESSION)
    except Exception as error:  # noqa: BLE001 - a schedule lookup failure is reported
        raise SessionUnavailableError(
            f"event lookup failed: {type(error).__name__}: {error}") from error
    adapter.watch_results_origin(session)
    try:
        session.load(laps=True, telemetry=True, weather=True, messages=True)
    except Exception as error:  # noqa: BLE001
        raise SessionUnavailableError(
            f"session load failed: {type(error).__name__}: {error}") from error
    try:
        count = len(session.laps)
    except Exception as error:  # noqa: BLE001 - FastF1 raises on empty loads
        raise SessionUnavailableError(f"no lap data: {type(error).__name__}: {error}") from error
    if count == 0:
        raise SessionUnavailableError("the session has no laps (not cached offline?)")
    return session


def check_identity(session, metadata: dict, year: int, event: str, *, offline: bool) -> None:
    """Refuse a session that is not the requested season, event and qualifying session."""
    if not offline and not has_telemetry(session):
        raise SessionUnavailableError("Acquisition did not supply car and position data.")
    if (metadata["year"] != year or metadata["event"] != event
            or session.name != "Qualifying"):
        raise SessionUnavailableError("Provider returned a different session.")
