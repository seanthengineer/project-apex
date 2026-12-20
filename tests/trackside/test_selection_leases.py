"""Latest-selection-wins: leases, supersession, the cancellation grace and successors."""
from threading import Event
from time import monotonic as real_monotonic
from time import sleep

import pytest

from apex.trackside import jobs
from apex.trackside.jobs import ANONYMOUS, Holder, Jobs, ServiceError

TAB = "a" * 64
OTHER = "b" * 64


def tab(generation, visitor=TAB):
    return Holder(visitor=visitor, generation=generation)


@pytest.fixture
def clock(monkeypatch):
    now = [100.0]
    monkeypatch.setattr(jobs, "monotonic", lambda: now[0])
    return now


@pytest.fixture
def pool():
    created = []

    def make(workers=2, pending=4, timeout=10**6):
        created.append(Jobs(workers, pending, timeout))
        return created[-1]
    yield make
    for each in created:
        each.shutdown()


def spinning(started=None, stop=None):
    """Runs until cancelled, calling report() as a real stage loop does."""
    def run(report):
        report("working", "Working.")
        if started:
            started.set()
        while not (stop and stop.is_set()):
            report()
            sleep(0.002)
        return "/done"
    return run


def settled(pool, ident, states=("succeeded", "failed", "cancelled")):
    end = real_monotonic() + 3
    while real_monotonic() < end:
        view = pool.get(ident)
        if view.state in states:
            return view
        sleep(0.005)
    pytest.fail(f"job stayed {pool.get(ident).state}")


def running(pool, ident):
    return settled(pool, ident, ("running",))


def test_superseded_job_is_cancelled_only_after_the_grace(clock, pool):
    jobs_ = pool()
    started = Event()
    old = jobs_.submit("A", "comparison", "s", spinning(started), holder=tab(1))
    assert started.wait(2)
    jobs_.intent(tab(2))                  # the tab moved on (a cache hit submits nothing)
    clock[0] += 2.9
    sleep(0.05)
    assert jobs_.get(old.job_id).state == "running"
    clock[0] += 0.2
    assert settled(jobs_, old.job_id).state == "cancelled"


def test_a_running_job_stops_itself_without_any_polling(pool):
    jobs_ = pool()
    jobs_.grace = 0.05
    started, ended = Event(), Event()
    inner = spinning(started)

    def run(report):
        try:
            return inner(report)
        finally:
            ended.set()
    job = jobs_.submit("A", "comparison", "s", run, holder=tab(1))
    assert started.wait(2)
    jobs_.intent(tab(2))
    assert ended.wait(2)                  # nobody called get(): its own report() noticed
    assert jobs_.entries[job.job_id].cancelled is not None


def test_a_new_submission_supersedes_and_both_never_run_at_once(clock, pool):
    jobs_ = pool(workers=1)
    started, later = Event(), Event()
    old = jobs_.submit("A", "comparison", "s", spinning(started), holder=tab(1))
    assert started.wait(2)
    new = jobs_.submit("B", "comparison", "s", spinning(later), holder=tab(2))
    assert jobs_.get(new.job_id).state == "queued"
    clock[0] += 3.1
    assert settled(jobs_, old.job_id).state == "cancelled"
    assert later.wait(2)                  # the latest selection gets the worker


def test_a_job_another_tab_still_wants_is_never_cancelled(clock, pool):
    jobs_ = pool()
    started = Event()
    old = jobs_.submit("A", "comparison", "s", spinning(started), holder=tab(1))
    assert started.wait(2)
    assert jobs_.submit("A", "comparison", "s", spinning(),
                        holder=tab(7, OTHER)).job_id == old.job_id
    jobs_.intent(tab(2))
    clock[0] += 10
    sleep(0.05)
    assert jobs_.get(old.job_id).state == "running"


def test_an_anonymous_or_admin_holder_keeps_todays_behaviour(clock, pool):
    jobs_ = pool(workers=3)
    for name, extra in (("A", ANONYMOUS), ("B", Holder(visitor=OTHER, generation=1, admin=True))):
        started = Event()
        job = jobs_.submit(name, "comparison", "s", spinning(started), holder=tab(1))
        assert started.wait(2)
        assert jobs_.submit(name, "comparison", "s", spinning(), holder=extra).job_id == job.job_id
    alone = jobs_.submit("C", "comparison", "s", spinning(), holder=ANONYMOUS)
    jobs_.intent(tab(2))
    clock[0] += 400                       # past the grace and the lease expiry
    sleep(0.05)
    for each in jobs_.entries.values():
        assert each.view.state == "running", each.view.job_id
    assert jobs_.get(alone.job_id).state == "running"


