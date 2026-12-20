"""Details before lap telemetry: the archive preview, its provisional inventory, and equality
of the final session with a load that never previewed (synthetic archive, served online)."""
# ruff: noqa: E402
import gzip
import os
import threading
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import unquote

import pytest

pytest.importorskip("fastapi")

import pandas as pd
from test_tracinginsights import (CLASSIFIED, EVENT, ITEM, YEAR, hosted, tel, two_car_laps,
                                  write_archive)

from apex.trackside import inventory
from apex.trackside import openf1
from apex.trackside import tracinginsights as ti
from apex.trackside.config import Config
from apex.trackside.jobs import ServiceError
from apex.trackside.provider import Loaded
from apex.trackside.service import Service

DRIVERS = {"drivers": [
    {"driver": "VER", "team": "Red Bull Racing", "dn": "1", "fn": "Max", "ln": "Verstappen"},
    {"driver": "NOR", "team": "McLaren", "dn": "4", "fn": "Lando", "ln": "Norris"}]}
ROWS = [*CLASSIFIED, {"number": "4", "position": "2", "Q1": "1:27.500"}]


def remote_archive(root, *, laps=True):
    """A two-car session as the mirrors hold it."""
    overrides = {"session_laptimes.json": two_car_laps(), "drivers.json": DRIVERS,
                 "NOR/1_tel.json": tel([0.0, 50.0, 100.0], 100.0),
                 "NOR/2_tel.json": tel([0.0, 0.1, 40.0, 87.5], 200.0)}
    write_archive(root, results=ROWS, overrides=overrides)
    folder = root / str(YEAR) / EVENT / "Qualifying"
    if not laps:
        for path in folder.glob("*/*_tel.json.gz"):
            path.unlink()
    return root


def served(monkeypatch, remote, hold=None):
    """Mirror and Jolpica requests answered from `remote`; returns the requested names.
    `hold` (name -> Event): that file's transfer waits for the event."""
    calls = []

    def get(url, timeout):
        if "jolpi.ca" in url:
            name, path = "classification", remote / str(YEAR) / "jolpica-qualifying-3.json.gz"
        else:
            name = unquote(url.split("/Qualifying/", 1)[1])
            path = remote / str(YEAR) / EVENT / "Qualifying" / f"{name}.gz"
        calls.append(name)
        if hold and name in hold:
            assert hold[name].wait(10)
        if not path.is_file():
            raise HTTPError(url, 404, "Not Found", None, None)
        return gzip.decompress(path.read_bytes())
    monkeypatch.setattr(ti, "_get", get)
    return calls


def online(root):
    return ti.Archive(root, online=True, trusted_manifest={})


def quiet(*_args, **_kwargs):
    pass


def test_the_preview_follows_the_metadata_and_one_lap_per_driver(tmp_path, monkeypatch):
    calls = served(monkeypatch, remote_archive(tmp_path / "remote"))
    seen = []

    def preview(session):
        seen.append((session, list(calls)))
    final = ti.load(ITEM, online(tmp_path / "cache"), quiet, preview=preview)
    assert len(seen) == 1
    provisional, before = seen[0]
    laps_before = {name for name in before if name.endswith("_tel.json")}
    assert laps_before == {"VER/2_tel.json", "NOR/2_tel.json"}     # each driver's fastest lap
    assert {"session_info.json", "session_laptimes.json", "drivers.json",
            "classification"} <= set(before)
    assert provisional.telemetry_pending and not provisional.car_data
    assert provisional.telemetry_laps == frozenset()
    pd.testing.assert_frame_equal(pd.DataFrame(provisional.laps), pd.DataFrame(final.laps))
    pd.testing.assert_frame_equal(pd.DataFrame(provisional.results), pd.DataFrame(final.results))
    assert not getattr(final, "telemetry_pending", False)


