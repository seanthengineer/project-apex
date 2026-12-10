"""Trackside wire, queue, cache, eligibility and serving regressions."""
import json
from pathlib import Path
from threading import Event
from time import monotonic, sleep

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from apex.trackside import models as m, observations, series
from apex.trackside.api import create_app
from apex.trackside.config import Config
from apex.trackside.jobs import Jobs, ServiceError
from apex.trackside.provider import Provider, protected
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
    (dict(eligibility="conditional", comparison="robust", delta=7, delta_D=7),
     ("measured", 7, 7)),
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


def test_store_integrity_and_invalidation(tmp_path):
    store = Store(tmp_path)
    source = tmp_path / "source"
    source.write_bytes(b"one")
    key = store.fingerprint([source], "test")
    assert key == store.fingerprint([source], "test")
    source.write_bytes(b"two")
    assert key != store.fingerprint([source], "test")
    store.write("test", "key", {"value": 1})
    assert store.read("test", "key") == {"value": 1}
    next((tmp_path / "test").glob("*.json")).write_text(
        '{"checksum":"invalid","payload":{"value":2}}')
    assert store.read("test", "key") is None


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


def test_cache_independent_catalogue_and_firewall(tmp_path):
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
    with pytest.raises(ServiceError) as error:
        provider.get(reserved.session_id)
    assert error.value.status == 403
    assert protected(2023, "Spanish Grand Prix", "")
    assert not protected(2026, "Spanish Grand Prix", "Madrid")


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
