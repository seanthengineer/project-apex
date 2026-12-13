"""Screen a Trackside catalogue against a pinned geographic centreline archive."""

import argparse
import csv
import json
import re
from pathlib import Path
from zipfile import ZipFile

import numpy as np

RADIUS_M = 6378137.0
SAMPLES = 512
SOURCE_REVISION = "fda4a2f74728fa033c81ba8d3b628966a4a095d2"
VENUES = {
    "Austin": "us-2012", "Baku": "az-2016", "Barcelona": "es-1991",
    "Budapest": "hu-1986", "Hockenheim": "de-1932", "Imola": "it-1953",
    "Istanbul": "tr-2005", "Jeddah": "sa-2021", "Las Vegas": "us-2023",
    "Le Castellet": "fr-1969", "Lusail": "qa-2004", "Madrid": "es-2026",
    "Marina Bay": "sg-2008", "Melbourne": "au-1953", "Mexico City": "mx-1962",
    "Miami Gardens": "us-2022", "Monaco": "mc-1929", "Montréal": "ca-1978",
    "Monza": "it-1922", "Mugello": "it-1914", "Nürburgring": "de-1927",
    "Portimão": "pt-2008", "Sakhir": "bh-2002", "Sepang": "my-1999",
    "Shanghai": "cn-2004", "Silverstone": "gb-1948", "Sochi": "ru-2014",
    "Spa-Francorchamps": "be-1925", "Spielberg": "at-1969", "Suzuka": "jp-1962",
    "São Paulo": "br-1940", "Yas Marina": "ae-2009", "Zandvoort": "nl-1948",
}


def _close(points):
    points = np.asarray(points)
    if len(points) < 3 or not np.isfinite(points).all():
        raise ValueError("Incomplete or non-finite line")
    points = points[np.r_[True, np.diff(points) != 0]]
    if len(np.unique(points)) < 3:
        raise ValueError("Degenerate line")
    return points if points[-1] == points[0] else np.r_[points, points[0]]


def _regular(points):
    distance = np.r_[0, np.cumsum(abs(np.diff(points)))]
    return np.interp(np.arange(SAMPLES) / SAMPLES * distance[-1], distance, points)


def _fit(a, b):
    centred = a - a.mean()
    scale = np.vdot(centred, b - b.mean()) / np.vdot(centred, centred)
    return scale, b.mean() - scale * a.mean()


def _nearest(points, route):
    begin = route[:-1]
    segment = np.diff(route)
    offsets = points[:, None] - begin
    fractions = np.clip((offsets * segment.conj()).real / abs(segment)**2, 0, 1)
    projection = begin + fractions * segment
    columns = abs(points[:, None] - projection).argmin(axis=1)
    return projection[np.arange(len(points)), columns]


def align(local, geographic, ground_scale):
    """Find a proper similarity, then measure both directions of paved-route agreement."""
    src, dst = _regular(_close(local)), _regular(geographic)
    best = float("inf")
    for path in (dst, dst[::-1]):
        for shift in range(SAMPLES):
            ordered = np.roll(path, shift)
            a, b = _fit(src, ordered)
            error = np.mean(abs(src * a + b - ordered)**2)
            if error < best:
                best, transform = error, (a, b)
    a, b = transform
    for _ in range(70):
        projected = src * a + b
        c, d = _fit(src, _nearest(projected, geographic))
        if np.max(abs(src * c + d - projected)) < 0.001:
            break
        a, b = c, d
    line = _close(local * a + b)
    mapped = _regular(line)
    errors = ground_scale * np.r_[
        abs(mapped - _nearest(mapped, geographic)),
        abs(dst - _nearest(dst, line)),
        abs(line[:-1] - _nearest(line[:-1], geographic)),
        abs(geographic[:-1] - _nearest(geographic[:-1], line)),
    ]
    p95, maximum = np.quantile(errors, .95), errors.max()
    scale = abs(a) * ground_scale
    return a, b, {
        "p95M": float(p95), "maxM": float(maximum), "groundScale": float(scale),
        "eligible": bool(((p95 <= 6 and maximum <= 16) or (p95 <= 8 and maximum <= 10))
                         and .95 <= scale <= 1.05),
    }