def test_a_previewed_load_is_identical_and_fetches_each_file_once(tmp_path, monkeypatch):
    remote = remote_archive(tmp_path / "remote")
    calls = served(monkeypatch, remote)
    plain = ti.load(ITEM, online(tmp_path / "plain"), quiet)
    plain_calls = sorted(calls)
    calls.clear()
    staged = ti.load(ITEM, online(tmp_path / "staged"), quiet, preview=lambda session: None)
    assert sorted(calls) == plain_calls
    # Each file the mirrors hold is transferred once; an absent one (weather.json and
    # corners.json here) is asked of both mirrors, exactly as without a preview.
    folder = remote / str(YEAR) / EVENT / "Qualifying"
    held = [name for name in calls
            if name == "classification" or (folder / f"{name}.gz").is_file()]
    absent = set(calls) - set(held)
    assert len(held) == len(set(held))
    assert absent and all(calls.count(name) == 2 for name in absent)
    assert staged.manifest == plain.manifest
    assert set(staged.car_data) == set(plain.car_data)
    for car, frame in plain.car_data.items():
        pd.testing.assert_frame_equal(pd.DataFrame(staged.car_data[car]), pd.DataFrame(frame))
    assert staged.telemetry_laps == plain.telemetry_laps


def test_no_preview_without_any_lap_telemetry(tmp_path, monkeypatch):
    served(monkeypatch, remote_archive(tmp_path / "remote", laps=False))
    seen = []
    session = ti.load(ITEM, online(tmp_path / "cache"), quiet, preview=seen.append)
    assert not seen and not session.manifest["laps"]   # refused later, exactly as today


def test_an_offline_reload_never_previews(tmp_path, monkeypatch):
    served(monkeypatch, remote_archive(tmp_path / "remote"))
    first = ti.load(ITEM, online(tmp_path / "cache"), quiet)
    seen = []
    ti.load(ITEM, ti.Archive(tmp_path / "cache", online=False), quiet,
            manifest=first.manifest, preview=seen.append)
    assert not seen


def test_the_provisional_inventory_states_unknown_not_absent(tmp_path, monkeypatch):
    served(monkeypatch, remote_archive(tmp_path / "remote"))
    seen = []
    final = ti.load(ITEM, online(tmp_path / "cache"), quiet, preview=seen.append)
    early = inventory.build(seen[0], "s")
    late = inventory.build(final, "s")
    assert set(early.laps["telemetry"]) == {"unknown"}
    assert set(late.laps["telemetry"]) == {"available"}
    for column in ("lap_number", "lap_time_ms", "kind", "validity", "segment"):
        assert list(early.laps[column]) == list(late.laps[column]), column
    # A lap is selectable by its time; an untimed lap's samples are unknown, never "none".
    assert list(early.laps["selectable"]) == list(late.laps["lap_time_ms"].notna())
    untimed = early.laps[early.laps["lap_time_ms"].isna()]
    for row in untimed.itertuples():
        assert "no_lap_data" not in [n.code for n in inventory.notes_for(row, provisional=True)]
    assert early.provisional and not late.provisional


# ------------------------------------------------------------------ provider: the preview


def no_openf1(monkeypatch):
    def down(self, item, report, *, offline):
        raise ServiceError(503, "openf1_unavailable", "down")
    monkeypatch.setattr(openf1.OpenF1, "load", down)


def test_the_provider_previews_an_online_archive_load_under_its_own_revision(
        tmp_path, monkeypatch):
    provider, item = hosted(tmp_path)
    served(monkeypatch, remote_archive(tmp_path / "remote"))
    seen = []
    final = provider.load(item.session_id, quiet, preview=seen.append)
    assert len(seen) == 1 and isinstance(seen[0], Loaded)
    early = seen[0]
    assert early.session.telemetry_pending and not early.session.car_data
    assert early.revision != final.revision and len(early.revision) == 64
    assert early.summary == final.summary and early.source == final.source
    assert early.marker_note == final.marker_note and set(early.markers) == set(final.markers)
    for name, value in final.markers.items():
        if isinstance(value, pd.DataFrame):
            pd.testing.assert_frame_equal(early.markers[name], value)
        else:
            assert early.markers[name] == value, name
    assert not getattr(final.session, "telemetry_pending", False)


def test_a_cached_archive_load_never_previews(tmp_path, monkeypatch):
    provider, item = hosted(tmp_path)
    served(monkeypatch, remote_archive(tmp_path / "remote"))
    provider.load(item.session_id, quiet)
    seen = []
    provider.load(item.session_id, quiet, preview=seen.append)
    assert seen == []


