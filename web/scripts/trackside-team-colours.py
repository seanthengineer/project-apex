"""Extract driver and team identity records for the Trackside identity registry.

OFFLINE support script. It reads results only (no laps, telemetry, weather or race-control
messages) from every cached qualifying session in the local FastF1 cache, 2018 to 2026, and
writes the records of the Formula 1 live-timing driver list to
outputs/generated/trackside-identity/team-colours.json (git-ignored).

  * Per session: TeamName, TeamColor, DriverNumber, Abbreviation, FullName, and the session id
    (``<year>_<Event_Name>``, the M09 form).
  * Per season and team: the distinct (TeamName, TeamColor) pairs with the sessions that
    carry them, so a rename or colour change inside a season is visible.

Never downloads: the cache is opened in offline mode and any session that cannot be loaded
from it is recorded as a gap instead of being guessed. It reads no telemetry files.

The web/lib/trackside/identity/colours.ts table is transcribed from this output by hand,
one source session per season and team.

Run from the repository root:
    .venv/Scripts/python.exe web/scripts/trackside-team-colours.py
"""

from __future__ import annotations

import json
import logging
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "data" / "cache"
OUT = ROOT / "outputs" / "generated" / "trackside-identity" / "team-colours.json"

EVENT_DIR = re.compile(r"^(\d{4})-(\d{2})-(\d{2})_(.+)$")


def cached_qualifying_sessions() -> list[dict]:
    """List cached qualifying sessions by directory layout: <year>/<date>_<Event>/<date>_Qualifying."""
    found = []
    for year_dir in sorted(p for p in CACHE.iterdir() if p.is_dir() and p.name.isdigit()):
        for event_dir in sorted(p for p in year_dir.iterdir() if p.is_dir()):
            m = EVENT_DIR.match(event_dir.name)
            if not m:
                continue
            q_dirs = sorted(p.name for p in event_dir.iterdir()
                            if p.is_dir() and p.name.endswith("_Qualifying"))
            for q in q_dirs:
                found.append({
                    "year": int(year_dir.name),
                    "event_name": m.group(4).replace("_", " "),
                    "session_id": f"{year_dir.name}_{m.group(4)}",
                    "qualifying_dir": q,
                })
    return found


def load_results(year: int, event_name: str):
    import fastf1

    session = fastf1.get_session(year, event_name, "Q")
    session.load(laps=False, telemetry=False, weather=False, messages=False)
    return session.results


def main() -> None:
    import fastf1

    logging.getLogger("fastf1").setLevel(logging.ERROR)
    fastf1.Cache.enable_cache(str(CACHE))
    fastf1.Cache.offline_mode(True)

    sessions_out: list[dict] = []
    gaps: list[dict] = []
    for s in cached_qualifying_sessions():
        try:
            res = load_results(s["year"], s["event_name"])
            drivers = [
                {
                    "driverNumber": str(r["DriverNumber"]),
                    "abbreviation": str(r["Abbreviation"]),
                    "fullName": str(r["FullName"]),
                    "teamName": str(r["TeamName"]),
                    "teamColor": str(r["TeamColor"]),
                }
                for _, r in res.iterrows()
            ]
            sessions_out.append({**s, "drivers": drivers})
            print(f"{s['session_id']:42s} {len(drivers)} drivers")
        except Exception as exc:  # recorded as a gap, never guessed
            gaps.append({**s, "error": f"{type(exc).__name__}: {exc}"})
            print(f"{s['session_id']:42s} GAP {type(exc).__name__}: {exc}")

    # season -> (teamName, teamColor) -> sessions
    teams: dict[int, dict[tuple[str, str], list[str]]] = defaultdict(lambda: defaultdict(list))
    for s in sessions_out:
        for team_name, colour in sorted({(d["teamName"], d["teamColor"]) for d in s["drivers"]}):
            teams[s["year"]][(team_name, colour)].append(s["session_id"])

    by_season = {
        str(year): [
            {"teamName": name, "teamColor": colour, "sessions": ids}
            for (name, colour), ids in sorted(entries.items())
        ]
        for year, entries in sorted(teams.items())
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        json.dumps(
            {
                "source": "Formula 1 live-timing driver list (TeamName, TeamColor), read offline "
                "through FastF1 session.results from the local cache. Results only.",
                "sessions": sessions_out,
                "teamsBySeason": by_season,
                "gaps": gaps,
            },
            indent=1,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(f"wrote {OUT}: {len(sessions_out)} sessions, {len(gaps)} gaps")


if __name__ == "__main__":
    main()
