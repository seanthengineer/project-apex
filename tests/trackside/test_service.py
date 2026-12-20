"""Component isolation in comparison processing (R16) and record versioning (R17)."""
# ruff: noqa: E402
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("fastapi")

from conftest import build_session

from apex.trackside import models as m, series, spatial, storage
from apex.trackside.config import Config
from apex.trackside.jobs import Cancelled, ServiceError
from apex.trackside.provider import Loaded
from apex.trackside.science import Prepared
from apex.trackside.service import SPATIAL_TIMEOUT, Service, unfinished
from apex.trackside.storage import policy_key, stable_id

SID = "2025_Synthetic_Grand_Prix"
FIXTURE = (Path(__file__).resolve().parents[2] /
           "contracts/trackside/v1/fixtures/workstation.json")
FORBIDDEN = ("eligib", "M09", "evidence gate", "publication", "verified lap", "validated")


class Reports:
    def __init__(self):
        self.messages = []

    def __call__(self, stage=None, message=None, **_):
        if message:
            self.messages.append(message)


@pytest.fixture
def service(tmp_path, monkeypatch):
    config = Config(tmp_path / "store", tmp_path / "inputs", tmp_path / "writes",
                    tmp_path / "fia", last_year=2026)
    svc = Service(config)
    monkeypatch.setattr(svc.provider, "fingerprint", lambda _sid: "rev-1")
    yield svc
    svc.close()


def make_prepared(service, session=None):
    session = session or build_session(car_samples=True)
    summary = m.SessionSummary(session_id=SID, season=2025, event="Synthetic Grand Prix",
                               round=3, circuit_label="Syntheticville", availability="ready",
                               modes=[])
    return Prepared(Loaded(session, summary, "rev-1", {}, None), service.config,
                    lambda *a, **k: None, service.store)


def free(a="1:2", b="2:2"):
    return m.Selection(mode="free", lap_a=f"{SID}:{a}", lap_b=f"{SID}:{b}")


def process(service, prepared, selection=None):
    comp = prepared.comparison(selection or free())
    report = Reports()
    service._process(prepared, comp, report, "/url")
    return comp, report


def reference():
    wire = json.loads(FIXTURE.read_text(encoding="utf8"))["responses"]
    return m.Envelope[m.Reference].model_validate(
        wire["/references/synthetic-reference-v1"]).data


def codes(comp):
    return [r.code for r in comp.reasons]


def test_interrupted_retry_never_exposes_previous_manifest(service):
    comp = make_prepared(service).comparison(free())
    ident = comp.comparison_id
    service.store.write("comparison-final", ident, comp)
    service.store.write("damaged", ident, True)
    service.partial[ident] = comp
    assert service._published(ident) is comp
    assert service.comparison(SID, free()) is comp
    del service.partial[ident]
    with pytest.raises(ServiceError, match="processing again"):
        service._published(ident)


def test_earlier_comparison_keys_are_invalidated_without_moving_session_records():
    selection = free()
    identity = ["rev-1", SID, selection.model_dump(mode="json")]
    earlier = {stable_id("cmp", [storage.POLICY, *identity]),
               stable_id("cmp", [storage.POLICY, "spatial-1", *identity]),
               stable_id("cmp", ["exploratory-1", "spatial-2", *identity])}
    assert storage.comparison_id("rev-1", SID, selection) not in earlier
    assert policy_key(SID) == "exploratory-2:" + SID


def test_products_of_the_earlier_spatial_method_are_never_served(tmp_path):
    # Before 16 Dec 2026 a relaxed reference was published whatever its length (2018 United
    # States Q: 8.66 km against a 5.48 km lap path) and merged-telemetry profiles were
    # registered by D. The method version is part of every revision, so comparisons and
    # references stored under the earlier one fail the revision check (409 stale_revision) and
    # are rebuilt under the length rule.
    assert storage.METHOD != "trackside-v1-m07-m09.1"
    files = [tmp_path / "input.bin"]
    files[0].write_bytes(b"session")
    current = storage.Store(tmp_path / "a").fingerprint(files, "basis")
    earlier = storage.METHOD
    try:
        storage.METHOD = "trackside-v1-m07-m09.1"
        assert storage.Store(tmp_path / "b").fingerprint(files, "basis") != current
    finally:
        storage.METHOD = earlier