def test_a_failed_archive_load_withdraws_its_preview(tmp_path, monkeypatch):
    provider, item = hosted(tmp_path)
    served(monkeypatch, remote_archive(tmp_path / "remote"))
    no_openf1(monkeypatch)
    real = ti.load

    def fails_late(*args, **kwargs):
        real(*args, **kwargs)
        raise ServiceError(503, "tracinginsights_unavailable", "lost the mirror")
    monkeypatch.setattr(ti, "load", fails_late)
    seen = []
    with pytest.raises(ServiceError, match="temporarily unavailable"):
        provider.load(item.session_id, quiet, preview=seen.append)
    assert [type(value) for value in seen] == [Loaded, type(None)]


def test_a_refresh_during_the_load_withdraws_the_preview_and_previews_the_rerun(
        tmp_path, monkeypatch):
    provider, item = hosted(tmp_path)
    served(monkeypatch, remote_archive(tmp_path / "remote"))
    key, seen = item.session_id, []

    def preview(loaded):
        seen.append(loaded)
        if len(seen) == 1:                            # a refresh lands after the preview
            provider.summaries[key] = provider.summaries[key].model_copy(
                update={"circuit_label": "Suzuka (refreshed)"})
    provider.load(key, quiet, preview=preview)
    assert [value is None for value in seen] == [False, True, False]


def test_a_preview_for_a_replaced_catalogue_entry_is_never_offered(tmp_path, monkeypatch):
    provider, item = hosted(tmp_path)
    served(monkeypatch, remote_archive(tmp_path / "remote"))
    key = item.session_id
    real = ti.load

    def refreshed_first(*args, **kwargs):
        if provider.summaries[key] == item:
            provider.summaries[key] = item.model_copy(update={"circuit_label": "Elsewhere"})
        return real(*args, **kwargs)
    monkeypatch.setattr(ti, "load", refreshed_first)
    seen = []
    provider.load(key, quiet, preview=seen.append)
    # The first attempt's entry was replaced before it could preview; only the rerun does.
    assert [value is None for value in seen] == [False]


# ------------------------------------------------------------------- service: the details


