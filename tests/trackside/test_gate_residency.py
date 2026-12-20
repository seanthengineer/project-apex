"""The fair transfer gate and the decoded-session reservations, in isolation."""
from __future__ import annotations

import gc
import threading
import time
import weakref

import pytest

from apex.trackside.gate import FairGate
from apex.trackside.residency import Residency


class Cancelled(Exception):
    pass


def eventually(predicate, timeout=5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.005)
    return False


def refuse():
    raise Cancelled


# ------------------------------------------------------------------------------ gate
def test_gate_never_exceeds_its_permits():
    gate = FairGate(2)
    inside, peak, lock = [0], [0], threading.Lock()
    release = threading.Event()

    def work():
        with gate.hold():
            with lock:
                inside[0] += 1
                peak[0] = max(peak[0], inside[0])
            release.wait(5)
            with lock:
                inside[0] -= 1

    threads = [threading.Thread(target=work) for _ in range(6)]
    for t in threads:
        t.start()
    assert eventually(lambda: gate.waiting() == 4)        # reached: contention
    release.set()
    for t in threads:
        t.join(5)
    assert peak[0] == 2 and gate.peak == 2


def test_gate_hands_off_without_barging():
    gate = FairGate(1)
    granted = threading.Event()
    held = gate.hold()
    held.__enter__()

    def waiter():
        with gate.hold():
            granted.set()
            time.sleep(0.2)

    t = threading.Thread(target=waiter)
    t.start()
    assert eventually(lambda: gate.waiting() == 1)        # reached: W is queued
    held.__exit__(None, None, None)                       # hand off to W
    with pytest.raises(Cancelled):                        # the releaser cannot barge back in
        with gate.hold(report=refuse):
            pass
    assert granted.wait(5)
    t.join(5)


def test_gate_grants_in_arrival_order():
    gate = FairGate(1)
    order = []
    first = gate.hold()
    first.__enter__()
    def take(i):
        with gate.hold():
            order.append(i)

    threads = [threading.Thread(target=take, args=(i,)) for i in range(5)]
    for n, t in enumerate(threads, 1):          # arrival forced: each observed queued in turn
        t.start()
        assert eventually(lambda n=n: gate.waiting() == n)
    first.__exit__(None, None, None)
    for t in threads:
        t.join(5)
    assert order == [0, 1, 2, 3, 4]


def test_cancelled_head_is_withdrawn_and_its_successor_granted():
    gate = FairGate(1)
    held = gate.hold()
    held.__enter__()
    cancel = threading.Event()
    second = threading.Event()
    errors = []

    def head():
        try:
            with gate.hold(report=lambda: cancel.is_set() and refuse()):
                errors.append("head was granted")
        except Cancelled:
            pass

    def successor():
        with gate.hold():
            second.set()

    a = threading.Thread(target=head)
    a.start()
    assert eventually(lambda: gate.waiting() == 1)
    b = threading.Thread(target=successor)
    b.start()
    assert eventually(lambda: gate.waiting() == 2)
    cancel.set()
    assert eventually(lambda: gate.waiting() == 1)        # the head withdrew
    held.__exit__(None, None, None)
    assert second.wait(5) and not errors
    a.join(5), b.join(5)
    assert gate._free == 1                                # no permit lost


def test_granted_but_unclaimed_cancellation_passes_the_permit_on():
    """The holder hands its permit to the queued head while the head is in report(); the head
    then cancels. The permit must come back, not vanish with the cancelled head."""
    gate = FairGate(1)
    held = gate.hold()
    held.__enter__()
    seen = {}

    def report():
        held.__exit__(None, None, None)                   # real hand-off to this head
        seen["granted"] = gate._queue == type(gate._queue)() and gate._free == 0
        refuse()

    def head():
        try:
            with gate.hold(report=report):
                seen["claimed"] = True
        except Cancelled:
            pass

    a = threading.Thread(target=head)
    a.start()
    a.join(5)
    assert seen == {"granted": True}                      # reached: granted, then cancelled
    assert gate._free == 1                                # the permit was passed back
    with gate.hold():                                     # and is usable at once
        assert gate._free == 0 and gate.waiting() == 0
    with pytest.raises(Cancelled):                        # a cancelled job never starts one
        with gate.hold(report=refuse):
            pass
    assert gate._free == 1


# ------------------------------------------------------------------------- residency
def test_reservations_never_exceed_the_capacity():
    res = Residency(3)
    a = res.reserve(2)
    b = res.reserve(1)
    assert res.held() == 3
    with pytest.raises(Cancelled):
        res.reserve(1, report=refuse)
    a.close()
    with res.reserve(2) as c:
        assert res.held() == 3
        c.transfer()                                       # one token now belongs to a holder
    assert res.held() == 2
    b.close()