def test_one_zone_write_failure_keeps_other_observations(service, monkeypatch):
    comp = make_prepared(service).comparison(free())
    observations = [m.Observations(comparison_id=comp.comparison_id, reference_id="ref",
                                   zone_id=zone, observations=[], downstream=[]) for zone in (1, 2)]
    prepared = SimpleNamespace(observations=lambda *_: iter(observations))
    upsert = service.store.write

    def write(namespace, key, item):
        if namespace == "observations" and item.zone_id == 1:
            raise OSError("test storage error")
        upsert(namespace, key, item)

    monkeypatch.setattr(service.store, "write", write)
    assert service._store_observations(prepared, comp, None, None, Reports()) == 1
    assert service.store.read("observations", f"{comp.comparison_id}:2", m.Observations)
    assert "zone_publication_incomplete" in codes(comp)


def test_a_reference_failure_leaves_elapsed_telemetry_available(service):
    prepared = make_prepared(service)        # the synthetic session has no position feed
    comp, report = process(service, prepared)
    assert comp.availability == {"timing": "ready", "elapsed": "ready", "distance": "unavailable",
                                 "reference": "unavailable", "observations": "unavailable"}
    assert codes(comp).count("reference_unavailable") + codes(comp).count(
        "position_or_anchor_unavailable") >= 1
    assert comp.status == "limited" and comp.alignment == {"A": "unavailable", "B": "unavailable"}
    stored = service.store.read("comparison-final", comp.comparison_id, m.Comparison)
    assert stored.availability == comp.availability
    elapsed = service.series(comp.comparison_id, "elapsed")
    assert all(role is not None and role.points for role in elapsed.roles.values())
    assert all(len(message) < 40 for message in report.messages)
    for message in report.messages:
        assert not any(word in message for word in FORBIDDEN), message


def test_one_role_failing_never_removes_the_other(service, monkeypatch):
    prepared = make_prepared(service)
    original = prepared._basic

    def fail_for_a(lap, report):
        if lap.lap_id.endswith("1:2"):
            raise RuntimeError("synthetic failure")
        return original(lap, report)

    monkeypatch.setattr(prepared, "_basic", fail_for_a)
    comp, _ = process(service, prepared)
    assert comp.availability["elapsed"] == "ready" and comp.availability["timing"] == "ready"
    assert "car_samples_unavailable" in codes(comp)
    assert [r.message for r in comp.reasons if r.code == "car_samples_unavailable"] == [
        "Car samples are unavailable for role A."]
    elapsed = service.series(comp.comparison_id, "elapsed")
    assert elapsed.roles["A"] is None and elapsed.roles["B"].points


def test_a_series_payload_failure_is_isolated_per_role(service, monkeypatch):
    prepared = make_prepared(service)
    original = series.payload

    def payload(frame, lap_id, axis):
        if lap_id.endswith("2:2"):
            raise ValueError("synthetic failure")
        return original(frame, lap_id, axis)

    monkeypatch.setattr(series, "payload", payload)
    comp, _ = process(service, prepared)
    assert comp.availability["elapsed"] == "ready"
    assert "elapsed_role_B_unavailable" in codes(comp)
    elapsed = service.series(comp.comparison_id, "elapsed")
    assert elapsed.roles["A"].points and elapsed.roles["B"] is None


def stub_registration(prepared, monkeypatch, *, register, observe=None):
    bundle = SimpleNamespace(reference=reference())
    monkeypatch.setattr(prepared, "prepare_spatial",
                        lambda comp, report: (bundle, {"A": ("a", 1), "B": ("b", 1)}, []))
    monkeypatch.setattr(prepared, "register_pair", register)
    if observe is not None:
        monkeypatch.setattr(prepared, "observations", observe)


