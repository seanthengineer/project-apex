"""Reserved capacity for decoded sessions in memory.

Every decoded session (a provider load in progress, a resident `Prepared`, or a `Prepared`
still pinned by a running job after eviction) holds one unit. A load reserves all the units it
may need (two when recovery keeps a cached copy while trying online) in one atomic step before
it decodes anything, and never asks for more while holding some, so there is no hold-and-wait.

A released unit is *reclaimable*, not free: the session it covered may be cyclic and still
awaiting collection. A waiter that needs capacity runs `gc.collect()` (outside every lock)
before turning reclaimable units into free ones, so capacity is never granted while released
memory may still be live, and paths with spare capacity never pay for a collection.

Grants are first come, first served: a waiting reservation of two is not overtaken by later
reservations of one. Lock order: callers may hold `Service.guard` when releasing a token
(guard -> mutex); `reserve` calls `evict` with no lock held.
"""
from __future__ import annotations

import gc
import threading
from collections import deque


class Token:
    """One unit of decoded-session capacity, released exactly once."""

    __slots__ = ("_owner", "_released")

    def __init__(self, owner: "Residency"):
        self._owner = owner
        self._released = False

    def release(self):
        self._owner._release(self)

    @property
    def released(self) -> bool:
        return self._released


class Reservation:
    """The tokens of one load. `transfer()` hands one to the new `Prepared`; leaving the
    `with` block releases the rest."""

    def __init__(self, tokens):
        self._tokens = list(tokens)

    def transfer(self) -> Token:
        return self._tokens.pop()

    def close(self):
        while self._tokens:
            self._tokens.pop().release()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False


class _Waiter:
    __slots__ = ("k",)

    def __init__(self, k):
        self.k = k


class Residency:
    def __init__(self, units: int):
        if units < 2:
            raise ValueError("Decoded-session capacity must be at least two units.")
        self.units = units
        self._free = units
        self._reclaimable = 0
        self._queue: deque[_Waiter] = deque()
        self._mutex = threading.Lock()
        self._changed = threading.Condition(self._mutex)
        self.collections = 0                 # observed by tests

    # ------------------------------------------------------------------ accounting
    def held(self) -> int:
        with self._mutex:
            return self.units - self._free - self._reclaimable

    def _release(self, token: Token):
        with self._mutex:
            if token._released:
                return
            token._released = True
            self._reclaimable += 1
            self._changed.notify_all()

    def _try_grant_locked(self, waiter) -> bool:
        if self._queue[0] is waiter and self._free >= waiter.k:
            self._free -= waiter.k
            self._queue.popleft()
            self._changed.notify_all()       # the next waiter may now be at the head
            return True
        return False

    # ------------------------------------------------------------------ reserve
    def reserve(self, k: int, report=None, evict=None) -> Reservation:
        """`k` tokens, waiting (cancellably, via `report`) until they can be granted in order.
        `evict(shortfall)` drops up to `shortfall` idle residents (least recently used first)
        and returns how many it released; only the head waiter calls it, with no lock held, at
        most once between waits. One collection then covers every unit released so far."""
        if not 1 <= k <= self.units:
            raise ValueError("A reservation must be between one unit and the capacity.")
        waiter = _Waiter(k)
        with self._mutex:
            self._queue.append(waiter)
        try:
            evicted = False
            while True:
                with self._mutex:
                    if self._try_grant_locked(waiter):
                        return Reservation(Token(self) for _ in range(k))
                    head = self._queue[0] is waiter
                    shortfall = k - self._free - self._reclaimable
                if head and shortfall > 0 and evict is not None and not evicted:
                    evicted = True
                    evict(shortfall)
                with self._mutex:
                    reclaimable = self._reclaimable
                if head and reclaimable:
                    gc.collect()             # released sessions may be cyclic garbage
                    self.collections += 1
                    with self._mutex:
                        self._free += self._reclaimable
                        self._reclaimable = 0
                    continue
                with self._mutex:
                    self._changed.wait(0.1)
                evicted = False
                if report is not None:
                    report()
        except BaseException:
            with self._mutex:
                if waiter in self._queue:
                    self._queue.remove(waiter)
                self._changed.notify_all()
            raise
