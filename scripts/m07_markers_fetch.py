"""Metadata-only fetch of circuit corner and marshal-sector markers for the M07 sessions.

Owner authorisation: the M07 remediation assignment (28 Nov 2026) approves the metadata-only
retrieval of circuit markers for the permitted, already cached M07 development sessions.

For each session this script:
  1. applies the M06 dataset firewall (development sessions only);
  2. loads the session's own metadata from the local FastF1 cache, offline, to read its
     circuit key (no laps, telemetry, weather or messages are loaded);
  3. switches FastF1 online for exactly one request, the MultiViewer circuit endpoint
     /api/v1/circuits/{circuit_key}/{year} that FastF1's Session.get_circuit_info() uses, and
     refuses any other URL;
  4. records the URL, HTTP status, size and SHA-256 of the response, the retrieval time and
     the marker counts in docs/research/m07/results/circuit_marker_acquisition.csv.

The response is stored by FastF1 in its own HTTP cache (data/cache, git-ignored), from which
the offline backend then reads it. No telemetry or session data is requested.

    python scripts/m07_markers_fetch.py
"""
from __future__ import annotations

import hashlib
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

import fastf1
import pandas as pd
from fastf1.mvapi import api as mv
from fastf1.req import Cache

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from m07_fia_fetch import SESSIONS  # noqa: E402

from apex.validation.catalogue import session_role  # noqa: E402

CACHE = ROOT / "data" / "cache"
OUT = ROOT / "docs" / "research" / "m07" / "results" / "circuit_marker_acquisition.csv"


def main() -> int:
    logging.getLogger("fastf1").setLevel(logging.ERROR)
    fastf1.Cache.enable_cache(str(CACHE))
    seen: list[tuple[str, int, bytes]] = []
    real = Cache.requests_get

    def logged(url, **kw):
        if not url.startswith(f"{mv.PROTO}://{mv.HOST}/api/v1/circuits/"):
            raise RuntimeError(f"refused non-marker request: {url}")
        r = real(url, **kw)
        seen.append((url, r.status_code, r.content))
        return r

    rows = []
    for year, event in SESSIONS:
        if session_role(year, event, "", "Q") != "development":
            raise SystemExit(f"{year} {event}: not a development session")
        fastf1.Cache.offline_mode(True)
        s = fastf1.get_session(year, event, "Q")
        s.load(laps=False, telemetry=False, weather=False, messages=False)
        key = int(s.session_info["Meeting"]["Circuit"]["Key"])
        loc = str(s.event["Location"])
        if session_role(year, str(s.event["EventName"]), loc, "Q") != "development":
            raise SystemExit(f"{year} {event} ({loc}): not a development session")
        seen.clear()
        fastf1.Cache.offline_mode(False)
        Cache.requests_get = logged
        try:
            data = mv.get_circuit(year=year, circuit_key=key)
        finally:
            Cache.requests_get = real
            fastf1.Cache.offline_mode(True)
        url, status, content = seen[-1] if seen else (None, None, b"")
        rows.append({
            "year": year, "event": event, "location": loc, "circuit_key": key,
            "url": url, "http_status": status, "bytes": len(content),
            "sha256": hashlib.sha256(content).hexdigest() if content else None,
            "requests": len(seen),
            "retrieved_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "fastf1": fastf1.__version__,
            "corners": len((data or {}).get("corners") or []),
            "marshal_sectors": len((data or {}).get("marshalSectors") or []),
            "marshal_lights": len((data or {}).get("marshalLights") or []),
            "rotation_deg": (data or {}).get("rotation")})
        r = rows[-1]
        print(f"{year} {event} ({loc}, key {key}): HTTP {status}, {r['corners']} corners, "
              f"{r['marshal_sectors']} marshal sectors, {r['requests']} request(s)")
    pd.DataFrame(rows).to_csv(OUT, index=False)
    print(f"wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
