"""Trackside wire, queue, cache, eligibility and serving regressions."""
# ruff: noqa: E402
import json
import os
from pathlib import Path
from threading import Event
from time import monotonic, sleep

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient
from pydantic import ValidationError

from apex.trackside import models as m, observations, series, storage
from apex.trackside.api import create_app
from apex.trackside.config import Config
from apex.trackside.jobs import Jobs, ServiceError
from apex.trackside.provider import Loaded, Provider
from apex.trackside.storage import Store

FIXTURE = (Path(__file__).resolve().parents[2] /
           "contracts/trackside/v1/fixtures/workstation.json")


@pytest.fixture
def fixture():
    return json.loads(FIXTURE.read_text(encoding="utf8"))["responses"]


def test_fixture_envelopes_validate(fixture):
    for path, wire in fixture.items():
        if path == "/catalog":
            schema = m.Catalogue
        elif path.startswith("/references/"):
            schema = m.Reference
        elif path.startswith("/jobs/"):
            schema = m.Job
        elif "/zones/" in path:
            schema = m.Observations
        elif "/series?" in path:
            schema = m.Series
        elif "/comparison?" in path:
            schema = m.Comparison
        else:
            schema = m.SessionDetails
        validated = m.Envelope[schema].model_validate(wire)
        assert validated.revision == "synthetic-v1"
    comp = m.Envelope[m.Comparison].model_validate(
        fixture["/sessions/2026_Synthetic_Grand_Prix/comparison?mode=official&battle=A"]).data
    assert comp.timing_delta.lap_ms == -1600
    assert comp.roles["A"].timing.lap.value_ms != comp.roles["B"].timing.lap.value_ms


@pytest.mark.parametrize("row,expected", [
    (dict(eligibility="conditional", comparison="robust", delta=8, delta_D=8),
     ("measured", 8, 8)),
    (dict(eligibility="exploratory", comparison="reversed", delta=7, delta_D=7,
          delta_low=-3, delta_high=8), ("exploratory", None, None)),
    (dict(eligibility="prohibited", comparison="within_resolution", delta=0.1,
          delta_D=0.1, delta_low=0.01, delta_high=0.2), ("measured", None, None)),
    (dict(eligibility="conditional", measurement_status="disqualified", delta_D=7),
     ("unavailable", None, None)),
    (dict(eligibility="conditional", comparison="unsupported"),
     ("unavailable", None, None)),
])
def test_policy_mapping(row, expected, fixture):
    raw = fixture["/catalog"]["data"]["provenance"]
    record = observations.serialize(row | {"quantity": "min_speed_kmh"}, "pair",
                                    m.Provenance.model_validate(raw))
    assert (record.evidence_level, record.value, record.per_method.get("D")) == expected
    if record.evidence_level == "unavailable":
        with pytest.raises(ValidationError):
            m.Measurement.model_validate(record.model_dump() | {"value": 1})