def test_returning_within_the_grace_keeps_the_job(clock, pool):
    jobs_ = pool()
    started = Event()
    old = jobs_.submit("A", "comparison", "s", spinning(started), holder=tab(1))
    assert started.wait(2)
    jobs_.intent(tab(2))
    clock[0] += 2
    assert jobs_.submit("A", "comparison", "s", spinning(), holder=tab(3)).job_id == old.job_id
    clock[0] += 10
    sleep(0.05)
    assert jobs_.get(old.job_id).state == "running"


def test_a_stale_request_is_read_only(clock, pool):
    jobs_ = pool()
    jobs_.intent(tab(5))
    with pytest.raises(ServiceError) as error:
        jobs_.submit("A", "comparison", "s", spinning(), holder=tab(4))
    assert error.value.detail.code == "selection_superseded"
    assert not jobs_.entries and not jobs_.active

    started = Event()
    job = jobs_.submit("B", "comparison", "s", spinning(started), holder=tab(5))
    assert started.wait(2)
    # A late duplicate from an older selection neither joins the job nor supersedes anything.
    with pytest.raises(ServiceError):
        jobs_.submit("B", "comparison", "s", spinning(), holder=tab(3))
    assert set(jobs_.entries[job.job_id].leases) == {TAB}
    assert jobs_.intent(tab(4)) is False
    assert jobs_.intent(tab(5)) is True


def test_polling_renews_the_lease_and_its_expiry_cancels(clock, pool):
    jobs_ = pool()
    started = Event()
    job = jobs_.submit("A", "comparison", "s", spinning(started), holder=tab(1))
    assert started.wait(2)
    for _ in range(4):
        clock[0] += 200
        assert jobs_.get(job.job_id, holder=tab(1)).state == "running"
    stale = jobs_.entries[job.job_id].leases[TAB][1]
    jobs_.intent(tab(1))
    assert jobs_.entries[job.job_id].leases[TAB][1] == stale  # only the job poll renews
    clock[0] += 299
    sleep(0.05)
    assert jobs_.get(job.job_id).state == "running"
    clock[0] += 2                         # expired: the lease set is empty from here
    sleep(0.05)
    assert jobs_.get(job.job_id).state == "running"
    clock[0] += 3.1
    assert settled(jobs_, job.job_id).state == "cancelled"


def test_a_stale_poll_never_restores_a_superseded_lease(clock, pool):
    jobs_ = pool()
    started = Event()
    job = jobs_.submit("A", "comparison", "s", spinning(started), holder=tab(1))
    assert started.wait(2)
    clock[0] += 50
    jobs_.get(job.job_id, holder=tab(1))
    assert jobs_.entries[job.job_id].leases[TAB][1] == clock[0]
    jobs_.intent(tab(2))
    for _ in range(5):
        clock[0] += 1
        jobs_.get(job.job_id, holder=tab(1))     # the abandoned poller, still in flight
    assert TAB not in jobs_.entries[job.job_id].leases
    assert settled(jobs_, job.job_id).state == "cancelled"


def test_release_drops_leases_up_to_its_generation_and_tombstones(clock, pool):
    jobs_ = pool()
    started = Event()
    job = jobs_.submit("A", "comparison", "s", spinning(started), holder=tab(3))
    assert started.wait(2)
    jobs_.release(tab(2))
    clock[0] += 10
    sleep(0.05)
    assert jobs_.get(job.job_id).state == "running"
    jobs_.release(tab(3))
    assert jobs_.intent(tab(3)) is False
    assert jobs_.intent(tab(4)) is True
    clock[0] += 3.1
    assert settled(jobs_, job.job_id).state == "cancelled"


def test_a_queued_job_nobody_wants_never_starts(clock, pool):
    jobs_ = pool(workers=1)
    blocker, release = Event(), Event()
    first = jobs_.submit("busy", "session", "s", spinning(blocker, release), holder=ANONYMOUS)
    assert blocker.wait(2)
    ran = Event()
    queued = jobs_.submit("A", "comparison", "s", lambda report: ran.set(), holder=tab(1))
    jobs_.intent(tab(2))
    clock[0] += 3.1
    assert jobs_.get(queued.job_id).state == "cancelled"
    release.set()
    assert settled(jobs_, first.job_id).state == "succeeded"
    sleep(0.05)
    assert not ran.is_set()


