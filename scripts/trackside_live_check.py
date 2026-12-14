"""Verify an authentic cold API request, raw-cache reuse, and prepared retrieval."""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from time import monotonic, sleep

import httpx

from apex.trackside import models as m
from apex.trackside.config import Config
from apex.trackside.service import ROOT
from apex.trackside.storage import Store, digest

from trackside_proxy_check import port

SESSION = "2025_Canadian_Grand_Prix"
BATTLE = {"mode": "official", "battle": "A"}
PARTS = {"timing", "elapsed", "reference", "distance", "observations"}


def read(response, model):
    response.raise_for_status()
    return m.Envelope[model].model_validate(response.json())


def log(**fields):
    print(json.dumps(fields), flush=True)


def server(output, name, config, run, *, acquire):
    addr = port()
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    environment = os.environ | {"TRACKSIDE_ALLOW_ACQUISITION": "1" if acquire else "0"}
    command = (
        "import logging, uvicorn; "
        "logging.basicConfig(level=logging.WARNING); "
        "logging.getLogger('apex.trackside').setLevel(logging.INFO); "
        f"uvicorn.run('apex.trackside.api:create_app', factory=True, host='127.0.0.1', "
        f"port={addr}, access_log=False)"
    )
    with (output / f"{name}.log").open("w", encoding="utf8") as stream:
        process = subprocess.Popen([sys.executable, "-u", "-c", command], env=environment,
                                   stdout=stream, stderr=subprocess.STDOUT, creationflags=flags)
        try:
            deadline = monotonic() + 60
            with httpx.Client(base_url=f"http://127.0.0.1:{addr}", timeout=10,
                              trust_env=False, headers={
                                  "X-Trackside-Key": os.environ["TRACKSIDE_ACCESS_KEY"]}) as client:
                while True:
                    if process.poll() is not None or monotonic() >= deadline:
                        raise RuntimeError(f"Loopback server did not start. See {name}.log.")
                    try:
                        catalogue = read(client.get(f"{ROOT}/catalog"), m.Catalogue).data
                        break
                    except httpx.ConnectError:
                        sleep(.15)
                return run(client, config, catalogue)
        finally:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=10)


def inspect_part(client, name, envelope):
    comp = envelope.data
    base = f"{ROOT}/comparisons/{comp.comparison_id}"
    if name == "timing":
        assert comp.timing_delta and comp.timing_delta.lap_ms is not None
        assert all(lap and lap.timing.lap.value_ms for lap in comp.roles.values())
        return None
    if name in ("elapsed", "distance"):
        response = client.get(f"{base}/series", params={"axis": name})
        part = read(response, m.Series)
        assert part.revision == envelope.revision and part.data.comparison_id == comp.comparison_id
        assert all(role and role.points for role in part.data.roles.values())
        assert all(role.coverage["speed_kmh"] for role in part.data.roles.values())
        return {"gzip_bytes": int(response.headers.get("content-length", 0)),
                "json_bytes": len(response.content)}
    reference = read(client.get(f"{ROOT}/references/{comp.reference_id}"), m.Reference)
    assert reference.revision == envelope.revision
    assert reference.data.line[0].station_m == 0
    assert reference.data.line[-1].station_m == reference.data.length_m
    if name == "reference":
        return {"zones": len(reference.data.zones), "markers": len(reference.data.markers)}
    for zone in reference.data.zones:
        observations = read(client.get(f"{base}/zones/{zone.zone_id}"), m.Observations)
        assert observations.revision == envelope.revision
        assert observations.data.reference_id == comp.reference_id
        timing = [item for item in observations.data.observations if item.quantity == "corner_time"]
        assert timing and all(item.evidence_level == "unavailable" and item.value is None
                              for item in timing)
    return {"zones_checked": len(reference.data.zones)}


def snapshot(config):
    cache = config.acquisition_cache
    return {str(p.relative_to(cache)): (p.stat().st_size, p.stat().st_mtime_ns)
            for p in cache.glob("2025/*Canadian_Grand_Prix/*_Qualifying/*.ff1pkl")}


def validate_canada_timing(comparison):
    """Cross-check against the published FIA qualifying classification."""
    assert comparison.session_id == SESSION and comparison.mode == "official"
    laps = [comparison.roles[role] for role in ("A", "B")]
    assert [lap.driver_id.rsplit(":", 1)[1] for lap in laps] == ["63", "1"]
    assert [lap.timing.lap.value_ms for lap in laps] == [70899, 71059]
    assert comparison.timing_delta.lap_ms == -160


