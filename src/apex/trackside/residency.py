"""Reserved capacity for decoded sessions in memory.

Every decoded session (a provider load in progress, a resident `Prepared`, or a `Prepared`
still pinned by a running job after eviction) holds one unit. A load reserves all the units it
may need (two when recovery keeps a cached copy while trying online) in one atomic step before
it decodes anything, and never asks for more while holding some, so there is no hold-and-wait.

A released unit is not free until the memory it covered is gone:

- a unit *bound* to its decoded session (`Token.bind`, done for every `Prepared`) becomes free
  only when it has been released AND the session has died. A finalizer reports the death
  through a lock-free queue (it may run inside any allocation, even one made under the
  mutex), and the mutex holder drains it;
- an unbound unit (the surplus of a recovery reservation) is *reclaimable*: it becomes free
  after a collection that started after its release.

A waiter that needs capacity runs `gc.collect()` (outside every lock) when anything released
may still be awaiting collection, so capacity is never granted while released memory may be
live, and paths with spare capacity never pay for a collection.

Grants are first come, first served: a waiting reservation of two is not overtaken by later
reservations of one. Lock order: callers may hold `Service.guard` when releasing a token
(guard -> mutex); `reserve` calls `evict` with no lock held.
"""
from __future__ import annotations

import gc
import threading
import time
import weakref
from collections import deque

# While only bound units await their sessions' deaths, a short head waiter collects again no
# sooner than this after its previous collection ended, nor sooner than twice that collection's
# duration (a session's last reference may be a frame that is just ending).
RECOLLECT_SECONDS = 0.5


class Token:
    """One unit of decoded-session capacity, released exactly once.

    State, changed only under the residency mutex: "owned" -> "reclaimable" (released,
    unbound), or "owned" -> "pending" (released, bound, session alive) -> "freed", or
    "owned" -> "freed" (released after its session died). A token counts as bound only once
    its finalizer is recorded, so an interrupted bind leaves it unbound, never half bound; a
    death notice for a token that is not pending changes nothing."""

    __slots__ = ("_owner", "_state", "_finalizer", "_dead", "__weakref__")

    def __init__(self, owner: "Residency"):
        self._owner = owner
        self._state = "owned"
        self._finalizer = None
        self._dead = False

    def bind(self, session):
        """Free this unit only once `session` has died (and the unit was released)."""
        finalizer = weakref.finalize(session, self._owner._dead.append, self)   # never locks
        finalizer.atexit = False
        self._finalizer = finalizer

    @property
    def _released(self) -> bool:
        return self._state != "owned"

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

    def assign(self, prepared):
        """Give one token to `prepared`, bound to its decoded session. The token stays in
        this reservation (released on exit) until `prepared` owns it, so no interruption
        between the two can lose it; a token both own is released once (idempotent)."""
        token = self._tokens[-1]
        session = getattr(prepared, "session", prepared)
        try:
            token.bind(session)
        except TypeError:                      # not weak-referenceable: bind the owner
            token.bind(prepared)
        prepared._token = token
        self._tokens.pop()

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
        self._reclaimable = 0                # released, unbound: free after a collection
        self._pending = 0                    # released, bound, session not yet seen dead
        self._dead: deque[Token] = deque()   # appended by finalizers without the mutex
        self._releases = 0
        self._queue: deque[_Waiter] = deque()
        self._mutex = threading.Lock()
        self._changed = threading.Condition(self._mutex)
        self.collections = 0                 # observed by tests

    # ------------------------------------------------------------------ accounting
    def held(self) -> int:
        """Units whose tokens have not been released."""
        with self._mutex:
            self._drain_locked()
            return self.units - self._free - self._reclaimable - self._pending

    def _drain_locked(self):
        while self._dead:
            token = self._dead.popleft()
            token._dead = True
            if token._state == "pending":
                token._state = "freed"
                self._pending -= 1
                self._free += 1

    def _release(self, token: Token):
        with self._mutex:
            self._drain_locked()
            if token._state != "owned":
                return
            self._releases += 1
            if token._finalizer is None:
                token._state = "reclaimable"
                self._reclaimable += 1
            elif token._dead:
                token._state = "freed"
                self._free += 1
            else:
                token._state = "pending"
                self._pending += 1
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
            seen, ready = -1, float("-inf")  # releases covered; earliest time to recollect
            while True:
                with self._mutex:
                    self._drain_locked()
                    if self._try_grant_locked(waiter):
                        return Reservation(Token(self) for _ in range(k))
                    head = self._queue[0] is waiter
                    shortfall = k - self._free - self._reclaimable - self._pending
                if head and shortfall > 0 and evict is not None and not evicted:
                    evicted = True
                    evict(shortfall)
                with self._mutex:
                    self._drain_locked()
                    covered = self._reclaimable      # released before the collection starts
                    releases = self._releases
                    awaiting = covered or self._pending
                fresh = releases != seen or time.monotonic() >= ready
                if head and awaiting and self._free < k and fresh:
                    seen, started = releases, time.monotonic()
                    gc.collect()             # released sessions may be cyclic garbage
                    self.collections += 1
                    ended = time.monotonic()
                    ready = ended + max(RECOLLECT_SECONDS, 2 * (ended - started))
                    with self._mutex:
                        self._reclaimable -= covered
                        self._free += covered
                        self._drain_locked()
                    if report is not None:
                        report()             # a collection is never a reason not to stop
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
