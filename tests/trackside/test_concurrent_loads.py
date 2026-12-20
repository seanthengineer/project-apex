"""Concurrent archive loads: fair transfers, reserved decoded-session capacity, cancellable
waits, and the global lock kept for FastF1 and OpenF1. All inputs synthetic."""
# ruff: noqa: E402
import gc
import gzip
import threading
import time
import weakref
from contextlib import contextmanager
from types import SimpleNamespace

import pytest

pytest.importorskip("fastapi")

from test_tracinginsights import EVENT, YEAR, hosted, loaded, write_archive

from apex.trackside import models as m
from apex.trackside import service as service_module
from apex.trackside import tracinginsights as ti
from apex.trackside.config import Config
from apex.trackside.gate import FairGate
from apex.trackside.jobs import Cancelled, ServiceError
from apex.trackside.provider import Loaded, LoadPlan
from apex.trackside.service import Service


def eventually(predicate, timeout=5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.005)
    return False


def quiet(*args, **kwargs):
    pass


# ------------------------------------------------------------------ census and doubles
class Census:
    """Live decoded sessions, sampled after a collection at every construction."""

    def __init__(self):
        self.refs = {}
        self.samples = []
        self.lock = threading.Lock()

    def alive(self):
        gc.collect()
        with self.lock:
            return sum(r() is not None for r in self.refs.values())

    def add(self, obj):
        with self.lock:
            self.refs[id(obj)] = weakref.ref(obj)
        self.samples.append(self.alive())


CENSUS = Census()


class FakeSession:
    def __init__(self, sid):
        self.sid = sid
        self.cycle = self                      # archive sessions are cyclic
        CENSUS.add(self)


class FakePrepared:
    def __init__(self, loaded, config, report, store):
        self.loaded = loaded
        self.session = loaded.session
        self.revision = loaded.revision
        self.sid = loaded.summary.session_id
        self.details = SimpleNamespace(session=loaded.summary)
        self.retry_processing = False


def summary(sid):
    return m.SessionSummary(session_id=sid, season=2025, event=f"{sid} Grand Prix", round=3,
                            circuit_label="Syntheticville", availability="ready", modes=[])


class StubProvider:
    """Loads decode a FakeSession; a per-session hook can block, fail or decode twice."""

    def __init__(self):
        self.revisions = {}
        self.units = {}
        self.hooks = {}
        self.loads = []
        self.recovery = set()

    def get(self, sid):
        return summary(sid)

    def fingerprint(self, sid, provider=None):
        return self.revisions.get(sid, "rev-1")

    def recovery_due(self, sid):
        return sid in self.recovery

    def weather_supplement_pending(self, sid):
        return False

    def plan(self, sid):
        return LoadPlan(recovery=sid in self.recovery, units=self.units.get(sid, 1))

    def load(self, sid, report, *, plan=None, serial=None, preview=None):
        self.loads.append(sid)
        hook = self.hooks.get(sid)
        if hook is not None:
            return hook(sid, report, serial)
        return Loaded(FakeSession(sid), summary(sid), self.fingerprint(sid), {}, None)


@pytest.fixture
def svc(tmp_path, monkeypatch):
    def build(units=2, session_limit=2, workers=4):
        config = Config(tmp_path / "store", tmp_path / "inputs", tmp_path / "writes",
                        tmp_path / "fia", last_year=2026, decoded_sessions=units,
                        session_limit=session_limit, workers=workers)
        service = Service(config)
        service.provider = StubProvider()
        monkeypatch.setattr(service_module, "Prepared", FakePrepared)
        monkeypatch.setattr(service.store, "write", lambda *a, **k: None)
        built.append(service)
        return service

    built = []
    CENSUS.refs.clear()
    CENSUS.samples.clear()
    yield build
    for service in built:
        service.close()


@contextmanager
def using_in_thread(service, sid, report=quiet):
    """Pin `sid` from another thread until the block ends (a running comparison)."""
    entered, leave, errors = threading.Event(), threading.Event(), []

    def run():
        try:
            with service._using(sid, report):
                entered.set()
                leave.wait(10)
        except BaseException as exc:          # noqa: BLE001 - reported to the test
            errors.append(exc)
            entered.set()

    thread = threading.Thread(target=run)
    thread.start()
    assert entered.wait(5)
    try:
        yield errors
    finally:
        leave.set()
        thread.join(5)