def test_resubmitting_a_cancelling_key_gets_a_successor(clock, pool):
    jobs_ = pool(workers=2, pending=1)
    entered, release = Event(), Event()

    def stuck(report):
        entered.set()
        release.wait(5)               # finishing a step that does not reach report()
        return "/late"
    old = jobs_.submit("A", "comparison", "s", stuck, holder=tab(1))
    assert entered.wait(2)
    jobs_.cancel(old.job_id)
    assert jobs_.get(old.job_id).state == "cancelling"
    new = jobs_.submit("A", "comparison", "s", lambda report: "/x", holder=tab(2))
    assert new.job_id != old.job_id   # never queue_full: the retiring job is not pending work
    assert settled(jobs_, new.job_id).state == "succeeded"
    release.set()
    assert settled(jobs_, old.job_id).state == "cancelled"


def test_a_successor_waits_for_the_retiring_worker(clock, pool):
    jobs_ = pool(workers=1, pending=2)
    entered, release = Event(), Event()

    def stuck(report):
        entered.set()
        release.wait(5)
        return "/late"
    old = jobs_.submit("A", "comparison", "s", stuck, holder=tab(1))
    assert entered.wait(2)
    jobs_.cancel(old.job_id)
    new = jobs_.submit("A", "comparison", "s", lambda report: "/x", holder=tab(1))
    sleep(0.05)
    assert jobs_.get(new.job_id).state == "queued"   # one physical worker, still occupied
    assert jobs_.stalled(grace=0)                    # the retiring thread is watched
    # Still waiting work, never handed to a thread: cancelling it is immediate.
    assert jobs_.cancel(new.job_id).state == "cancelled"
    again = jobs_.submit("A", "comparison", "s", lambda report: "/x", holder=tab(1))
    release.set()
    assert settled(jobs_, old.job_id).state == "cancelled"
    assert settled(jobs_, again.job_id).state == "succeeded"


def test_tabs_are_independent(clock, pool):
    jobs_ = pool()
    started = Event()
    job = jobs_.submit("A", "comparison", "s", spinning(started), holder=tab(9, OTHER))
    assert started.wait(2)
    jobs_.intent(tab(50))
    jobs_.release(tab(50))
    clock[0] += 10
    sleep(0.05)
    assert jobs_.get(job.job_id).state == "running"


def test_visitor_records_are_bounded(clock, pool):
    jobs_ = pool()
    for index in range(jobs.VISITORS + 50):
        jobs_.intent(Holder(visitor=f"{index:064x}", generation=1))
    assert len(jobs_.visitors) <= jobs.VISITORS
    clock[0] += 2 * jobs_.lease_seconds + 1
    jobs_.intent(tab(1))
    assert list(jobs_.visitors) == [TAB]


def test_an_unnamed_submission_is_unchanged():
    jobs_ = Jobs(1, 2, 10)
    try:
        job = jobs_.submit("A", "session", "s", lambda report: "/x")
        assert settled(jobs_, job.job_id).result_url == "/x"
        assert jobs_.intent(ANONYMOUS) is True
    finally:
        jobs_.shutdown()


# ----- the API boundary

from fastapi.testclient import TestClient  # noqa: E402

from apex.trackside.api import create_app, holder_from  # noqa: E402
from apex.trackside.config import Config  # noqa: E402
from apex.trackside.service import ROOT  # noqa: E402

KEY = {"x-trackside-key": "test-only"}


class FakeService:
    """The parts of Service the API calls, with real Jobs."""

    def __init__(self):
        self.jobs = Jobs(2, 4, 10**6)
        self.provider = None
        self.stop = Event()

    def start(self):
        pass

    def close(self):
        self.stop.set()
        self.jobs.shutdown()

    def details(self, sid):
        raise ServiceError(409, "session_pending", "Prepare this session to see its laps.",
                           retryable=True)

    def prepare(self, sid, holder=ANONYMOUS):
        return self.jobs.submit(f"session:{sid}", "session", sid,
                                spinning(stop=self.stop), holder=holder)


@pytest.fixture
def api(tmp_path):
    config = Config(tmp_path / "store", tmp_path / "inputs", tmp_path / "writes",
                    tmp_path / "fia", real_data=True, last_year=2026)
    fake = FakeService()
    with TestClient(create_app(config, access_key="test-only", service=fake)) as client:
        yield client, fake


def headers(generation, visitor=TAB):
    return KEY | {"x-trackside-visitor": visitor, "x-trackside-generation": str(generation)}


def test_the_api_attaches_the_tabs_lease(api):
    client, fake = api
    response = client.post(f"{ROOT}/sessions/s/prepare", headers=headers(3))
    assert response.status_code == 202
    entry = fake.jobs.entries[response.json()["data"]["job_id"]]
    assert entry.leases[TAB][0] == 3 and not entry.held