def eventually(predicate, timeout=10.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if predicate():
            return True
        time.sleep(0.02)
    return False


@pytest.fixture
def cold(tmp_path, monkeypatch):
    """A service whose archive transfer of VER lap 1 waits for `release`."""
    config = Config(tmp_path / "store", tmp_path / "inputs", tmp_path / "writes",
                    tmp_path / "fia", last_year=2026, fastf1_online=False)
    service = Service(config)
    service.start()
    item = service.provider.summary(2025, EVENT, 3, "Suzuka", "2025-04-05T06:00:00+00:00")
    service.provider.summaries[item.session_id] = item
    release = threading.Event()
    served(monkeypatch, remote_archive(tmp_path / "remote"), hold={"VER/1_tel.json": release})
    no_openf1(monkeypatch)
    yield service, item.session_id, release
    release.set()
    service.close()


def pending(details):
    return [reason.code for reason in details.session.reasons][-1] == "telemetry_pending"


def test_details_are_served_before_the_lap_telemetry(cold):
    service, sid, release = cold
    job = service.prepare(sid)
    assert eventually(lambda: sid in service.previews)
    early = service.details(sid)
    assert pending(early)
    assert {lap.telemetry for lap in early.laps} == {"unknown"}
    view = service.jobs.get(job.job_id)
    assert view.state == "running" and view.result_url == f"/api/trackside/v1/sessions/{sid}"
    again = service.prepare(sid)                    # still the load, never the preview
    assert getattr(again, "job_id", None) == job.job_id
    release.set()
    assert eventually(lambda: service.jobs.get(job.job_id).state == "succeeded")
    final = service.details(sid)
    assert not pending(final) and sid not in service.previews
    assert final.provenance.input_fingerprint != early.provenance.input_fingerprint
    assert [lap.lap_id for lap in final.laps] == [lap.lap_id for lap in early.laps]
    assert [b.model_dump() for b in final.battles] == [b.model_dump() for b in early.battles]
    assert {lap.telemetry for lap in final.laps} == {"available"}


def test_a_failed_load_withdraws_its_details(cold, monkeypatch):
    service, sid, release = cold
    real = ti.load

    def fails_late(*args, **kwargs):
        session = real(*args, **kwargs)
        del session
        raise ServiceError(503, "tracinginsights_unavailable", "lost the mirror")
    monkeypatch.setattr(ti, "load", fails_late)
    job = service.prepare(sid)
    assert eventually(lambda: sid in service.previews)
    release.set()
    assert eventually(lambda: service.jobs.get(job.job_id).state == "failed")
    assert sid not in service.previews
    assert service.jobs.get(job.job_id).result_url is None
    with pytest.raises(ServiceError, match="Prepare this session"):
        service.details(sid)


def test_no_details_are_previewed_without_a_selectable_lap(cold, monkeypatch):
    service, sid, release = cold
    real = ti._fastest
    untimed = []

    def no_times(wanted, laps):
        untimed.append(True)
        return real(wanted, laps)
    monkeypatch.setattr(ti, "_fastest", no_times)
    monkeypatch.setattr(inventory, "lap_models", lambda inv, **k: [])
    job = service.prepare(sid)
    assert eventually(lambda: untimed)
    time.sleep(0.3)
    assert sid not in service.previews
    assert service.jobs.get(job.job_id).result_url is None
    release.set()



def test_a_timed_out_load_stops_serving_its_details_while_it_unwinds(cold):
    # Codex release review: the job reads failed / processing_timeout while its worker is
    # still inside the load; the provisional details must not outlive the job.
    service, sid, release = cold
    job = service.prepare(sid)
    assert eventually(lambda: sid in service.previews)
    assert pending(service.details(sid))
    service.jobs.entries[job.job_id].deadline = time.monotonic() - 1   # the limit passes
    assert eventually(lambda: service.jobs.get(job.job_id).state == "failed")
    assert sid in service.previews                     # the worker has not unwound yet
    with pytest.raises(ServiceError, match="Prepare this session"):
        service.details(sid)
    release.set()
    assert eventually(lambda: sid not in service.previews)


def test_details_stop_at_the_time_limit_before_the_job_reports_it(cold):
    # For a quarter second past its limit the job still reads running (a cooperative worker
    # may finish publishing); its provisional details end at the limit itself.
    service, sid, release = cold
    job = service.prepare(sid)
    assert eventually(lambda: sid in service.previews)
    service.jobs.entries[job.job_id].deadline = time.monotonic() - 0.05
    assert service.jobs.get(job.job_id).state == "running"
    with pytest.raises(ServiceError, match="Prepare this session"):
        service.details(sid)
    release.set()
    assert eventually(lambda: sid not in service.previews)


def test_a_replaced_catalogue_entry_stops_serving_the_old_details(cold):
    # Codex release review: a catalogue refresh replaces the entry after its preview was
    # offered; the old provisional details must not be served for the new entry.
    service, sid, release = cold
    job = service.prepare(sid)
    assert eventually(lambda: sid in service.previews)
    assert pending(service.details(sid))
    old = service.provider.summaries[sid]
    service.provider.summaries[sid] = old.model_copy(update={"round": old.round + 1})
    with pytest.raises(ServiceError, match="Prepare this session"):
        service.details(sid)
    service.provider.summaries[sid] = old             # restored: the same entry again
    assert pending(service.details(sid))
    release.set()
    assert eventually(lambda: service.jobs.get(job.job_id).state in ("succeeded", "failed"))

# ------------------------------------------------------- the archive's own path containment


def test_a_path_outside_the_archive_is_refused(tmp_path):
    archive = online(tmp_path / "cache")
    with pytest.raises(ServiceError, match="unsafe path"):
        archive._inside(tmp_path / "cache" / ".." / "elsewhere.json.gz")
    assert archive._inside(tmp_path / "cache" / "2025" / "a.json.gz")


@pytest.mark.skipif(os.name != "nt", reason="Windows extended-length paths")
def test_an_extended_length_resolution_of_a_path_inside_is_accepted(tmp_path, monkeypatch):
    """Windows can resolve a file another thread is writing to its \\\\?\\ form (the same
    location): it is inside the archive. A path outside stays refused in either form."""
    archive = online(tmp_path / "cache")
    real = Path.resolve

    def extended(self, strict=False):
        found = real(self, strict)
        return Path("//?/" + str(found)) if found.suffix == ".gz" else found
    monkeypatch.setattr(Path, "resolve", extended)
    inside = tmp_path / "cache" / "2025" / "a.json.gz"
    assert archive._inside(inside) == inside
    with pytest.raises(ServiceError, match="unsafe path"):
        archive._inside(tmp_path / "cache" / ".." / "elsewhere.json.gz")