def _candidate(reference, route, source):
    coordinates = np.asarray(route, dtype=float)
    if coordinates.ndim != 2 or coordinates.shape[1] != 2:
        raise ValueError("Expected a geographic LineString")
    lon, lat = np.radians(coordinates.T)
    if np.any(abs(lat) >= np.radians(85.05112878)) or np.any(abs(lon) > np.pi):
        raise ValueError("Geographic coordinates outside Web Mercator bounds")
    geographic = RADIUS_M * (lon + 1j * np.arcsinh(np.tan(lat)))
    origin = geographic.mean()
    geographic = _close(geographic - origin)
    stations, x, y = np.array([
        [p["station_m"], p["x_m"], p["y_m"]] for p in reference["line"]
    ]).T
    if not np.isfinite(stations).all() or stations[0] != 0 or np.any(np.diff(stations) <= 0):
        raise ValueError("Invalid reference station order")
    a, b, evidence = align(x + 1j*y, geographic, np.cos(lat.mean()))
    sample_stations = np.linspace(0, reference["length_m"], 24, endpoint=False)
    mapped = a * np.interp(sample_stations, stations, x + 1j*y) + b + origin
    fit = [
        {
            "stationM": float(station), "longitude": float(np.degrees(position.real/RADIUS_M)),
            "latitude": float(np.degrees(np.arctan(np.sinh(position.imag/RADIUS_M)))), "source": source,
        }
        for station, position in zip(sample_stations, mapped, strict=True)
    ]
    return {
        "sessionId": reference["session_id"], "referenceId": reference["reference_id"],
        "classification": "visual", "visualEvidence": evidence, "fit": fit,
        "attribution": "Vantor, Earthstar Geographics, and the GIS User Community",
    }