def test_a_waiting_reservation_of_two_is_not_overtaken():
    res = Residency(2)
    first = res.reserve(1)
    second = res.reserve(1)
    order = []

    def want(k, tag):
        with res.reserve(k):
            order.append(tag)

    big = threading.Thread(target=want, args=(2, "two"))
    big.start()
    assert eventually(lambda: len(res._queue) == 1)
    small = threading.Thread(target=want, args=(1, "one"))
    small.start()
    assert eventually(lambda: len(res._queue) == 2)
    first.close()                                          # one unit is free: "one" must wait
    time.sleep(0.3)
    assert order == []
    second.close()
    big.join(5), small.join(5)
    assert order == ["two", "one"]


def test_release_is_idempotent():
    res = Residency(2)
    r = res.reserve(2)
    token = r.transfer()
    token.release()
    token.release()
    r.close()
    r.close()
    with res.reserve(2):
        pass
    with pytest.raises(Cancelled):                         # still exactly two units
        with res.reserve(2):
            res.reserve(1, report=refuse)


class _Cyclic:
    def __init__(self):
        self.me = self


def test_capacity_is_not_granted_before_released_garbage_is_collected():
    res = Residency(2)
    gc.disable()
    try:
        r = res.reserve(2)
        token = r.transfer()
        garbage = _Cyclic()
        ref = weakref.ref(garbage)
        del garbage
        assert ref() is not None                           # reached: awaiting collection
        token.release()
        r.close()
        with res.reserve(2):
            assert ref() is None                           # collected before the grant
        assert res.collections == 1
    finally:
        gc.enable()


def test_spare_capacity_costs_no_collection():
    res = Residency(4)
    with res.reserve(1), res.reserve(2):
        pass
    assert res.collections == 0


def test_evict_runs_before_waiting_and_without_the_lock():
    res = Residency(2)
    idle = [res.reserve(1).transfer(), res.reserve(1).transfer()]
    calls = []

    def evict(shortfall):
        assert res._mutex.acquire(blocking=False)          # no lock held by reserve
        res._mutex.release()
        calls.append(shortfall)
        n = 0
        while idle and n < shortfall:
            idle.pop().release()
            n += 1
        return n

    with res.reserve(2, evict=evict):
        pass
    assert calls == [2] and res.collections == 1          # one collection for both units


def test_cancelled_reservation_is_withdrawn_and_successor_granted():
    res = Residency(2)
    held = res.reserve(2)
    cancel = threading.Event()
    got = threading.Event()

    def head():
        try:
            res.reserve(2, report=lambda: cancel.is_set() and refuse())
        except Cancelled:
            pass

    def successor():
        with res.reserve(1):
            got.set()

    a = threading.Thread(target=head)
    a.start()
    assert eventually(lambda: len(res._queue) == 1)
    b = threading.Thread(target=successor)
    b.start()
    assert eventually(lambda: len(res._queue) == 2)
    cancel.set()
    assert eventually(lambda: len(res._queue) == 1)
    held.close()
    assert got.wait(5)
    a.join(5), b.join(5)


# ----------------------------------------------------- implementation review (Codex) fixes
def test_a_unit_released_during_a_collection_waits_for_the_next_one(monkeypatch):
    """A release that lands after the waiter's collection finished (but before it takes the
    mutex) covers memory that collection never saw; it must not be granted on that one."""
    from apex.trackside import residency as module

    res = Residency(2)
    r = res.reserve(2)
    first, second = r.transfer(), r.transfer()
    first.release()
    late = {"garbage": _Cyclic()}
    ref = weakref.ref(late["garbage"])
    real = gc.collect
    calls = []

    def collect():
        calls.append(1)
        real()
        if len(calls) == 1:                                # released just after collecting
            late.clear()
            second.release()

    monkeypatch.setattr(module.gc, "collect", collect)
    gc.disable()
    try:
        with res.reserve(2):
            assert ref() is None                           # granted only after a later pass
        assert len(calls) >= 2
    finally:
        gc.enable()


def test_a_bound_unit_is_free_only_once_its_session_has_died():
    res = Residency(2)
    r = res.reserve(2)
    token = r.transfer()
    session = _Cyclic()
    token.bind(session)
    token.release()                                        # disowned, but still referenced
    r.close()
    deadline = time.monotonic() + 0.4

    def until_deadline():
        if time.monotonic() > deadline:
            raise Cancelled

    with pytest.raises(Cancelled):
        res.reserve(2, report=until_deadline)
    ref = weakref.ref(session)
    del session                                            # cyclic: needs a collection
    assert ref() is not None
    with res.reserve(2):
        assert ref() is None
    assert res.held() == 0