def test_a_registration_failure_keeps_the_reference(service, monkeypatch):
    prepared = make_prepared(service)

    def broken(*args):
        raise ArithmeticError("synthetic failure")

    stub_registration(prepared, monkeypatch, register=broken)
    comp, _ = process(service, prepared)
    assert comp.availability["reference"] == "ready" and comp.reference_id == "synthetic-reference-v1"
    assert comp.availability["distance"] == "unavailable"
    assert comp.availability["elapsed"] == "ready"
    assert comp.availability["observations"] == "unavailable"
    assert codes(comp) == ["registration_incomplete"]
    assert service.store.read("reference", "synthetic-reference-v1", m.Reference).length_m == 400


def registration(keys, frames, alignment, reasons=()):
    placed = {role: frame.assign(station_m=frame.elapsed_ms / 100) if alignment[role] != "unavailable"
              else frame for role, frame in frames.items()}
    return spatial.Registration(alignment=alignment, frames=placed, reasons=list(reasons),
                                keys=keys, tel={}, tracks={}, published={})


def test_an_observations_failure_keeps_distance_and_alignment(service, monkeypatch):
    prepared = make_prepared(service)

    def register(bundle, keys, frames, report):
        return registration(keys, frames, {"A": "research", "B": "approximate"})

    def observe(*args):
        raise KeyError("synthetic failure")
        yield  # pragma: no cover

    stub_registration(prepared, monkeypatch, register=register, observe=observe)
    comp, _ = process(service, prepared)
    assert comp.availability == {"timing": "ready", "elapsed": "ready", "distance": "ready",
                                 "reference": "ready", "observations": "unavailable"}
    assert codes(comp) == ["observations_unavailable"]
    assert comp.alignment == {"A": "research", "B": "approximate"}
    distance = service.series(comp.comparison_id, "distance")
    assert distance.roles["A"].points and distance.roles["B"].points


def _timeout(*args, **kwargs):
    raise ServiceError(504, "processing_timeout", "Processing exceeded its time limit.",
                       retryable=True)


def test_cancellation_is_never_swallowed(service, monkeypatch):
    prepared = make_prepared(service)

    def cancelled(comp, report):
        raise Cancelled

    monkeypatch.setattr(prepared, "prepare_spatial", cancelled)
    with pytest.raises(Cancelled):
        process(service, prepared)


def test_the_time_limit_before_timing_is_published_still_fails_the_job(service, monkeypatch):
    prepared = make_prepared(service)
    monkeypatch.setattr(prepared, "basic", _timeout)
    with pytest.raises(ServiceError) as error:
        process(service, prepared)
    assert error.value.detail.code == "processing_timeout"


@pytest.mark.parametrize("stage", ["prepare_spatial", "register_pair", "observations"])
def test_the_time_limit_in_the_spatial_stage_publishes_the_timing(service, monkeypatch, stage):
    # Owner decision (16 Dec 2026), Codex cycle 3 finding 6: a first request on a cold store
    # (2018 United States Q on TracingInsights: 575-673 s) used to fail at the 600 s limit
    # and lose timing that was already published. It now keeps it, says why, and a later
    # request processes the comparison again.
    prepared = make_prepared(service)
    if stage == "prepare_spatial":
        monkeypatch.setattr(prepared, "prepare_spatial", _timeout)
    else:
        def register(bundle, keys, frames, report):
            return registration(keys, frames, {"A": "research", "B": "approximate"})

        stub_registration(prepared, monkeypatch,
                          register=_timeout if stage == "register_pair" else register,
                          observe=_timeout if stage == "observations" else None)
    comp, _ = process(service, prepared)
    stored = service.store.read("comparison-final", comp.comparison_id, m.Comparison)
    assert stored.availability["timing"] == "ready" and stored.availability["elapsed"] == "ready"
    assert stored.availability["observations"] == "unavailable"
    assert "pending" not in stored.availability.values()
    assert stored.status == "limited" and SPATIAL_TIMEOUT in codes(stored)
    assert unfinished(stored)
    assert [r.message for r in stored.reasons if r.code == SPATIAL_TIMEOUT] == [
        "The circuit map took longer than the time limit. Request the comparison again."]
    assert service.series(comp.comparison_id, "elapsed").roles["A"].points