def cancelling(event):
    def report(*args, **kwargs):
        if event.is_set():
            raise Cancelled()
    return report


# ------------------------------------------------------------- reserved capacity
def test_idle_residents_are_evicted_before_waiting(svc):
    service = svc(units=2)
    for sid in ("A", "B"):
        service._prepare(sid, quiet)
        service._unpin(service.sessions[sid])
    started = time.monotonic()
    with service._using("C", quiet):
        pass
    assert time.monotonic() - started < 2
    assert list(service.sessions) == ["B", "C"]           # A, least recently used, went
    assert CENSUS.alive() <= 2 and max(CENSUS.samples) <= 2


def test_eviction_skips_sessions_a_running_job_is_using(svc):
    service = svc(units=2, session_limit=2)
    with using_in_thread(service, "A"):                  # A: least recent, but in use
        service._unpin(service._prepare("B", quiet))     # B: idle
        done = threading.Event()
        t = threading.Thread(target=lambda: (service._unpin(service._prepare("C", quiet)),
                                             done.set()))
        t.start()
        assert done.wait(2)                              # B made room; nobody waited for A
        t.join(5)
        assert "A" in service.sessions and "B" not in service.sessions
    assert max(CENSUS.samples) <= 2


def test_a_stale_resident_is_released_before_its_reload_decodes(svc):
    service = svc(units=4)
    service._unpin(service._prepare("A", quiet))
    service.provider.revisions["A"] = "rev-2"
    service._unpin(service._prepare("A", quiet))
    assert CENSUS.samples[-1] == 1                       # the rev-1 decode was already gone
    assert service.sessions["A"].revision == "rev-2"


def test_overlap_at_the_cap_waits_for_a_running_job_and_never_exceeds_it(svc):
    service = svc(units=2, session_limit=2)
    with using_in_thread(service, "A"), using_in_thread(service, "B"):
        done = threading.Event()

        def third():
            with service._using("C", quiet):
                done.set()

        t = threading.Thread(target=third)
        t.start()
        assert eventually(lambda: len(service.residency._queue) == 1)   # reached: C waits
        assert not done.wait(0.3)
    assert done.wait(5)                                  # progress once A and B finished
    t.join(5)
    assert max(CENSUS.samples) <= 2


def test_recovery_reserves_two_units_and_releases_the_surplus(svc):
    service = svc(units=3)
    service.provider.recovery.add("R")
    service.provider.units["R"] = 2

    def recover(sid, report, serial):
        cached = FakeSession(sid)                     # kept while the online attempt runs
        online = FakeSession(sid)
        assert cached is not online
        return Loaded(online, summary(sid), "rev-1", {}, None)

    service.provider.hooks["R"] = recover
    with using_in_thread(service, "A"):
        with using_in_thread(service, "B"):
            done = threading.Event()

            def load():
                with service._using("R", quiet):
                    done.set()

            t = threading.Thread(target=load)
            t.start()
            assert eventually(lambda: len(service.residency._queue) == 1)  # needs two
            assert not done.wait(0.3)
        assert done.wait(5)
        t.join(5)
    assert max(CENSUS.samples) <= 3
    assert service.residency.held() <= 3


def test_the_real_plan_reserves_two_only_for_recovery_with_a_cached_archive(tmp_path):
    provider, item = hosted(tmp_path)
    key = item.session_id
    assert provider.plan(key) == LoadPlan(recovery=False, units=1)
    provider.store.write("session-provider", key, {"provider": "tracinginsights", "retry_at": 0})
    provider.store.write("tracinginsights-index", key, {"version": "x"})
    assert provider.recovery_due(key)
    assert provider.plan(key) == LoadPlan(recovery=True, units=2)


def test_a_failed_decode_releases_its_units_and_is_collected(svc):
    service = svc(units=2)

    def fail(sid, report, serial):
        FakeSession(sid)                              # decoded, then a later check fails
        raise ServiceError(503, "tracinginsights_invalid", "bad")

    service.provider.hooks["F"] = fail
    try:
        service._prepare("F", quiet)
    except ServiceError:
        pass
    assert CENSUS.alive() == 0
    for sid in ("A", "B"):                           # all capacity is usable again
        service._prepare(sid, quiet)
    assert service.residency.held() == 2