def test_store_integrity_and_invalidation(tmp_path, monkeypatch):
    store = Store(tmp_path)
    source = tmp_path / "source"
    source.write_bytes(b"one")
    stamp = source.stat()
    monkeypatch.setattr(storage, "time_ns", lambda: stamp.st_mtime_ns)
    key = store.fingerprint([source], "test")
    assert key == store.fingerprint([source], "test")
    source.write_bytes(b"two")
    # Windows may retain the same timestamp on a fast, same-length rewrite.
    os.utime(source, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
    monkeypatch.setattr(storage, "time_ns", lambda: stamp.st_mtime_ns + 2_000_000_000)
    assert key != store.fingerprint([source], "test")
    store.write("test", "key", {"value": 1})
    assert store.read("test", "key") == {"value": 1}
    next((tmp_path / "test").glob("*.json")).write_text(
        '{"checksum":"invalid","payload":{"value":2}}')
    assert store.read("test", "key") is None
    store.write("test", "integer-keys", {"zones": {1: 2, 2: 3, 10: 4}})
    assert store.read("test", "integer-keys") == {"zones": {"1": 2, "2": 3, "10": 4}}


def _wait(jobs, ident):
    deadline = monotonic() + 3
    while monotonic() < deadline:
        snapshot = jobs.get(ident)
        if snapshot.state in ("succeeded", "failed", "cancelled"):
            return snapshot
        sleep(0.01)
    pytest.fail("job did not become terminal")


def test_dedup_cancel_and_retry():
    jobs = Jobs(1, 2, 10)
    entered = Event()
    release = Event()

    def hold(report):
        report("loading", "Reading cache.")
        entered.set()
        release.wait(2)
        report()
        return "/ready"

    try:
        a = jobs.submit("pair", "comparison", "one", hold)
        assert entered.wait(2)
        b = jobs.submit("pair", "comparison", "one", hold)
        assert a.job_id == b.job_id
        q = jobs.submit("other", "session", "two", hold)
        assert jobs.get(q.job_id).state == "queued"
        with pytest.raises(ServiceError) as error:
            jobs.submit("overflow", "session", "three", hold)
        assert error.value.detail.code == "queue_full"
        jobs.cancel(a.job_id)
        release.set()
        assert _wait(jobs, a.job_id).state == "cancelled"
        assert _wait(jobs, q.job_id).state == "succeeded"
        retry = jobs.submit("pair", "comparison", "one", lambda report: "/ready")
        assert retry.job_id != a.job_id
        assert _wait(jobs, retry.job_id).result_url == "/ready"
    finally:
        release.set()
        jobs.shutdown()


def test_job_timeout_and_recovery():
    jobs = Jobs(1, 2, 0.01)

    def slow(report):
        sleep(0.04)
        report()

    try:
        expired = jobs.submit("slow", "session", "one", slow)
        assert _wait(jobs, expired.job_id).error.code == "processing_timeout"
        retry = jobs.submit("slow", "session", "one", lambda report: "/ready")
        assert _wait(jobs, retry.job_id).state == "succeeded"
    finally:
        jobs.shutdown()


def test_cache_independent_catalogue_and_reserved_circuits_are_accessible(tmp_path):
    config = Config(tmp_path / "store", tmp_path / "inputs", tmp_path / "writes",
                    tmp_path / "fia", last_year=2026)
    store = Store(config.storage)
    provider = Provider(config, store)
    assert len(provider.catalogue().sessions) == 0
    uncached = provider.summary(2025, "Bahrain Grand Prix", 4, "Sakhir", "2025-04-12")
    provider.summaries[uncached.session_id] = uncached
    assert provider.fingerprint(uncached.session_id) is None
    assert provider.catalogue().sessions[0].availability == "discoverable"
    reserved = provider.summary(2026, "Belgian Grand Prix", 15, "Spa", "2026-07-18")
    provider.summaries[reserved.session_id] = reserved
    # Reserved research circuits, and Barcelona, are ordinary sessions for Trackside.
    assert provider.get(reserved.session_id).availability == "discoverable"
    barcelona = provider.summary(2023, "Spanish Grand Prix", 8, "Barcelona", "2023-06-03")
    provider.summaries[barcelona.session_id] = barcelona
    assert provider.get(barcelona.session_id).modes == ["official", "free"]
    assert {s.availability for s in provider.catalogue().sessions} == {"discoverable"}


@pytest.mark.parametrize("enabled,status", [(False, 403), (True, 200)])
def test_fastapi_authorization_and_structured_errors(tmp_path, enabled, status):
    config = Config(tmp_path / "store", tmp_path / "inputs", tmp_path / "writes",
                    tmp_path / "fia", real_data=enabled, last_year=2026)
    path = "/api/trackside/v1"
    with TestClient(create_app(config, access_key="test-only")) as client:
        assert client.get(f"{path}/catalog").status_code == 403
        headers = {"x-trackside-key": "test-only"}
        response = client.get(f"{path}/catalog", headers=headers)
        assert response.status_code == status
        assert response.headers["cache-control"] == "private, no-store"
        if enabled:
            assert client.get(f"{path}/catalog",
                              headers=headers | {"If-None-Match": response.headers["etag"]}
                              ).status_code == 304
            invalid = client.post(f"{path}/sessions/fixture/comparison", headers=headers,
                                  json={"mode": "free", "lap_a": "a", "lap_b": "a"})
            assert (invalid.status_code, invalid.json()["error"]["code"]) == (400, "invalid_request")


def test_series_preserves_removed_samples_and_unknown_brake():
    import pandas as pd

    frame = pd.DataFrame({"elapsed_ms": [0, 260, 520, 780], "station_m": [0, 10, 20, 30],
                          "removed": [False, True, False, False],
                          "speed_kmh": [200, 99, 180, 190], "throttle_pct": [0, 10, 50, 75],
                          "brake": [True, False, None, False], "gear": [4, 3, 4, 4],
                          "rpm": [10000, 9500, 10500, 11000], "drs_code": [None] * 4})
    elapsed = series.payload(frame, "lap", "elapsed")
    assert elapsed.coverage["speed_kmh"] == [(0, 0), (520, 780)]
    assert elapsed.coverage["brake"] == [(0, 0), (780, 780)]
    assert "speed_kmh" in elapsed.points[1].break_before
    assert elapsed.points[1].values["brake"] is None
    assert all(p.values["speed_kmh"] != 99 for p in elapsed.points)


def test_registration_round_trip_and_missing_methods(tmp_path):
    import numpy as np

    from apex.alignment.method_e import StationTrack
    from apex.trackside.intermediates import read_tracks, track_records

    start = 123.25
    original = StationTrack("D", np.array([123.25, 123.28, 123.4]),
                            np.array([0.0, 3.2, 10.05]), True, start)
    store = Store(tmp_path)
    store.write("laps", "lap", track_records({"D": original}))
    stored = store.read("laps", "lap")
    restored = read_tracks(stored, ("D",))["D"]
    np.testing.assert_array_equal(restored.sigma, original.sigma)
    np.testing.assert_array_equal(restored.t, original.t)
    assert restored.t_start == start and restored.monotone
    with pytest.raises(ValueError, match="Incomplete registration"):
        read_tracks(stored, ("B", "D"))


def test_downstream_uid_scope(fixture, monkeypatch):
    from types import SimpleNamespace
    import pandas as pd

    comp = m.Envelope[m.Comparison].model_validate(
        fixture["/sessions/2026_Synthetic_Grand_Prix/comparison?mode=official&battle=A"]).data
    geometry = SimpleNamespace(zones=[SimpleNamespace(zone_id=1, exit_ref_m=140.0)])
    keys = (("TSA", 8), ("TSB", 8))
    records = {role: (SimpleNamespace(records=pd.DataFrame(), key=key), pd.DataFrame(), {}, {})
               for role, key in zip(("A", "B"), keys)}
    monkeypatch.setattr(observations, "pair_comparisons", lambda *args, **kwargs: pd.DataFrame())

    def check_keys(_ma, _mb, key_a, key_b, **_kwargs):
        assert (key_a, key_b) == keys
        return pd.DataFrame([{"zone_id": 1, "d_m": 50, "quantity": "speed_at_station",
                              "comparison": "within_resolution", "delta_low": -1, "delta_high": 1}])

    monkeypatch.setattr(observations, "pair_speeds", check_keys)
    result, = observations.build(comp, geometry, records, {"A": None, "B": None}, {})
    assert result.downstream[0].station_m == 190
    assert result.downstream[0].value is None
    assert result.observations[0].evidence_level == "unavailable"


def test_uncached_provider_branch_transitions_to_cached(tmp_path, monkeypatch):
    config = Config(tmp_path / "store", tmp_path / "inputs", tmp_path / "writes",
                    tmp_path / "fia", last_year=2026)
    store = Store(config.storage)
    provider = Provider(config, store)
    item = provider.summary(2025, "Example Grand Prix", 1, "Example", "2025-03-15")
    provider.summaries[item.session_id] = item
    operations = []

    def fastf1(item, cache, *, offline):
        operations.append(("read" if offline else "acquire", cache))
        path = cache / "2025/2025-03-16_Example_Grand_Prix/2025-03-15_Qualifying"
        if not offline:
            path.mkdir(parents=True)
            (path / "car_data.ff1pkl").write_bytes(b"synthetic car cache")
            (path / "_extended_timing_data.ff1pkl").write_bytes(b"synthetic timing cache")
            provider.source_files[item.session_id] = (cache, path)
        return Loaded(object(), item, provider.fingerprint(item.session_id), {}, None)

    monkeypatch.setattr(provider, "_load_fastf1", fastf1)
    assert provider.fingerprint(item.session_id) is None
    first = provider.load(item.session_id, lambda *_: None)
    second = provider.load(item.session_id, lambda *_: None)
    assert first.revision == second.revision and first.revision is not None
    assert operations == [("acquire", config.acquisition_cache), ("read", config.acquisition_cache)]


def test_stale_component_revision_is_rejected(tmp_path, fixture, monkeypatch):
    from apex.trackside.service import Service

    config = Config(tmp_path / "store", tmp_path / "inputs", tmp_path / "writes",
                    tmp_path / "fia", last_year=2026)
    service = Service(config)
    comp = m.Envelope[m.Comparison].model_validate(
        fixture["/sessions/2026_Synthetic_Grand_Prix/comparison?mode=official&battle=A"]).data
    service.store.write("comparison-final", comp.comparison_id, comp)
    monkeypatch.setattr(service.provider, "fingerprint", lambda _sid: "new-revision")
    try:
        with pytest.raises(ServiceError) as error:
            service.series(comp.comparison_id, "elapsed")
        assert (error.value.status, error.value.detail.code) == (409, "stale_revision")
    finally:
        service.close()