@pytest.mark.parametrize("visitor,generation", [
    (TAB.upper(), "3"), (TAB[:-1], "3"), (TAB + "0", "3"), (TAB, "0"), (TAB, "03"),
    (TAB, "-3"), (TAB, "3.0"), (TAB, "1" * 16), (TAB, ""), ("", "3"),
])
def test_malformed_identity_is_anonymous(api, visitor, generation):
    client, fake = api
    response = client.post(f"{ROOT}/sessions/s/prepare", headers=KEY | {
        "x-trackside-visitor": visitor, "x-trackside-generation": generation})
    entry = fake.jobs.entries[response.json()["data"]["job_id"]]
    assert entry.held and not entry.leases and not fake.jobs.visitors


def test_any_request_registers_a_newer_selection(api):
    client, fake = api
    job = client.post(f"{ROOT}/sessions/s/prepare", headers=headers(3)).json()["data"]
    assert client.get(f"{ROOT}/sessions/other", headers=headers(4)).status_code == 409
    assert fake.jobs.visitors[TAB].highest == 4
    assert TAB not in fake.jobs.entries[job["job_id"]].leases
    stale = client.post(f"{ROOT}/sessions/s/prepare", headers=headers(3))
    assert (stale.status_code, stale.json()["error"]["code"]) == (409, "selection_superseded")


def test_polling_the_job_renews_its_lease(api, clock):
    client, fake = api
    job = client.post(f"{ROOT}/sessions/s/prepare", headers=headers(3)).json()["data"]
    clock[0] += 120
    assert client.get(f"{ROOT}/jobs/{job['job_id']}", headers=headers(3)).status_code == 200
    assert fake.jobs.entries[job["job_id"]].leases[TAB][1] == clock[0]


def test_release_drops_the_tabs_leases(api):
    client, fake = api
    job = client.post(f"{ROOT}/sessions/s/prepare", headers=headers(3)).json()["data"]
    response = client.post(f"{ROOT}/visitor/release", headers=headers(3))
    assert response.status_code == 204
    assert fake.jobs.visitors[TAB].released == 3
    assert not fake.jobs.entries[job["job_id"]].leases
    assert client.post(f"{ROOT}/visitor/release", headers=KEY).status_code == 204


def test_release_needs_the_access_key(api):
    client, _ = api
    assert client.post(f"{ROOT}/visitor/release",
                       headers={"x-trackside-visitor": TAB,
                                "x-trackside-generation": "3"}).status_code == 403


def test_only_a_production_operator_is_an_admin_holder():
    sent = {"x-trackside-visitor": TAB, "x-trackside-generation": "2"}
    assert holder_from(sent, admin=False) == Holder(visitor=TAB, generation=2)
    assert holder_from(sent, admin=True) == Holder(visitor=TAB, generation=2, admin=True)
    assert not holder_from(sent, admin=True).named
    assert holder_from({}, admin=False) == ANONYMOUS


# ----- the real service: cancellation reaches the load and frees what it held

from test_concurrent_loads import svc  # noqa: E402,F401  (fixture)


def blocking(entered):
    def load(sid, report, serial):
        entered.set()
        while True:                       # a long archive load, reporting between files
            report()
            sleep(0.005)
    return load


def test_moving_to_another_session_frees_the_abandoned_load(svc):  # noqa: F811
    service = svc(units=2, session_limit=1, workers=2)
    service.provider.units.update(A=2, B=2)          # each load needs all the capacity
    service.jobs.grace = 0.05
    entered = Event()
    service.provider.hooks["A"] = blocking(entered)
    first = service.prepare("A", holder=tab(1))
    assert entered.wait(2)
    second = service.prepare("B", holder=tab(2))     # waits for A's decoded-session units
    assert settled(service.jobs, first.job_id).state == "cancelled"
    # B needed every unit, so A's reservation was given back when its job was cancelled.
    assert settled(service.jobs, second.job_id).state == "succeeded"


def test_an_anonymous_load_still_runs_to_completion(svc):  # noqa: F811
    service = svc(units=2, session_limit=1, workers=2)
    service.provider.units.update(A=2, B=2)          # each load needs all the capacity
    service.jobs.grace = 0.05
    entered = Event()
    service.provider.hooks["A"] = blocking(entered)
    first = service.prepare("A")
    assert entered.wait(2)
    second = service.prepare("B", holder=tab(2))
    sleep(0.3)
    assert service.jobs.get(first.job_id).state in ("queued", "running")
    assert service.jobs.get(second.job_id).state in ("queued", "running")
    service.jobs.cancel(first.job_id)
    assert settled(service.jobs, second.job_id).state == "succeeded"