def test_a_failed_load_is_freed_before_its_units_are_released(svc, monkeypatch):
    """The failing frames ride the propagating exception; its units must not be handed to the
    next load while they still hold the decode."""
    service = svc(units=2)
    state = {}

    def fail(sid, report, serial):
        decoded = FakeSession(sid)
        state["ref"] = weakref.ref(decoded)
        raise ServiceError(503, "tracinginsights_invalid", "bad")

    real = service.residency._release

    def release(token):
        state.setdefault("alive_at_release", state["ref"]() is not None)
        real(token)

    service.provider.hooks["F"] = fail
    monkeypatch.setattr(service.residency, "_release", release)
    gc.disable()
    try:
        with pytest.raises(ServiceError):
            service._prepare("F", quiet)
    finally:
        gc.enable()
    assert state["alive_at_release"] is False


def test_a_failure_constructing_the_session_is_freed_before_its_units_are_released(
        svc, monkeypatch):
    service = svc(units=2)
    state = {}

    class Failing(FakePrepared):
        def __init__(self, loaded, *args):
            state["ref"] = weakref.ref(loaded.session)
            raise Cancelled()

    real = service.residency._release

    def release(token):
        state.setdefault("alive_at_release", state["ref"]() is not None)
        real(token)

    monkeypatch.setattr(service_module, "Prepared", Failing)
    monkeypatch.setattr(service.residency, "_release", release)
    gc.disable()
    try:
        with pytest.raises(Cancelled):
            service._prepare("A", quiet)
    finally:
        gc.enable()
    assert state["alive_at_release"] is False