def exercise(client, mode, selection, *, must_acquire):
    path = f"{ROOT}/sessions/{SESSION}/comparison"
    start = monotonic()
    submit = client.post(path, json=selection)
    assert submit.status_code == 202, submit.text[:300]
    job = read(submit, m.Job).data
    seen = {}
    early = {}
    late = {}
    limit = start + 650
    while monotonic() < limit:
        current = read(client.get(f"{ROOT}/jobs/{job.job_id}"), m.Job)
        state = current.data
        if state.stage not in seen:
            seen[state.stage] = round(monotonic() - start, 3)
            log(level=mode, stage=state.stage, elapsed_s=seen[state.stage],
                availability=state.availability)
        if state.state in ("failed", "cancelled"):
            raise RuntimeError(f"{mode} ended with {state.state}: {state.error!r}")
        if state.state == "succeeded":
            envelope = read(client.get(state.result_url), m.Comparison)
            assert current.revision == envelope.revision
            assert {name for name, value in envelope.data.availability.items() if value == "ready"} == PARTS
            break
        ready = {key for key, value in state.availability.items() if value == "ready"}
        if state.result_url and ready - early.keys():
            preview = read(client.get(state.result_url), m.Comparison)
            assert preview.revision == current.revision == preview.data.provenance.input_fingerprint
            assert preview.data.comparison_id == state.comparison_id
            for key in ready - early.keys():
                early[key] = round(monotonic() - start, 3)
                inspect_part(client, key, preview)
        sleep(.15)
    else:
        raise TimeoutError(f"{mode} exceeded the validation deadline.")
    assert ("acquiring" in seen) == must_acquire
    assert {"timing", "elapsed", "reference"} <= early.keys(), early
    for part in sorted(PARTS):
        late[part] = inspect_part(client, part, envelope)
    for part in ("A", "B"):
        record = envelope.data.roles[part].timing
        assert sum(s.value_ms for s in record.sectors) == record.lap.value_ms
    warm_started = monotonic()
    warm = read(client.post(path, json=selection), m.Comparison)
    assert digest(warm.model_dump(mode="json")) == digest(envelope.model_dump(mode="json"))
    log(level=mode, total_s=seen["complete"], warm_ms=round((monotonic() - warm_started) * 1000, 2),
        progressive_at_s=early, job_stages=seen, prepared_reuse=True, payloads=late,
        source=envelope.data.provenance.source,
        reasons=sorted({why.code for why in envelope.data.reasons}))
    return envelope


def cold(client, config, catalogue):
    own = next(row for row in catalogue.sessions if row.session_id == SESSION)
    assert own.availability == "discoverable"
    assert not snapshot(config)
    assert client.get(f"{ROOT}/sessions/{SESSION}").status_code == 409
    result = exercise(client, "uncached_session", BATTLE, must_acquire=True)
    assert result.data.provenance.source.startswith("FastF1")
    validate_canada_timing(result.data)
    files = snapshot(config)
    assert len(files) >= 3 and any("position_data" in p for p in files)
    log(cache_files=len(files), cache_bytes=sum(value[0] for value in files.values()))
    return result


def reopened(client, config, _catalogue, original):
    path = f"{ROOT}/sessions/{SESSION}"
    start = monotonic()
    prior = read(client.post(f"{path}/comparison", json=BATTLE), m.Comparison)
    assert digest(prior.model_dump(mode="json")) == digest(original.model_dump(mode="json"))
    log(level="prepared_comparison", restart_retrieval_ms=round((monotonic() - start) * 1000, 2))
    meta = read(client.get(path), m.SessionDetails).data
    laps = []
    for role in ("A", "B"):
        original_lap = prior.data.roles[role]
        laps.append(next(lap.lap_id for lap in meta.laps if lap.selectable
                         and lap.telemetry == "available" and lap.driver_id == original_lap.driver_id
                         and lap.lap_id != original_lap.lap_id))
    before = snapshot(config)
    free = exercise(client, "cached_session", {"mode": "free", "lap_a": laps[0], "lap_b": laps[1]},
                    must_acquire=False)
    assert free.data.reference_id == prior.data.reference_id
    assert snapshot(config) == before
    log(prepared_reference_reused=True, offline_source_cache_unchanged=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("catalogue_store", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    config = Config.from_env()
    roots = (config.input_cache, config.acquisition_cache)
    if any(list(p.glob("2025/*Canadian_Grand_Prix/*_Qualifying/*.ff1pkl")) for p in roots):
        raise RuntimeError("Canada 2025 is already in one of the FastF1 caches.")
    saved = Store(args.catalogue_store).read("catalogue", "schedule", m.Catalogue)
    if saved is None:
        raise RuntimeError("Supply the private store containing the validated historical catalogue.")
    args.output.mkdir(parents=True, exist_ok=True)
    Store(config.storage).write("catalogue", "schedule", saved)
    result = server(args.output, "cold", config, cold, acquire=True)
    server(args.output, "offline", config, lambda *args: reopened(*args, result), acquire=False)


if __name__ == "__main__":
    main()
