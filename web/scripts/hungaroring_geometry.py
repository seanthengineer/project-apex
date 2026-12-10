"""Hungaroring outline for the landing page's Trackside object (M10 visual refinement).

Source: OpenStreetMap, the two ways tagged name=Hungaroring, highway=raceway,
sport=motor (way 231328650, 426 nodes, and way 1333262244, 4 nodes, which
closes the loop at the pit straight). OpenStreetMap data is (c) OpenStreetMap
contributors and available under the Open Database Licence (ODbL 1.0,
https://www.openstreetmap.org/copyright). The generated coordinate file is a
derivative of that database and is itself offered under the ODbL; wherever the
outline is shown, the site credits "(c) OpenStreetMap contributors".

Why OSM: it is a reliable, openly licensed survey of the real circuit. Circuit
outlines in the F1 data the project uses (FastF1 position samples) are provider
telemetry and are not redistributed for decoration; an earlier candidate
(bacinger/f1-circuits) was rejected because its outlines were traced from an
unattributed Google My Maps layer.

What is written: web/components/home/hungaroring.ts, the closed centreline
resampled to N points at equal arc length by linear interpolation between OSM
nodes (no smoothing, no simplification beyond resampling), in a local
north-up frame (x east, y north) centred on the bounding box and scaled so the
larger extent is 1. Real length, extent and the tagged track width are kept
alongside, in metres.

Run from the repository root, either from a saved Overpass response:
    .venv/Scripts/python.exe web/scripts/hungaroring_geometry.py --osm <response.json>
or fetching it (one small Overpass API request; the response is saved to the
git-ignored outputs/generated/m10-visual-refinement/hungaroring-osm.json):
    .venv/Scripts/python.exe web/scripts/hungaroring_geometry.py --fetch
"""

from __future__ import annotations

import argparse
import json
import math
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "web" / "components" / "home" / "hungaroring.ts"
SAVED = ROOT / "outputs" / "generated" / "m10-visual-refinement" / "hungaroring-osm.json"

WAYS = (231328650, 1333262244)
OVERPASS = "https://overpass-api.de/api/interpreter"
N_POINTS = 360
EARTH_R = 6_371_008.8  # mean Earth radius, m


def fetch() -> dict:
    query = f"[out:json][timeout:25];way(id:{','.join(map(str, WAYS))});out geom;"
    data = urllib.parse.urlencode({"data": query}).encode()
    req = urllib.request.Request(OVERPASS, data=data, headers={"User-Agent": "apex-research-site/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        raw = json.load(r)
    SAVED.parent.mkdir(parents=True, exist_ok=True)
    SAVED.write_text(json.dumps(raw), encoding="utf-8")
    return raw


def join_loop(ways: list[list[tuple[float, float]]]) -> list[tuple[float, float]]:
    """Chain the ways end to start (reversing where needed) into one closed ring."""
    ring = list(ways[0])
    rest = [list(w) for w in ways[1:]]
    while rest:
        for i, w in enumerate(rest):
            if w[0] == ring[-1]:
                ring += w[1:]
            elif w[-1] == ring[-1]:
                ring += w[::-1][1:]
            else:
                continue
            rest.pop(i)
            break
        else:
            raise ValueError("ways do not join end to end")
    if ring[0] != ring[-1]:
        raise ValueError("the joined ways do not close")
    return ring[:-1]


def main() -> None:
    ap = argparse.ArgumentParser()
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--osm", type=Path, help="a saved Overpass JSON response (out geom)")
    src.add_argument("--fetch", action="store_true", help="query the Overpass API once")
    args = ap.parse_args()

    raw = fetch() if args.fetch else json.loads(args.osm.read_text(encoding="utf-8"))
    by_id = {e["id"]: e for e in raw["elements"] if e["type"] == "way"}
    ways = []
    for wid in WAYS:
        tags = by_id[wid].get("tags", {})
        assert tags.get("name") == "Hungaroring" and tags.get("sport") == "motor", (wid, tags)
        ways.append([(g["lat"], g["lon"]) for g in by_id[wid]["geometry"]])
    ring = join_loop(ways)
    width = float(by_id[1333262244]["tags"].get("width", "nan"))

    lat = np.radians([p[0] for p in ring])
    lon = np.radians([p[1] for p in ring])
    lat0 = lat.mean()
    x = EARTH_R * math.cos(lat0) * (lon - lon.mean())
    y = EARTH_R * (lat - lat0)
    pts = np.column_stack([x, y])

    # Equal arc length resampling of the closed polyline.
    closed = np.vstack([pts, pts[:1]])
    seg = np.linalg.norm(np.diff(closed, axis=0), axis=1)
    s = np.concatenate([[0.0], np.cumsum(seg)])
    length = s[-1]
    t = np.linspace(0.0, length, N_POINTS, endpoint=False)
    res = np.column_stack([np.interp(t, s, closed[:, 0]), np.interp(t, s, closed[:, 1])])

    lo, hi = res.min(axis=0), res.max(axis=0)
    extent = hi - lo
    centre = (lo + hi) / 2
    scale = extent.max()
    norm = (res - centre) / scale

    # Tightest turn (three-point circumradius over +/- 3 samples, about 36 m apart).
    k = 3
    a, b, c = np.roll(res, k, axis=0), res, np.roll(res, -k, axis=0)
    ab = np.linalg.norm(b - a, axis=1)
    bc = np.linalg.norm(c - b, axis=1)
    ca = np.linalg.norm(a - c, axis=1)
    cross = np.abs((b - a)[:, 0] * (c - a)[:, 1] - (b - a)[:, 1] * (c - a)[:, 0])
    radius = np.where(cross > 1e-9, ab * bc * ca / (2 * np.maximum(cross, 1e-9)), np.inf)

    body = ",\n    ".join(f"[{px:.4f}, {py:.4f}]" for px, py in norm)
    ts = f'''/*
 * The Hungaroring, closed centreline (generated by web/scripts/hungaroring_geometry.py; do not edit).
 *
 * Source: OpenStreetMap ways {WAYS[0]} and {WAYS[1]} (name=Hungaroring, highway=raceway, sport=motor).
 * (c) OpenStreetMap contributors. Data available under the Open Database Licence (ODbL 1.0):
 * https://www.openstreetmap.org/copyright. This derived coordinate list is offered under the same licence.
 *
 * {N_POINTS} points at equal arc length, linear between OSM nodes, no smoothing. North-up local frame
 * (x east, y north), centred on the bounding box, scaled so the larger extent is 1. Illustration geometry
 * for the landing page's Trackside object; it is not used in any analysis.
 */
export const HUNGARORING = {{
  attribution: "© OpenStreetMap contributors",
  licence: "ODbL 1.0",
  /** Centreline length, m. */
  lengthM: {length:.1f},
  /** Bounding box, m: east-west, north-south. */
  extentM: [{extent[0]:.1f}, {extent[1]:.1f}] as const,
  /** Track width tagged on way {WAYS[1]}, m. */
  widthM: {width:g},
  /** Tightest three-point turn radius of the resampled line, m. */
  minRadiusM: {radius.min():.1f},
  points: [
    {body},
  ] as const satisfies readonly (readonly [number, number])[],
}};
'''
    OUT.write_text(ts, encoding="utf-8")
    print(f"ring {len(ring)} nodes, length {length:.1f} m, extent {extent[0]:.1f} x {extent[1]:.1f} m")
    print(f"tagged width {width} m, tightest radius {radius.min():.1f} m")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