def test_a_comparison_stopped_by_the_time_limit_is_served_and_processed_again(service,
                                                                            monkeypatch):
    prepared = make_prepared(service)
    monkeypatch.setattr(prepared, "prepare_spatial", _timeout)
    comp, _ = process(service, prepared)
    monkeypatch.setattr(service.provider, "get", lambda sid: None)
    monkeypatch.setattr(service.provider, "weather_supplement_pending", lambda sid: False)
    assert service.comparison(SID, free()).comparison_id == comp.comparison_id     # served
    submitted = []
    monkeypatch.setattr(service.jobs, "submit",
                        lambda key, kind, sid, run, revision=None, holder=None:
                        submitted.append(run) or "job")
    assert service.request(SID, free()) == "job"                 # not returned as finished
    processed = []
    monkeypatch.setattr(service, "_prepare", lambda sid, report, staged=None: prepared)
    monkeypatch.setattr(service, "_process", lambda *args: processed.append(args))
    submitted[0](lambda *a, **k: None)
    assert len(processed) == 1                                   # processed again
    # The stub never publishes, so the previous manifest must stay damaged until
    # a successful retry has replaced the complete package.
    assert service.store.read("damaged", comp.comparison_id) is True
    with pytest.raises(ServiceError, match="prepare it"):
        service.comparison(SID, free())
    # Simulate successful atomic publication by the worker, including its
    # damage marker reset. A finished comparison is returned without a job.
    stored = service.store.read("comparison-final", comp.comparison_id, m.Comparison)
    stored.reasons = [r for r in stored.reasons if r.code != SPATIAL_TIMEOUT]
    service.store.write("comparison-final", comp.comparison_id, stored)
    service.store.write("damaged", comp.comparison_id, False)
    submitted.clear()
    assert service.request(SID, free()).comparison_id == comp.comparison_id and not submitted


def test_a_rejected_comparison_is_published_with_its_reason(service):
    session = build_session()
    session.laps = session.laps[~((session.laps.DriverNumber == "2")
                                  & (session.laps.LapNumber == 8))]
    prepared = make_prepared(service, session)
    comp, report = process(service, prepared, m.Selection(mode="official", battle="A"))
    stored = service.store.read("comparison-final", comp.comparison_id, m.Comparison)
    assert stored.status == "rejected" and stored.reasons[0].message.startswith("No provider lap")
    assert report.messages == ["Publishing comparison."]


# ---------------------------------------------------------------------------- versioning

def test_decisions_are_stored_under_the_policy_and_old_records_are_ignored(service, monkeypatch):
    session = build_session()
    monkeypatch.setattr(service.provider, "get", lambda sid: None)
    summary = m.SessionSummary(session_id=SID, season=2025, event="Synthetic Grand Prix",
                               round=3, circuit_label="Syntheticville", availability="ready",
                               modes=[])
    monkeypatch.setattr(service.provider, "load",
                        lambda sid, report, **_: Loaded(session, summary, "rev-1", {}, None))
    old = m.SessionDetails(
        session=summary.model_copy(update={"availability": "restricted", "modes": []}),
        drivers=[], laps=[], battles=[], provenance=make_prepared(service).provenance)
    service.store.write("session-details", "rev-1", old)        # a pre-policy record
    with pytest.raises(ServiceError) as error:
        service.details(SID)
    assert error.value.detail.code == "session_pending"
    prepared = service._prepare(SID, lambda *a, **k: None)
    assert service.store.read("session-details", "rev-1", m.SessionDetails).session.availability \
        == "restricted"                                         # raw record left untouched
    current = service.details(SID)
    assert current.session.availability == "ready" and len(current.drivers) == 20
    assert service.store.read("session-current", SID) is None
    stored = service.store.read("session-current", policy_key(SID))
    assert stored["revision"] == prepared.revision == "rev-1"


