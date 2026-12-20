"""Regression checks for cache corruption and partial publications. All inputs synthetic."""
import gzip
from urllib.error import HTTPError

import pytest
from test_openf1 import historical_data
from test_service import make_prepared, process, service  # noqa: F401
from test_tracinginsights import (EVENT, ROUND_KEYS, SCHEDULE, YEAR, hosted, loaded, serve,
                                  write_archive, write_round_archive)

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


# ------------------------------------------------------------------ legacy round-route records
# A record written before the round route: the provider names the event differently, so the
# classification was unavailable and nothing pins a schedule (design section 4).

def _legacy(tmp_path, monkeypatch, *, schedule_on_disk, retry_at=0.0, **config):
    provider, item = hosted(tmp_path, **config)
    root = provider.config.tracinginsights_cache
    write_round_archive(root)
    legacy = ti.load(item, ti.Archive(root, online=False), report).manifest
    assert legacy["classification"] is None and not ROUND_KEYS & set(legacy)
    if schedule_on_disk:                          # another session of the season fetched it
        serve(monkeypatch)
        ti.Archive(root, online=True).schedule(YEAR)
    key = item.session_id
    provider.store.write("tracinginsights-index", key, legacy)
    provider.store.write("session-provider", key, {"provider": "tracinginsights",
                                                   "retry_at": retry_at})
    jolpica = gzip.decompress((root / str(YEAR) / "jolpica-qualifying-3.json.gz").read_bytes())
    calls = []
    serve(monkeypatch, calls=calls, extra={"jolpi.ca/ergast/f1/2025/3/": jolpica})
    monkeypatch.setattr(openf1.OpenF1, "load", lambda *a, **kw: pytest.fail("fallback"))
    return provider, key, legacy, calls


@pytest.mark.parametrize("schedule_on_disk", [False, True])
def test_legacy_round_record_recovers_through_provider_load(tmp_path, monkeypatch,
                                                            schedule_on_disk):
    provider, key, legacy, calls = _legacy(tmp_path, monkeypatch,
                                           schedule_on_disk=schedule_on_disk)
    before = provider.fingerprint(key)
    assert before is not None
    result = provider.load(key, report)
    manifest = result.session.manifest
    assert manifest["classification_basis"] == "round" and manifest["classification"]
    assert list(result.session.results["Position"]) == [1, 2]
    assert provider.store.read("tracinginsights-index", key) == manifest
    assert result.revision == provider.fingerprint(key) and result.revision != before
    assert any("jolpi.ca/ergast/f1/2025.json" in url for url in calls)


@pytest.mark.parametrize("schedule_on_disk", [False, True])
@pytest.mark.parametrize("why", ["acquisition disabled", "recovery deferred"])
def test_legacy_round_record_is_served_unchanged_when_recovery_cannot_run(
        tmp_path, monkeypatch, schedule_on_disk, why):
    disabled = why == "acquisition disabled"
    provider, key, legacy, calls = _legacy(
        tmp_path, monkeypatch, schedule_on_disk=schedule_on_disk,
        retry_at=0.0 if disabled else 1e12, **({"allow_acquisition": False} if disabled else {}))
    before = provider.fingerprint(key)
    result = provider.load(key, report)
    assert result.session.manifest == legacy and result.revision == before
    assert "classification_unavailable" in {r.code for r in result.session.reasons}
    assert calls == []
    assert provider.store.read("tracinginsights-index", key) == legacy


def test_a_changed_catalogue_time_withdraws_the_revision_and_reverifies(tmp_path, monkeypatch):
    """Codex implementation review: the record pins the catalogue qualifying time it was
    verified against; when the catalogue changes it, the record is not current."""
    provider, key, legacy, calls = _legacy(tmp_path, monkeypatch, schedule_on_disk=False)
    first = provider.load(key, report)
    assert first.session.manifest["catalogue_qualifying_utc"] == "2025-04-05T06:00:00+00:00"
    assert provider.fingerprint(key) == first.revision
    moved = provider.summaries[key].model_copy(update={"date": "2025-04-05T06:01:00+00:00"})
    provider.summaries[key] = moved
    assert provider.fingerprint(key) is None
    provider.store.write("session-provider", key, {"provider": "tracinginsights", "retry_at": 0})
    again = provider.load(key, report)
    assert again.session.manifest["catalogue_qualifying_utc"] == moved.date
    assert again.revision == provider.fingerprint(key) is not None
    assert again.revision != first.revision


def test_reverification_after_a_catalogue_change_fetches_the_current_schedule(
        tmp_path, monkeypatch):
    """Codex confirmation review: the record pinned a schedule giving qualifying on 4 April;
    the catalogue then moved the session to 6 April and the season schedule was corrected to
    match. Re-verification must read the current schedule, not the stale pinned copy (which
    now fails the weekend check)."""
    import copy
    import hashlib

    provider, key, legacy, calls = _legacy(tmp_path, monkeypatch, schedule_on_disk=False)
    root = provider.config.tracinginsights_cache
    jolpica = gzip.decompress((root / str(YEAR) / "jolpica-qualifying-3.json.gz").read_bytes())
    extra = {"jolpi.ca/ergast/f1/2025/3/": jolpica}

    def schedule_on(day):
        schedule = copy.deepcopy(SCHEDULE)
        schedule["MRData"]["RaceTable"]["Races"][0]["Qualifying"]["date"] = day
        return schedule

    serve(monkeypatch, schedule=schedule_on("2025-04-04"), extra=extra)
    first = provider.load(key, report).session.manifest
    assert first["classification_basis"] == "round"
    provider.summaries[key] = provider.summaries[key].model_copy(
        update={"date": "2025-04-06T06:00:00+00:00"})
    current = serve(monkeypatch, schedule=schedule_on("2025-04-06"), extra=extra)
    provider.store.write("session-provider", key, {"provider": "tracinginsights", "retry_at": 0})
    again = provider.load(key, report).session.manifest
    assert again["classification_basis"] == "round" and again["classification"]
    assert again["schedule"] == hashlib.sha256(current).hexdigest() != first["schedule"]
    assert again["catalogue_qualifying_utc"] == "2025-04-06T06:00:00+00:00"