def test_a_comparison_keeps_the_session_load_it_waits_for(svc):  # noqa: F811
    from apex.trackside import models as m

    service = svc(units=2, session_limit=1, workers=2)
    service.jobs.grace = 0.05
    entered, stop = Event(), Event()

    def load(sid, report, serial):
        entered.set()
        while not stop.is_set():
            report()
            sleep(0.005)
        from test_concurrent_loads import FakeSession, Loaded, summary
        return Loaded(FakeSession(sid), summary(sid), "rev-1", {}, None)
    service.provider.hooks["A"] = load
    prepare = service.prepare("A", holder=tab(1))
    assert entered.wait(2)
    # The tab picks a battle while the session still loads: a newer generation, which must
    # not leave the load it waits for unwanted.
    try:
        service.request("A", m.Selection(mode="official", battle="A"), holder=tab(2))
    except ServiceError:
        pass
    sleep(0.3)
    assert service.jobs.get(prepare.job_id).state in ("queued", "running")
    assert service.jobs.entries[prepare.job_id].leases[TAB][0] == 2
    stop.set()
    assert settled(service.jobs, prepare.job_id).state == "succeeded"


def test_attach_needs_a_fresh_holder_and_an_active_job(clock, pool):
    jobs_ = pool()
    started = Event()
    job = jobs_.submit("session:A", "session", "A", spinning(started), holder=tab(5))
    assert started.wait(2)
    jobs_.attach("session:A", tab(4))                 # stale
    assert jobs_.entries[job.job_id].leases[TAB][0] == 5
    jobs_.attach("session:B", tab(6, "c" * 64))       # no such job: nothing happens
    jobs_.attach("session:A", tab(7, OTHER))
    assert set(jobs_.entries[job.job_id].leases) == {TAB, OTHER}
    assert all("c" * 64 not in entry.leases for entry in jobs_.entries.values())


def test_polling_a_comparison_keeps_the_session_load_it_waits_for(clock, pool):
    # Codex release review: the original viewer leaves; a second viewer's comparison holds
    # the load through `attach`, but polls only the comparison. The load must stay wanted.
    jobs_ = pool()
    started = Event()
    load = jobs_.submit("session:A", "session", "A", spinning(started), holder=tab(1))
    assert started.wait(2)
    running = Event()
    comparison = jobs_.submit("cmp:A", "comparison", "A", spinning(running),
                              holder=tab(1, OTHER))
    assert running.wait(2)                        # a worker has it, so it reads running
    jobs_.attach("session:A", tab(1, OTHER))
    jobs_.release(tab(1))                         # the original viewer closes its tab
    for _ in range(5):
        clock[0] += 200
        assert jobs_.get(comparison.job_id, holder=tab(1, OTHER)).state == "running"
    sleep(0.05)
    assert jobs_.get(load.job_id).state == "running"
    clock[0] += 300.5                             # then nobody polls: both lapse,
    jobs_.get(load.job_id)
    clock[0] += 3.1                               # and are cancelled after the grace
    assert settled(jobs_, load.job_id).state == "cancelled"
    assert settled(jobs_, comparison.job_id).state == "cancelled"


def test_the_current_selection_polling_a_load_keeps_it(clock, pool):
    # Codex release review: a selection change on the same session supersedes the load's
    # lease before the new comparison attaches; the store's watcher, now polling under the
    # new generation, still wants the load.
    jobs_ = pool()
    started = Event()
    load = jobs_.submit("session:A", "session", "A", spinning(started), holder=tab(1))
    assert started.wait(2)
    jobs_.intent(tab(2))
    for _ in range(4):
        clock[0] += 2.5
        assert jobs_.get(load.job_id, holder=tab(2)).state == "running"
    assert jobs_.entries[load.job_id].leases[TAB][0] == 2
    jobs_.get(load.job_id, holder=tab(1))         # the old generation never restores it
    assert jobs_.entries[load.job_id].leases[TAB][0] == 2
    jobs_.intent(tab(3))                          # superseded again, and no longer polled
    clock[0] += 3.1
    assert settled(jobs_, load.job_id).state == "cancelled"


def test_polling_never_adopts_a_finished_or_cancelling_job(clock, pool):
    jobs_ = pool()
    started = Event()
    job = jobs_.submit("A", "comparison", "s", spinning(started), holder=tab(1))
    assert started.wait(2)
    jobs_.intent(tab(2))
    clock[0] += 3.1
    jobs_.get(job.job_id)                         # the grace runs out: cancelling
    assert jobs_.get(job.job_id, holder=tab(2)).state in ("cancelling", "cancelled")
    assert TAB not in jobs_.entries[job.job_id].leases
    assert settled(jobs_, job.job_id).state == "cancelled"