def test_a_stale_catalogue_current_record_is_not_reused(service):
    item = service.provider.summary(2025, "Synthetic Grand Prix", 3, "Syntheticville",
                                    "2025-03-15")
    service.provider.summaries[item.session_id] = item
    stale = item.model_copy(update={"availability": "limited", "modes": []})
    record = {"revision": "rev-1", "summary": stale.model_dump(mode="json")}
    service.store.write("session-current", item.session_id, record)
    assert service.provider.catalogue().sessions[0].availability == "discoverable"
    service.store.write("session-current", policy_key(item.session_id), record)
    assert service.provider.catalogue().sessions[0].availability == "limited"


def test_the_comparison_id_carries_the_policy(monkeypatch):
    selection = free()
    first = storage.comparison_id("rev-1", SID, selection)
    assert first == storage.comparison_id("rev-1", SID, selection)
    assert first != stable_id("cmp", ["rev-1", SID, selection.model_dump(mode="json")])
    monkeypatch.setattr(storage, "POLICY", "exploratory-next")
    assert storage.comparison_id("rev-1", SID, selection) != first


def test_registration_intermediates_and_fingerprints_ignore_the_policy(service, monkeypatch,
                                                                         tmp_path):
    prepared = make_prepared(service)
    seen = []
    original = service.store.read

    def spy(namespace, key, schema=None):
        seen.append((namespace, key))
        return original(namespace, key, schema)

    monkeypatch.setattr(service.store, "read", spy)

    def keys():
        # Each tier's stored reference and its remembered failure share one key; the failure
        # record is read first, every time, once the in-memory copy is gone.
        seen.clear()
        prepared._references.clear()
        with pytest.raises(spatial.ReferenceUnavailable):   # no cleaned laps on this session
            prepared._geometry({"Team 1", "Team 2"})
        return [k for k in seen if k[0] == "reference-failure"]

    before = keys()
    assert [key for _, key in before] == [
        stable_id("geometry", ["rev-1", ("Team 1", "Team 2")]),     # research: unchanged key
        stable_id("geometry", ["rev-1", "relaxed", "combined-position-screen-v1"]),
        stable_id("geometry", ["rev-1", "relaxed_any", "combined-position-screen-v1"])]
    monkeypatch.setattr(storage, "POLICY", "exploratory-next")
    assert keys() == before
    source = tmp_path / "input"
    source.write_bytes(b"data")
    first = service.store.fingerprint([source], "basis")
    monkeypatch.setattr(storage, "POLICY", "exploratory-other")
    assert service.store.fingerprint([source], "basis") == first


def test_the_spatial_stages_fit_open_tracks_with_the_banded_solver(service, monkeypatch):
    """Circuit reference, registration and corner measurements run in banded_open_fits();
    the timing stage does not (it fits nothing), and nothing leaks after the comparison."""
    from apex.alignment import smoothing

    from types import SimpleNamespace

    prepared = make_prepared(service)
    seen, timing = {}, {}

    def spy(name, call):
        def run(*args, **kwargs):
            seen[name] = smoothing._OPEN_BANDED.get()
            return call(*args, **kwargs)
        return run

    def basic(comp, report):
        frames, reasons = real_basic(comp, report)
        timing["frames"] = frames
        return frames, reasons
    real_basic = prepared.basic
    # Stand-ins past the timing: only the context each stage runs in is under test here.
    bundle = SimpleNamespace(reference=reference())
    monkeypatch.setattr(prepared, "basic", spy("basic", basic))
    monkeypatch.setattr(prepared, "prepare_spatial",
                        spy("reference", lambda comp, report: (bundle, {}, [])))
    monkeypatch.setattr(prepared, "register_pair", spy("registration", lambda *a: SimpleNamespace(
        frames=timing["frames"], alignment={"A": "research", "B": "research"}, reasons=[])))
    monkeypatch.setattr(service, "_publish", lambda *a: None)
    monkeypatch.setattr(service, "_store_observations",
                        spy("observations", lambda *a: True))
    process(service, prepared)
    assert seen == {"basic": False, "reference": True, "registration": True,
                    "observations": True}
    assert smoothing._OPEN_BANDED.get() is False