def test_a_session_dying_before_its_release_frees_the_unit_on_release():
    res = Residency(2)
    r = res.reserve(1)
    token = r.transfer()
    session = _Cyclic()
    token.bind(session)
    del session
    gc.collect()                                           # died while still owned
    assert res.held() == 1
    token.release()
    with res.reserve(2):
        pass


def test_the_death_callback_never_takes_the_residency_lock():
    """The finalizer may run inside any allocation, including one made while the mutex is
    held; it must only queue, never lock (the 2a clock-cache deadlock class)."""
    res = Residency(2)
    r = res.reserve(1)
    token = r.transfer()
    session = _Cyclic()
    token.bind(session)
    token.release()
    del session
    done = threading.Event()

    def collect_under_the_mutex():
        with res._mutex:
            gc.collect()                                   # runs the finalizer right here
        done.set()

    t = threading.Thread(target=collect_under_the_mutex, daemon=True)
    t.start()
    assert done.wait(5), "the death callback blocked on the residency mutex"
    with res.reserve(2):
        pass


def test_a_waiter_cancelled_as_its_permit_arrives_never_transfers():
    gate = FairGate(1)
    cancel = threading.Event()
    holding, leave = threading.Event(), threading.Event()
    outcome = []

    def holder():
        with gate.hold():
            holding.set()
            leave.wait(5)

    def waiter():
        try:
            with gate.hold(lambda: cancel.is_set() and refuse()):
                outcome.append("transferred")
        except Cancelled:
            outcome.append("cancelled")

    h = threading.Thread(target=holder)
    h.start()
    assert holding.wait(5)
    w = threading.Thread(target=waiter)
    w.start()
    assert eventually(lambda: gate.waiting() == 1)
    cancel.set()
    leave.set()                                            # grant arrives with cancel set
    h.join(5)
    w.join(5)
    assert outcome == ["cancelled"] and gate._free == 1


# ----------------------------------------------------- implementation review cycle 2 fixes
def test_a_slow_collection_never_suppresses_cancellation(monkeypatch):
    from apex.trackside import residency as module

    res = Residency(2)
    r = res.reserve(2)
    token = r.transfer()
    session = _Cyclic()
    token.bind(session)
    token.release()                                        # pending while `session` lives
    r.close()
    cancel = threading.Event()

    def slow_collect():
        if res.collections >= 3:
            raise RuntimeError("cancellation was never checked")
        time.sleep(0.6)                                    # longer than the recollect pause
        cancel.set()

    monkeypatch.setattr(module.gc, "collect", slow_collect)
    with pytest.raises(Cancelled):
        res.reserve(2, report=lambda: cancel.is_set() and refuse())
    assert res.collections == 1
    del session


def test_an_interrupted_bind_never_credits_a_unit_twice(monkeypatch):
    from apex.trackside import residency as module

    real = module.weakref.finalize

    def interrupted(*args):
        real(*args)                                        # registered, then interrupted
        raise KeyboardInterrupt

    res = Residency(2)
    r = res.reserve(2)
    token = r.transfer()
    session = _Cyclic()
    monkeypatch.setattr(module.weakref, "finalize", interrupted)
    with pytest.raises(KeyboardInterrupt):
        token.bind(session)
    monkeypatch.setattr(module.weakref, "finalize", real)
    token.release()
    r.close()
    del session
    gc.collect()
    with res.reserve(2):
        assert res.held() == 2
        assert (res._free, res._reclaimable, res._pending) == (0, 0, 0)   # nothing over-credited
    assert res._pending == 0 and res._free + res._reclaimable == res.units == 2


def test_releases_during_every_collection_never_suppress_cancellation(monkeypatch):
    """Each collection sees a fresh release, so another is due at once; cancellation is still
    checked after every collection."""
    from apex.trackside import residency as module

    res = Residency(3)
    r = res.reserve(3)
    sessions = [_Cyclic() for _ in range(3)]
    tokens = [r.transfer() for _ in range(3)]
    for token, session in zip(tokens, sessions):
        token.bind(session)                                # all stay alive: never freed
    tokens[0].release()
    later = iter(tokens[1:])
    cancel = threading.Event()

    def collect():
        token = next(later, None)
        if token is None:
            raise RuntimeError("cancellation was never checked")
        token.release()                                    # a fresh release each time
        cancel.set()

    monkeypatch.setattr(module.gc, "collect", collect)
    with pytest.raises(Cancelled):
        res.reserve(3, report=lambda: cancel.is_set() and refuse())
    assert res.collections == 1
    del sessions
