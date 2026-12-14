"""Audit private cache records and compare the benchmark packages with recorded evidence."""
import argparse
import csv
import json
import math
import sqlite3
from collections import defaultdict
from pathlib import Path

from apex.corners.registration import METHODS
from apex.trackside import intermediates, models as m
from apex.trackside.config import Config
from apex.trackside.storage import Store, digest, stable_id

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = {"reference": m.Reference, "series": m.Series, "session-details": m.SessionDetails,
           "catalogue": m.Catalogue, "comparison-final": m.Comparison,
           "observations": m.Observations}


def audit(config, repair=False):
    store = Store(config.storage)
    records = defaultdict(list)
    repaired = 0
    for file in config.storage.glob("*/*.json"):
        record = json.loads(file.read_text(encoding="utf8"))
        payload, namespace = record["payload"], file.parent.name
        if digest(payload) != record["checksum"]:
            if not repair or namespace != "reference-inputs":
                raise ValueError(f"Checksum mismatch in {namespace}/{file.name}.")
            check = payload["check"]
            original_keys = {int(k): value for k, value in check["phase_support"].items()}
            reconstructed = payload | {"check": check | {"phase_support": original_keys}}
            if digest(reconstructed) != record["checksum"]:
                raise ValueError(f"Original checksum could not be reproduced for {file.name}.")
            fingerprint = payload["reference"]["provenance"]["input_fingerprint"]
            key = stable_id("geometry", [fingerprint, sorted(payload["calibration"][
                "excluded_teams"])])
            if file != store._path(namespace, key):
                raise ValueError(f"Recovered reference key does not match {file.name}.")
            intermediates.read_geometry(payload)
            store.write(namespace, key, payload)
            if store.read(namespace, key) is None:
                raise ValueError(f"Repaired reference did not validate for {file.name}.")
            repaired += 1
        schema = SCHEMAS.get(namespace)
        records[namespace].append(schema.model_validate(payload) if schema else payload)
        if namespace == "reference-inputs":
            intermediates.read_geometry(payload)
        elif namespace == "lap-tracks":
            intermediates.read_tracks(payload, METHODS)
    temporary = sum(1 for _ in config.storage.rglob("*.tmp"))
    databases = 0
    for cache in (config.input_cache, config.acquisition_cache):
        db = cache / "fastf1_http_cache.sqlite"
        if db.is_file():
            with sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True) as connection:
                if connection.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
                    raise ValueError("FastF1 SQLite cache integrity check failed.")
            databases += 1
    print(json.dumps({"records": sum(map(len, records.values())), "sqlite_checks": databases,
                      "unfinished_temp_files": temporary, "repaired_references": repaired,
                      "storage_bytes": {folder.name: sum(
                          file.stat().st_size for file in folder.glob("*.json"))
                          for folder in config.storage.iterdir() if folder.is_dir()}}))
    if temporary:
        raise ValueError("Unfinished temporary writes were preserved for inspection.")
    return records


def parity(records):
    comparisons = [p for p in records["comparison-final"] if p.mode == "official"]
    by_session = {p.session_id: p for p in comparisons}
    baku = by_session["2026_Azerbaijan_Grand_Prix"]
    expected = json.loads((ROOT / "tests/qualifying/data/baku2026_benchmark.json").read_text(
        encoding="utf8"))["battles"]["A"]
    roles = [baku.roles[r] for r in ("A", "B")]
    assert [r.lap_number for r in roles] == expected["fastf1_laps"]
    assert [r.driver_id.rsplit(":", 1)[1] for r in roles] == expected["car_numbers"]
    assert [r.timing.lap.value_ms for r in roles] == expected["official_ms"]
    assert baku.timing_delta.lap_ms == -expected["margin_ms"]
    ref, = (p for p in records["reference"] if p.reference_id == baku.reference_id)
    source = ROOT / "docs/research/m07/runs/baku-2026/A"
    with (source / "official_sectors.csv").open(encoding="utf8") as handle:
        official = [r for r in csv.DictReader(handle) if r["segment"] in ("S1", "S2", "S3")]
    for i, record in enumerate(official):
        assert roles[0].timing.sectors[i].value_ms == int(record["time_a_ms"])
        assert roles[1].timing.sectors[i].value_ms == int(record["time_b_ms"])
        assert baku.timing_delta.sector_ms[i] == int(record["delta_ms"])
    with (source / "zones.csv").open(encoding="utf8") as handle:
        zones = list(csv.DictReader(handle))
    assert len(zones) == len(ref.zones)
    for previous, current in zip(zones, ref.zones, strict=True):
        for source_key, wire_key in (("start_m", "start_m"), ("end_m", "end_m"),
                                     ("apex_ref_m", "min_speed_ref_m")):
            assert math.isclose(float(previous[source_key]), getattr(current, wire_key),
                                rel_tol=0, abs_tol=1e-6)
    # Suzuka compares against M07's verification summary. Bahrain compares against FIA
    # document 36. The latter stays provider-reported until the full FIA registry is checked.
    assert by_session["2025_Japanese_Grand_Prix"].timing_delta.lap_ms == -12
    assert by_session["2025_Bahrain_Grand_Prix"].timing_delta.lap_ms == -168
    for p in records["observations"]:
        withheld = [item for item in p.observations if item.quantity == "corner_time"]
        assert withheld and all(item.value is None for item in withheld)
    for p in records["comparison-final"]:
        assert all(v == "ready" for v in p.availability.values())
    print(json.dumps({"comparisons": len(records["comparison-final"]),
                      "baku_m03_m07_parity": True, "suzuka_bahrain_timing": True,
                      "corner_time_withheld": True}))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--benchmark-parity", action="store_true")
    parser.add_argument("--repair-reference-key-digest", action="store_true",
                        help="Repair the earlier integer-key checksum only if its exact "
                             "original digest can be independently reproduced.")
    args = parser.parse_args()
    records = audit(Config.from_env(), args.repair_reference_key_digest)
    if args.benchmark_parity:
        parity(records)


if __name__ == "__main__":
    main()
