"""Regression checks for bounded queue, cancellation, hard stalls and ingress."""
from threading import Event
from time import monotonic, sleep

import pytest

from apex.trackside import jobs


def terminal(pool, ident):
    end = monotonic() + 3
    while monotonic() < end:
        snapshot = pool.get(ident)
        if snapshot.state not in jobs.ACTIVE:
            return snapshot
        sleep(0.005)
    pytest.fail("Worker failed to complete")


def test_cancel_pending_frees_slot_and_late_return_cannot_win():
    pool = jobs.Jobs(1, 2, 60)
    entered, release, unexpected = Event(), Event(), Event()

    def hold(report):
        entered.set()
        release.wait(5)
        return "/late"

    try:
        running = pool.submit("a", "session", "a", hold)
        assert entered.wait(2)
        for _ in range(10):
            pending = pool.submit("b", "session", "b", lambda report: unexpected.set())
            assert pool.cancel(pending.job_id).state == "cancelled"
        pool.cancel(running.job_id)
        assert pool.stalled(grace=0)
        release.set()
        assert terminal(pool, running.job_id).state == "cancelled"
        assert not unexpected.is_set()
        assert not pool.stalled(grace=0)
    finally:
        release.set()
        pool.shutdown()


def test_stalled_job_keeps_physical_slot_and_queued_job_expires(monkeypatch):
    now = [10.0]
    monkeypatch.setattr(jobs, "monotonic", lambda: now[0])
    pool = jobs.Jobs(1, 2, 10)
    entered, release, unexpected = Event(), Event(), Event()

    def hold(report):
        entered.set()
        release.wait(5)
        return "/late"

    try:
        active = pool.submit("a", "session", "a", hold)
        assert entered.wait(2)
        queued = pool.submit("b", "session", "b", lambda report: unexpected.set())
        now[0] += 50
        assert pool.stalled()
        for item in (active, queued):
            assert pool.get(item.job_id).error.code == "processing_timeout"
        with pytest.raises(jobs.ServiceError) as busy:
            pool.submit("a", "session", "a", hold)
        assert busy.value.detail.retryable
        release.set()
    finally:
        release.set()
        pool.shutdown()
    assert not unexpected.is_set()
    assert pool.get(active.job_id).state == "failed"


@pytest.mark.parametrize("partial", [False, True])
def test_deadline_checked_on_worker_return(monkeypatch, partial):
    now = [0.0]
    monkeypatch.setattr(jobs, "monotonic", lambda: now[0])
    pool = jobs.Jobs(1, 1, 10)

    def late(report):
        now[0] += 10
        return jobs.PartialResult("/partial") if partial else "/late"

    try:
        item = pool.submit("a", "comparison", "a", late)
        result = terminal(pool, item.job_id)
        if partial:
            assert result.state == "succeeded" and result.result_url == "/partial"
        else:
            assert result.error.code == "processing_timeout"
    finally:
        pool.shutdown()


def test_waiting_for_acquisition_is_cancellable():
    pool = jobs.Jobs(2, 2, 60)
    entered, release, waiting, unexpected = Event(), Event(), Event(), Event()

    def first(report):
        with pool.acquisition(report):
            entered.set()
            release.wait(5)
        return "/ok"

    def second(report):
        waiting.set()
        with pool.acquisition(report):
            unexpected.set()
        return "/unexpected"

    try:
        pool.submit("a", "session", "a", first)
        assert entered.wait(2)
        other = pool.submit("b", "session", "b", second)
        assert waiting.wait(2)
        pool.cancel(other.job_id)
        assert terminal(pool, other.job_id).state == "cancelled"
        assert not unexpected.is_set()
    finally:
        release.set()
        pool.shutdown()


def test_history_expires_without_another_submission(monkeypatch):
    now = [0.0]
    monkeypatch.setattr(jobs, "monotonic", lambda: now[0])
    pool = jobs.Jobs(1, 1, 60, retention=30)
    try:
        item = pool.submit("a", "session", "a", lambda report: "/ok")
        assert terminal(pool, item.job_id).state == "succeeded"
        now[0] = 31.0
        with pytest.raises(jobs.ServiceError) as error:
            pool.get(item.job_id)
        assert error.value.status == 404
    finally:
        pool.shutdown()