def test_a_retained_publication_failure_never_stalls_admission(svc, monkeypatch):
    """A log handler that buffers records keeps their tracebacks; nothing in them may keep the
    released session alive."""
    service = svc(units=2)

    def full(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(service.store, "write", full)
    retained = []
    try:
        service._prepare("A", quiet)
    except OSError as error:
        retained.append(error)                     # as a buffering handler would
    monkeypatch.undo()
    deadline = time.monotonic() + 2

    def until_deadline():
        if time.monotonic() > deadline:
            raise Cancelled()

    with service.residency.reserve(2, until_deadline, service._evict_idle):
        pass
    assert retained


def test_a_job_failing_while_it_uses_a_session_never_stalls_admission(svc):
    """A job that pins a session and then fails logs its traceback; a handler that buffers the
    record must not keep the session (and so its unit) alive."""
    import logging
    import logging.handlers

    from apex.trackside import jobs as jobs_module

    service = svc(units=2)
    buffered = logging.handlers.MemoryHandler(capacity=10_000, flushLevel=logging.CRITICAL + 1)
    jobs_module.LOG.addHandler(buffered)
    try:
        def run(report):
            with service._using("A", report) as prepared:    # as request.run does
                raise RuntimeError(f"comparison of {prepared.sid} failed")

        job = service.jobs.submit("compare:A", "comparison", "A", run)
        assert eventually(lambda: service.jobs.get(job.job_id).state == "failed")
        assert any(r.exc_info for r in buffered.buffer)       # the traceback is retained
        service._evict_idle(len(service.sessions))
        deadline = time.monotonic() + 2

        def until_deadline():
            if time.monotonic() > deadline:
                raise Cancelled()

        with service.residency.reserve(2, until_deadline, service._evict_idle):
            pass
    finally:
        jobs_module.LOG.removeHandler(buffered)
        buffered.buffer.clear()


def test_an_interrupted_insertion_leaves_the_cache_consistent(svc, monkeypatch):
    service = svc(units=2)

    interrupted = []

    class Interrupted(FakePrepared):
        def __setattr__(self, name, value):
            if name == "_resident" and value is True and not interrupted:
                interrupted.append(name)                # one interruption, as in life
                raise MemoryError("interrupted")
            super().__setattr__(name, value)

    monkeypatch.setattr(service_module, "Prepared", Interrupted)
    try:
        service._prepare("A", quiet)
    except MemoryError:
        pass
    monkeypatch.setattr(service_module, "Prepared", FakePrepared)
    deadline = time.monotonic() + 2

    def until_deadline():
        if time.monotonic() > deadline:
            raise Cancelled()

    with service.residency.reserve(2, until_deadline, service._evict_idle):
        pass                                       # A was idle and evictable, or released
    assert "A" not in service.sessions


def test_a_failed_store_write_after_decoding_releases_the_units(svc, monkeypatch):
    service = svc(units=2)

    def full(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(service.store, "write", full)
    with pytest.raises(OSError):
        service._prepare("A", quiet)
    assert service.residency.held() == 0 and "A" not in service.sessions
    assert CENSUS.alive() == 0


def test_a_stale_resident_never_survives_its_reload(svc):
    service = svc(units=2)
    for sid in ("A", "B"):
        service._prepare(sid, quiet)
        service._unpin(service.sessions[sid])
    service.provider.revisions.update(A="rev-2", B="rev-2")
    threads = [threading.Thread(target=lambda s=s: service._unpin(service._prepare(s, quiet)))
               for s in ("A", "B")]
    for t in threads:
        t.start()
    for t in threads:
        t.join(10)
    assert {p.revision for p in service.sessions.values()} == {"rev-2"}
    assert max(CENSUS.samples) <= 2 and CENSUS.alive() == 2


def test_prepare_and_comparison_of_one_cold_session_load_once(svc):
    service = svc(units=2)
    gate = threading.Event()

    def slow(sid, report, serial):
        gate.wait(5)
        return Loaded(FakeSession(sid), summary(sid), "rev-1", {}, None)

    service.provider.hooks["A"] = slow
    results, managers = [], []

    def use():
        manager = service._using("A", quiet)
        managers.append(manager)                 # kept open: both pins are held at once
        results.append(manager.__enter__())

    threads = [threading.Thread(target=use) for _ in range(2)]
    for t in threads:
        t.start()
    assert eventually(lambda: service.provider.loads == ["A"])    # reached: one is loading
    gate.set()
    for t in threads:
        t.join(5)
    assert service.provider.loads == ["A"] and results[0] is results[1]
    assert results[0]._pins == 2
    for manager in managers:
        manager.__exit__(None, None, None)
    assert results[0]._pins == 0 and service.residency.held() == 1   # resident, unpinned


def test_eviction_between_two_users_reloads(svc):
    service = svc(units=2)
    service._unpin(service._prepare("A", quiet))
    service._evict_idle(1)
    service._unpin(service._prepare("A", quiet))
    assert service.provider.loads == ["A", "A"]


# ------------------------------------------------------------- cancellable waits
def test_cancel_while_waiting_for_capacity_withdraws_promptly(svc):
    service = svc(units=2)
    with using_in_thread(service, "A"), using_in_thread(service, "B"):
        cancel, outcome = threading.Event(), []

        def wait():
            try:
                service._prepare("C", cancelling(cancel))
            except Cancelled:
                outcome.append("cancelled")

        t = threading.Thread(target=wait)
        t.start()
        assert eventually(lambda: len(service.residency._queue) == 1)
        started = time.monotonic()
        cancel.set()
        t.join(5)
        assert outcome == ["cancelled"] and time.monotonic() - started < 0.25
        assert len(service.residency._queue) == 0


def test_cancel_while_waiting_for_the_session_lock_returns_promptly(svc):
    service = svc(units=2)
    lock = service._session_lock("A")
    holding, leave = threading.Event(), threading.Event()

    def hold():
        with lock:
            holding.set()
            leave.wait(10)

    owner = threading.Thread(target=hold)
    owner.start()
    assert holding.wait(5)
    cancel, outcome = threading.Event(), []

    def wait():
        try:
            with service._held("A", cancelling(cancel)):
                outcome.append("entered")
        except Cancelled:
            outcome.append("cancelled")

    t = threading.Thread(target=wait)
    t.start()
    time.sleep(0.2)
    started = time.monotonic()
    cancel.set()
    t.join(5)
    assert outcome == ["cancelled"] and time.monotonic() - started < 0.25
    leave.set()
    owner.join(5)


def test_jobs_waiting_for_capacity_cancel_without_stalling(svc):
    service = svc(units=2, workers=4)
    with using_in_thread(service, "A"), using_in_thread(service, "B"):
        job = service.prepare("C")
        assert eventually(lambda: len(service.residency._queue) == 1)
        service.jobs.cancel(job.job_id)
        assert eventually(lambda: service.jobs.get(job.job_id).state == "cancelled", 1.0)
        assert eventually(lambda: "session:C" not in service.jobs.active, 1.0)
        assert not service.jobs.stalled()


def test_archive_lock_wait_is_cancellable(tmp_path):
    from filelock import FileLock

    root = tmp_path / "archive"
    write_archive(root)
    lock_path = root / "locks"
    lock_path.mkdir(parents=True, exist_ok=True)
    import hashlib
    path = lock_path / f"{YEAR}-{hashlib.sha256(EVENT.encode()).hexdigest()[:16]}.lock"
    holding, leave = threading.Event(), threading.Event()

    def hold():
        with FileLock(path):
            holding.set()
            leave.wait(10)

    owner = threading.Thread(target=hold)
    owner.start()
    assert holding.wait(5)
    cancel = threading.Event()
    threading.Timer(0.3, cancel.set).start()
    started = time.monotonic()
    with pytest.raises(Cancelled):
        ti.load(
            SimpleNamespace(season=YEAR, event=EVENT, round=3),
            ti.Archive(root, online=False), cancelling(cancel))
    assert time.monotonic() - started < 1.0
    leave.set()
    owner.join(5)


# ------------------------------------------------------------- transfers and locking
def _blocking_transport(monkeypatch, release, inside):
    def fetch(url, timeout):
        with inside["lock"]:
            inside["n"] += 1
            inside["peak"] = max(inside["peak"], inside["n"])
        release.wait(10)
        with inside["lock"]:
            inside["n"] -= 1
        raise ti.HTTPError(url, 404, "Not Found", None, None)

    monkeypatch.setattr(ti, "_get", fetch)


def test_transfers_across_sessions_never_exceed_the_gate(tmp_path, monkeypatch):
    gate = FairGate(2)
    release = threading.Event()
    inside = {"n": 0, "peak": 0, "lock": threading.Lock()}
    _blocking_transport(monkeypatch, release, inside)
    archives = [ti.Archive(tmp_path / f"a{i}", online=True, gate=gate) for i in range(4)]
    threads = [threading.Thread(target=lambda a=a: pytest.raises(Exception, a.schedule, YEAR))
               for a in archives]
    for t in threads:
        t.start()
    assert eventually(lambda: gate.waiting() == 2)       # reached: more contenders than permits
    assert inside["n"] == 2
    release.set()
    for t in threads:
        t.join(5)
    assert inside["peak"] == 2 and gate.peak == 2


def test_a_cached_archive_load_never_waits_for_transfers(tmp_path, monkeypatch):
    gate = FairGate(2)
    release = threading.Event()
    inside = {"n": 0, "peak": 0, "lock": threading.Lock()}
    _blocking_transport(monkeypatch, release, inside)
    busy = [threading.Thread(target=lambda i=i: pytest.raises(
        Exception, ti.Archive(tmp_path / f"b{i}", online=True, gate=gate).schedule, YEAR))
        for i in range(3)]
    for t in busy:
        t.start()
    assert eventually(lambda: gate.holders == 2 and gate.waiting() == 1)   # saturated
    root = tmp_path / "cached"
    write_archive(root)
    session = ti.load(SimpleNamespace(season=YEAR, event=EVENT, round=3),
                      ti.Archive(root, online=False, gate=gate), quiet)
    assert session.manifest["laps"] and gate.holders == 2 and gate.waiting() == 1
    release.set()
    for t in busy:
        t.join(5)


def test_concurrent_loaders_of_one_round_share_the_first_classification(tmp_path, monkeypatch):
    bodies = iter([b'{"first": 1}', b'{"second": 2}'])
    calls, first_in, go = [], threading.Event(), threading.Event()

    def fetch(url, timeout):
        calls.append(url)
        first_in.set()
        go.wait(5)
        return next(bodies)

    monkeypatch.setattr(ti, "_get", fetch)
    results = []
    threads = [threading.Thread(target=lambda: results.append(
        ti.Archive(tmp_path, online=True).classification(YEAR, 3)[1])) for _ in range(2)]
    threads[0].start()
    assert first_in.wait(5)
    threads[1].start()
    time.sleep(0.2)
    go.set()
    for t in threads:
        t.join(5)
    assert len(calls) == 1 and results[0] == results[1]


class SerialProbe:
    """A stand-in for the global acquisition lock that records who held it."""

    def __init__(self):
        self.held = False
        self.entries = 0

    @contextmanager
    def __call__(self):
        assert not self.held, "serial() is not reentrant"
        self.held = True
        self.entries += 1
        try:
            yield
        finally:
            self.held = False


def test_archive_loads_run_without_the_global_lock_and_fastf1_with_it(tmp_path, monkeypatch):
    provider, item = hosted(tmp_path)
    key = item.session_id
    root = provider.config.tracinginsights_cache
    write_archive(root)
    provider.store.write("tracinginsights-index", key, loaded(root).manifest)
    probe = SerialProbe()
    seen = {}
    real = ti.load

    def archive(*args, **kwargs):
        seen["archive_under_serial"] = probe.held
        return real(*args, **kwargs)

    def fastf1(item, cache, report):
        seen["fastf1_under_serial"] = probe.held
        raise OSError("no cached FastF1 here")

    monkeypatch.setattr(ti, "load", archive)
    monkeypatch.setattr(provider, "_cached_fastf1", fastf1)
    provider.source_files[key] = (tmp_path, tmp_path)
    result = provider.load(key, quiet, serial=probe)
    assert result.session.manifest["laps"]
    assert seen == {"fastf1_under_serial": True, "archive_under_serial": False}


def test_a_failed_attempt_is_freed_before_the_next_attempt_decodes(tmp_path, monkeypatch):
    provider, item = hosted(tmp_path)
    key = item.session_id
    root = provider.config.tracinginsights_cache
    write_archive(root)
    provider.store.write("tracinginsights-index", key, loaded(root).manifest)
    provider.source_files[key] = (tmp_path, tmp_path)
    first = {}

    def fastf1(item, cache, report):
        decoded = FakeSession(key)                 # cyclic, referenced only by this frame
        first["ref"] = weakref.ref(decoded)
        raise OSError("failed a later check")

    real = ti.load

    def archive(*args, **kwargs):
        first["alive_at_next_attempt"] = first["ref"]() is not None   # no collection here
        return real(*args, **kwargs)

    monkeypatch.setattr(provider, "_cached_fastf1", fastf1)
    monkeypatch.setattr(ti, "load", archive)
    gc.disable()                                   # only _discard may collect
    try:
        provider.load(key, quiet)
    finally:
        gc.enable()
    assert first["alive_at_next_attempt"] is False


def test_openf1_attempts_keep_the_global_lock(tmp_path, monkeypatch):
    from apex.trackside import openf1

    provider, item = hosted(tmp_path)
    probe = SerialProbe()
    seen = []

    def alternative(self, item, report, *, offline):
        seen.append(probe.held)
        raise ServiceError(503, "openf1_unavailable", "down")

    monkeypatch.setattr(openf1.OpenF1, "load", alternative)
    monkeypatch.setattr(provider, "_load_tracinginsights",
                        lambda *a, **k: (_ for _ in ()).throw(ServiceError(503, "x", "x")))
    with pytest.raises(ServiceError):
        provider.load(item.session_id, quiet, serial=probe)
    assert seen == [True]


def test_a_refresh_during_an_archive_load_reruns_it_under_the_global_lock(tmp_path, monkeypatch):
    provider, item = hosted(tmp_path)
    key = item.session_id
    root = provider.config.tracinginsights_cache
    write_archive(root)
    provider.store.write("tracinginsights-index", key, loaded(root).manifest)
    probe = SerialProbe()
    real, calls = ti.load, []

    def archive(*args, **kwargs):
        calls.append(probe.held)
        session = real(*args, **kwargs)
        if len(calls) == 1:                           # a refresh lands mid-load
            provider.summaries[key] = provider.summaries[key].model_copy(
                update={"circuit_label": "Suzuka (refreshed)"})
        return session

    monkeypatch.setattr(ti, "load", archive)
    result = provider.load(key, quiet, serial=probe)
    assert calls == [False, True]                      # reran, serialised
    assert result.summary.circuit_label == "Suzuka"    # the archive's own label, as before


def test_a_refresh_during_an_archive_load_frees_the_first_decode_before_the_rerun(
        tmp_path, monkeypatch):
    provider, item = hosted(tmp_path)
    key = item.session_id
    root = provider.config.tracinginsights_cache
    write_archive(root)
    provider.store.write("tracinginsights-index", key, loaded(root).manifest)
    real, first, alive = ti.load, {}, []

    def archive(*args, **kwargs):
        if first:
            alive.append(first["ref"]() is not None)
        session = real(*args, **kwargs)
        if not first:
            first["ref"] = weakref.ref(session)
            provider.summaries[key] = provider.summaries[key].model_copy(
                update={"circuit_label": "Suzuka (refreshed)"})
        return session

    monkeypatch.setattr(ti, "load", archive)
    gc.disable()                                   # only the provider may collect
    try:
        provider.load(key, quiet, serial=SerialProbe())
    finally:
        gc.enable()
    assert alive == [False]


def test_a_chained_failure_is_freed_before_the_next_attempt(tmp_path, monkeypatch):
    provider, item = hosted(tmp_path)
    key = item.session_id
    root = provider.config.tracinginsights_cache
    write_archive(root)
    provider.store.write("tracinginsights-index", key, loaded(root).manifest)
    provider.source_files[key] = (tmp_path, tmp_path)
    first = {}

    def decode():
        decoded = FakeSession(key)                 # held only by this inner frame
        first["ref"] = weakref.ref(decoded)
        raise ValueError("a later check failed")

    def fastf1(item, cache, report):
        try:
            decode()
        except ValueError as error:
            raise OSError("FastF1 session unavailable") from error

    real = ti.load

    def archive(*args, **kwargs):
        first["alive_at_next_attempt"] = first["ref"]() is not None
        return real(*args, **kwargs)

    monkeypatch.setattr(provider, "_cached_fastf1", fastf1)
    monkeypatch.setattr(ti, "load", archive)
    gc.disable()
    try:
        provider.load(key, quiet)
    finally:
        gc.enable()
    assert first["alive_at_next_attempt"] is False


def test_an_attempt_never_uses_an_entry_refreshed_while_it_waited_for_the_lock(
        tmp_path, monkeypatch):
    from apex.trackside import openf1

    provider, item = hosted(tmp_path)
    key = item.session_id
    refreshed = item.model_copy(update={"circuit_label": "Corrected location"})
    seen = []

    class RefreshWhileWaiting(SerialProbe):
        @contextmanager
        def __call__(self):
            if not self.entries:                   # a refresh ran while this job waited
                provider.summaries[key] = refreshed
            with super().__call__():
                yield

    def alternative(self, item, report, *, offline):
        seen.append(item)
        raise ServiceError(503, "openf1_unavailable", "down")

    monkeypatch.setattr(openf1.OpenF1, "load", alternative)
    monkeypatch.setattr(provider, "_load_tracinginsights",
                        lambda *a, **k: (_ for _ in ()).throw(ServiceError(503, "x", "x")))
    with pytest.raises(ServiceError):
        provider.load(key, quiet, serial=RefreshWhileWaiting())
    assert seen and all(s == refreshed for s in seen)


def test_a_unit_stays_taken_while_anything_still_holds_its_session(svc):
    service = svc(units=2)
    service._unpin(service._prepare("A", quiet))
    held_elsewhere = service.sessions["A"].session
    service._unpin(service._prepare("B", quiet))
    deadline = time.monotonic() + 0.4

    def until_deadline():
        if time.monotonic() > deadline:
            raise Cancelled()

    with pytest.raises(Cancelled):                 # A evicted and released, but still alive
        with service.residency.reserve(2, until_deadline, service._evict_idle):
            pass
    assert service.sessions == {}
    del held_elsewhere
    with service.residency.reserve(2, quiet, service._evict_idle):
        pass


def test_an_interruption_right_after_decoding_never_leaks_a_unit(svc, monkeypatch):
    service = svc(units=2)

    class Interrupted(FakePrepared):
        def __setattr__(self, name, value):
            if name == "_resident":
                raise MemoryError("interrupted")
            super().__setattr__(name, value)

    monkeypatch.setattr(service_module, "Prepared", Interrupted)
    try:
        service._prepare("A", quiet)
    except MemoryError:
        pass
    monkeypatch.setattr(service_module, "Prepared", FakePrepared)
    deadline = time.monotonic() + 2

    def until_deadline():
        if time.monotonic() > deadline:
            raise Cancelled()

    with service.residency.reserve(2, until_deadline, service._evict_idle):
        pass                                       # both units came back


def _scoped_lookups(tmp_path, monkeypatch, manifests):
    """Run one in-flight archive load per manifest, all overlapping; return (fetches, results)."""
    bodies = iter([b'{"first": 1}', b'{"second": 2}', b'{"third": 3}'])
    calls, first_in, go = [], threading.Event(), threading.Event()
    overlap = threading.Barrier(len(manifests))

    def fetch(url, timeout):
        calls.append(url)
        first_in.set()
        go.wait(5)
        return next(bodies)

    monkeypatch.setattr(ti, "_get", fetch)
    results = [None] * len(manifests)

    def lookup(i):
        archive = ti.Archive(tmp_path, online=True, trusted_manifest=manifests[i])
        with archive.scope():                      # one archive load in flight
            results[i] = archive.classification(YEAR, 3)
            overlap.wait(5)                        # every load still running here

    threads = [threading.Thread(target=lookup, args=(i,)) for i in range(len(manifests))]
    threads[0].start()
    assert first_in.wait(5)
    for t in threads[1:]:
        t.start()
    time.sleep(0.2)
    go.set()
    for t in threads:
        t.join(5)
    return calls, results


def test_provider_style_archives_share_one_classification_fetch(tmp_path, monkeypatch):
    calls, results = _scoped_lookups(tmp_path, monkeypatch, [{}, {}])   # as the provider
    assert len(calls) == 1 and results[0] == results[1]


def test_a_concurrent_load_with_an_older_pin_reuses_the_in_flight_copy(tmp_path, monkeypatch):
    calls, results = _scoped_lookups(tmp_path, monkeypatch,
                                     [{}, {"classification": "0" * 64}])
    assert len(calls) == 1 and results[0] == results[1]


def test_a_later_load_fetches_the_classification_again(tmp_path, monkeypatch):
    """Once no load that used a copy is running, the next one fetches, exactly as before
    concurrency (so an early, empty classification is never reused by a later recovery)."""
    bodies = iter([b'{"first": 1}', b'{"second": 2}'])
    monkeypatch.setattr(ti, "_get", lambda url, timeout: next(bodies))
    found = []
    for _ in range(2):
        archive = ti.Archive(tmp_path, online=True, trusted_manifest={})
        with archive.scope():
            found.append(archive.classification(YEAR, 3)[0])
    assert found == [{"first": 1}, {"second": 2}]
    assert ti._IN_FLIGHT == {}


def test_a_copy_this_process_did_not_fetch_is_never_shared(tmp_path, monkeypatch):
    """A scoped load that read a disk copy of unknown origin does not offer it to a concurrent
    recovery load; that load fetches."""
    bodies = iter([b'{"fetched": 1}'])
    monkeypatch.setattr(ti, "_get", lambda url, timeout: next(bodies))
    path = tmp_path / str(YEAR) / "jolpica-qualifying-3.json.gz"
    path.parent.mkdir(parents=True)
    path.write_bytes(gzip.compress(b'{"on disk": 1}'))
    reader = ti.Archive(tmp_path, online=True)              # trusts any valid disk copy
    with reader.scope():
        assert reader.classification(YEAR, 3)[0] == {"on disk": 1}
        recovering = ti.Archive(tmp_path, online=True, trusted_manifest={})
        with recovering.scope():
            assert recovering.classification(YEAR, 3)[0] == {"fetched": 1}


def test_every_archive_load_shares_classifications_only_while_it_runs(tmp_path, monkeypatch):
    root = tmp_path / "archive"
    write_archive(root)
    seen = {}
    real = ti._load

    def inner(item, archive, report, **kwargs):
        seen["scoped"] = archive._in_flight is not None
        return real(item, archive, report, **kwargs)

    monkeypatch.setattr(ti, "_load", inner)
    archive = ti.Archive(root, online=False)
    ti.load(SimpleNamespace(season=YEAR, event=EVENT, round=3), archive, quiet)
    assert seen == {"scoped": True} and archive._in_flight is None


def test_failed_classification_lookups_leave_no_locks_behind(tmp_path, monkeypatch):
    def missing(url, timeout):
        raise ti.HTTPError(url, 404, "Not Found", None, None)

    monkeypatch.setattr(ti, "_get", missing)
    before = len(ti._PATH_LOCKS)
    archive = ti.Archive(tmp_path, online=True)
    for round_number in range(1000, 1200):
        with pytest.raises(ti.Missing):
            archive.classification(YEAR, round_number)
    assert len(ti._PATH_LOCKS) == before


def test_decoded_sessions_are_configurable_within_bounds(monkeypatch):
    assert Config.from_env().decoded_sessions == 4
    monkeypatch.setenv("TRACKSIDE_DECODED_SESSIONS", "3")
    assert Config.from_env().decoded_sessions == 3
    for bad in ("1", "9"):
        monkeypatch.setenv("TRACKSIDE_DECODED_SESSIONS", bad)
        with pytest.raises(ValueError):
            Config.from_env()
