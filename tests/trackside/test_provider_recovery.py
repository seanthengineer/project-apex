"""Regression checks for cache corruption and partial publications. All inputs synthetic."""
import gzip
from urllib.error import HTTPError

import pytest
from test_openf1 import historical_data
from test_service import make_prepared, process, service  # noqa: F401
from test_tracinginsights import EVENT, YEAR, hosted, loaded, write_archive

from apex.trackside import openf1, spatial, tracinginsights as ti
from apex.trackside.jobs import ServiceError
from apex.trackside.provider import Provider
from apex.trackside.service import unfinished
from apex.trackside.storage import digest


def report(*args, **kwargs):
    pass


@pytest.mark.parametrize("name", ["drivers.json", "VER/2_tel.json", "jolpica"])
def test_online_repair_never_reindexes_modified_valid_json(tmp_path, monkeypatch, name):
    provider, item = hosted(tmp_path)
    root = provider.config.tracinginsights_cache
    write_archive(root)
    index = loaded(root).manifest
    key = item.session_id
    provider.store.write("tracinginsights-index", key, index)
    assert provider.fingerprint(key)
    folder = root / str(YEAR) / EVENT / "Qualifying"
    path = (root / str(YEAR) / "jolpica-qualifying-3.json.gz" if name == "jolpica"
            else folder / f"{name}.gz")
    original = gzip.decompress(path.read_bytes())
    path.write_bytes(gzip.compress(original + b" "))
    assert provider.fingerprint(key) is None
    calls = []

    def fetch(url, timeout):
        calls.append(url)
        if name in url or (name == "jolpica" and "jolpi.ca" in url):
            return original
        raise HTTPError(url, 404, "Not Found", None, None)

    monkeypatch.setattr(ti, "_get", fetch)
    monkeypatch.setattr(openf1.OpenF1, "load", lambda *a, **kw: pytest.fail("unexpected fallback"))
    result = provider.load(key, report)
    assert calls and result.session.manifest == index
    assert gzip.decompress(path.read_bytes()) == original
    assert result.revision == provider.fingerprint(key)


def test_openf1_mismatched_snapshot_is_refetched(tmp_path, monkeypatch):
    provider, item = hosted(tmp_path)
    data = historical_data()
    provider.store.write("alternate-index", item.session_id, {
        **data["session"], "snapshot_sha256": digest(data)})
    provider.store.write("alternate-timing", "9", dict(data, laps=[]))
    source = openf1.OpenF1(provider.store, provider.config, provider._openf1_revision)
    with pytest.raises(ServiceError, match="cached"):
        source.load(item, report, offline=True)
    monkeypatch.setattr(source, "_fetch_timing", lambda *args: data)
    assert len(source.load(item, report, offline=False).session.audit) == 1


def test_temporary_failure_is_retried_but_intrinsic_missing_geometry_is_final(
        service, monkeypatch):  # noqa: F811
    prepared = make_prepared(service)
    # The synthetic lap rows lack the FastF1 methods. Model an intrinsically
    # empty feed explicitly, independently of extraction errors.
    monkeypatch.setattr(spatial, "lap_telemetry", lambda *args: {})
    good, _ = process(service, prepared)
    assert good.availability["reference"] == "unavailable"
    assert not unfinished(good)

    def raise_oserror(*args):
        raise OSError("temporary IO failure")

    monkeypatch.setattr(prepared, "prepare_spatial", raise_oserror)
    partial, _ = process(service, prepared)
    assert partial.availability["elapsed"] == "ready"
    assert unfinished(partial)


def test_unexpected_missing_laps_do_not_permanently_cache_a_partial(service):  # noqa: F811
    # The synthetic rows raise AttributeError on FastF1 extraction.
    prepared = make_prepared(service)
    partial, _ = process(service, prepared)
    assert unfinished(partial)
    assert any(reason.code == "processing_incomplete" for reason in partial.reasons)


def test_cached_openf1_must_not_permanently_mask_recovered_archive(tmp_path, monkeypatch):
    provider, item = hosted(tmp_path)
    key = item.session_id
    provider.store.write("alternate-index", key, {"session_key": 9})
    monkeypatch.setattr(openf1.OpenF1, "load", lambda *args, **kw: pytest.fail("fallback"))
    sentinel = object()
    monkeypatch.setattr(Provider, "_load_tracinginsights", lambda *args, **kw: sentinel)
    assert provider.load(key, report) is sentinel