def _registered_line(reference, registration):
    stations, x, y = np.array([
        [p["station_m"], p["x_m"], p["y_m"]] for p in reference["line"]
    ]).T
    local = x + 1j*y
    def controls(anchors):
        distance, longitude, latitude = np.array([
            (p["stationM"], p["longitude"], p["latitude"]) for p in anchors
        ], dtype=float).T
        if (not np.isfinite([distance, longitude, latitude]).all() or np.any(distance < 0)
                or np.any(distance >= reference["length_m"]) or np.any(abs(latitude) >= 85.05112878)
                or np.any(abs(longitude) >= 180)):
            raise ValueError("Invalid registration control")
        lon, lat = np.radians([longitude, latitude])
        return (np.interp(distance, stations, local),
                RADIUS_M * (lon + 1j*np.arcsinh(np.tan(lat))), np.cos(lat))

    precise = registration.get("classification", "precision") == "precision"
    anchors = registration["fit"]
    if len(anchors) < (3 if precise else 8):
        raise ValueError("Insufficient fit controls")
    fit_local, mercator, ground = controls(anchors)
    centred = fit_local - fit_local.mean()
    xx, yy = np.sum(centred.real**2), np.sum(centred.imag**2)
    xy = np.sum(centred.real * centred.imag)
    if not xx * yy - xy**2 > .001 * (xx + yy)**2:
        raise ValueError("Degenerate fit controls")
    a, b = _fit(fit_local, mercator)
    rms = np.sqrt(np.mean((abs(a * fit_local + b - mercator) * ground)**2))
    if not np.isfinite([a, b]).all() or not abs(a) > 0 or not rms <= (8 if precise else 6):
        raise ValueError("Unusable existing registration")
    if precise:
        check, observed, check_scale = controls(registration["check"])
        all_controls = np.concatenate([fit_local, check])
        distances = abs(all_controls[:, None] - all_controls)[np.tril_indices(len(all_controls), -1)]
        if np.any(distances <= 8) or not np.all(abs(a * check + b - observed) * check_scale <= 8):
            raise ValueError("Existing registration failed independent checks")
    line = a * np.interp(np.linspace(0, reference["length_m"], 1025), stations, local) + b
    return np.degrees(np.stack([line.real/RADIUS_M, np.arctan(np.sinh(line.imag/RADIUS_M))], axis=1)).tolist()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalogue", type=Path, help="Coverage CSV with session, venue and candidate layout")
    parser.add_argument("archive", type=Path, help="Pinned bacinger/f1-circuits ZIP")
    parser.add_argument("output", type=Path)
    parser.add_argument("stores", type=Path, nargs="+")
    parser.add_argument("--layout-registry", type=Path, help="Write reusable geographic layouts for local runtime")
    parser.add_argument("--reviewed-manifests", type=Path, help="Prefer qualified registered layouts when available")
    parser.add_argument("--layout-overrides", type=Path, help="Source-backed alternate layout and imagery bindings")
    args = parser.parse_args()
    args.output.mkdir(parents=True)
    with args.catalogue.open(encoding="utf-8-sig", newline="") as stream:
        catalogue = list(csv.DictReader(stream))
    with ZipFile(args.archive) as archive:
        routes = {}
        for name in archive.namelist():
            if name.startswith(f"f1-circuits-{SOURCE_REVISION}/circuits/") and name.endswith(".geojson"):
                feature = json.loads(archive.read(name))["features"][0]["geometry"]
                if feature["type"] == "LineString":
                    routes[Path(name).stem] = feature["coordinates"]
    if not routes:
        parser.error("The archive contains no LineStrings from the pinned source revision.")
    overrides = (json.loads(args.layout_overrides.read_text(encoding="utf-8"))
                 if args.layout_overrides else {"sessions": {}, "layouts": {}})
    override_sessions, override_layouts = overrides["sessions"], overrides["layouts"]
    if set(override_sessions) - {row["session_id"] for row in catalogue}:
        parser.error("A layout override binds a session outside the catalogue.")
    if set(override_sessions.values()) - set(override_layouts):
        parser.error("A layout override binds a session to an undefined layout.")
    for key, layout in override_layouts.items():
        if not isinstance(layout.get("coordinates"), list) or not 8 <= len(layout["coordinates"]) <= 2048:
            parser.error(f"Layout {key} needs a geographic LineString with 8 to 2048 points.")
        if "pavementReview" in layout:
            review = layout["pavementReview"]
            if (not isinstance(review, dict) or not isinstance(review.get("evidence"), str)
                    or not review["evidence"].strip()
                    or type(review.get("p95LimitM")) not in (int, float) or not 0 < review["p95LimitM"] <= 10
                    or type(review.get("maxLimitM")) not in (int, float) or not 0 < review["maxLimitM"] <= 17):
                parser.error(f"Layout {key} needs documented pavement review and bounded visual residual limits.")
        if "imagery" not in layout:
            continue
        imagery = layout["imagery"]
        if not isinstance(imagery, dict):
            parser.error(f"Layout {key} needs a Wayback imagery record.")
        release = imagery.get("release")
        attribution = imagery.get("attribution")
        if type(release) is not int or not 0 < release < 2**53 or not isinstance(attribution, str) or not attribution.strip():
            parser.error(f"Layout {key} needs a valid Wayback release and attribution.")
        dates = imagery.get("captureDates")
        if not isinstance(dates, list) or not dates or not all(
            isinstance(item, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", item) for item in dates
        ):
            parser.error(f"Layout {key} needs at least one Wayback acquisition date in YYYY-MM-DD format.")
    if args.layout_registry:
        sessions = {}
        layouts = {}
        for row in catalogue:
            session, venue = row["session_id"], row["venue"]
            year = int(session[:4])
            # The source archive describes recent routes. Exclude known earlier layouts
            # and unusual configurations which require their own source geometry.
            epoch_start = {"Barcelona": 2023, "Melbourne": 2022, "Yas Marina": 2021, "Marina Bay": 2025}
            if (year < epoch_start.get(venue, 2018) or "Sakhir_Grand_Prix" in session
                    or row["status"].startswith("Historical route incompatible")):
                continue
            identifier = VENUES.get(venue)
            if identifier in routes:
                layouts[identifier] = {
                    "coordinates": routes[identifier],
                    "source": f"https://github.com/bacinger/f1-circuits/blob/{SOURCE_REVISION}/circuits/{identifier}.geojson",
                }
                sessions[session] = identifier
        layouts.update(override_layouts)
        sessions.update(override_sessions)
    references = {}
    for store in args.stores:
        for path in (store / "reference").glob("*.json"):
            try:
                ref = json.loads(path.read_text(encoding="utf-8"))["payload"]
                if (ref["provenance"]["data_kind"] == "provider"
                        and re.fullmatch(r"ref-[a-f0-9]{32}", ref["reference_id"])):
                    references.setdefault(ref["session_id"], {})[ref["reference_id"]] = ref
            except (ValueError, OSError, KeyError, TypeError):
                print(f"Unreadable reference envelope: {path.name}")
    if args.layout_registry:
        if args.reviewed_manifests:
            reviewed = {}
            for item in sorted(args.reviewed_manifests.glob("ref-*.json")):
                try:
                    (registration,) = json.loads(item.read_text(encoding="utf-8-sig"))
                    sid = registration["sessionId"]
                    key = sessions.get(sid)
                    ref = references.get(sid, {}).get(registration["referenceId"])
                    precise = registration.get("classification", "precision") == "precision"
                    evidence = registration.get("visualEvidence", {})
                    if (not key or key in override_layouts or ref is None or (not precise and (
                        not evidence.get("accepted") or not evidence.get("browserReview")
                    ))):
                        continue
                    rank = (precise, sid)
                    if key not in reviewed or rank > reviewed[key]:
                        coordinates = _registered_line(ref, registration)
                        if not np.isfinite(coordinates).all():
                            raise ValueError("Non-finite registered layout")
                        reviewed[key] = rank
                        layouts[key] = {
                            "coordinates": coordinates,
                            "source": f"Reviewed Trackside registration for {sid}, {registration['referenceId']}",
                        }
                except (OSError, ValueError, TypeError, KeyError, AttributeError):
                    print(f"Unreadable reviewed manifest: {item.name}")
        with args.layout_registry.open("x", encoding="utf-8") as stream:
            json.dump({"sessions": sessions, "layouts": layouts}, stream)
    report = []
    for row in catalogue:
        session, venue = row["session_id"], row["venue"]
        identifier = sessions.get(session) if args.layout_registry else override_sessions.get(session, VENUES.get(venue))
        layout = layouts.get(identifier) if args.layout_registry else override_layouts.get(identifier)
        route = layout["coordinates"] if layout else routes.get(identifier)
        result = {"session": session, "venue": venue, "layout": identifier, "source": layout["source"] if layout else identifier}
        report.append(result)
        if (not route or (not args.layout_registry and not layout)) and row["status"].startswith("Historical route incompatible"):
            result["screen"] = "historical imagery incompatible"
            continue
        if route is None or not references.get(session):
            result["screen"] = "no geographic line" if route is None else "no prepared provider reference"
            continue
        result["references"] = {}
        for ref_id, reference in references[session].items():
            source = layout["source"] if layout else (
                f"https://github.com/bacinger/f1-circuits/blob/{SOURCE_REVISION}/circuits/{identifier}.geojson"
            )
            try:
                candidate = _candidate(reference, route, source)
            except (ValueError, KeyError, TypeError, IndexError) as error:
                result["references"][ref_id] = {"eligible": False, "reason": str(error)}
                continue
            if imagery := (layout or {}).get("imagery"):
                candidate.update(archiveRelease=imagery["release"], attribution=imagery["attribution"])
            if pavement := (layout or {}).get("pavementReview"):
                evidence = candidate["visualEvidence"]
                evidence["reviewedPavement"] = pavement
                evidence["eligible"] |= (evidence["p95M"] <= pavement["p95LimitM"] <= 10
                                         and evidence["maxM"] <= pavement["maxLimitM"] <= 17
                                         and .95 <= evidence["groundScale"] <= 1.05)
            result["references"][ref_id] = candidate["visualEvidence"]
            if candidate["visualEvidence"]["eligible"]:
                (args.output / f"{ref_id}.json").write_text(json.dumps([candidate], indent=2), encoding="utf-8")
        result["screen"] = "candidate available" if any(
            record["eligible"] for record in result["references"].values()
        ) else "centreline shape mismatch"
    (args.output / "coverage.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    groups = {}
    for result in report:
        layout = result["layout"]
        if layout is not None:
            groups.setdefault(result["venue"], {}).setdefault(layout, []).append(result["session"])
    (args.output / "layout-groups.json").write_text(json.dumps(groups, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
