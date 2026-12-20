"""A fair, cancellable limit on concurrent archive transfers, shared by every session."""
from __future__ import annotations

import threading
from collections import deque
from contextlib import contextmanager


class _Ticket:
    __slots__ = ("granted", "event")

    def __init__(self):
        self.granted = False
        self.event = threading.Event()


class FairGate:
    """At most `permits` holders at once, granted first come, first served.

    A release hands its permit directly to the oldest waiter, so a newcomer can never overtake
    someone already queued. Waiting calls `report()` at least every 0.1 s, so a cancelled or
    expired job leaves the queue promptly: a queued ticket is withdrawn, and a ticket granted
    but not yet claimed passes its permit on. Enqueue, grant, claim and withdrawal all happen
    under one mutex. The gate is innermost: nothing else is acquired while it is held."""

    def __init__(self, permits: int):
        if permits < 1:
            raise ValueError("A transfer gate needs at least one permit.")
        self.permits = permits
        self._free = permits
        self._queue: deque[_Ticket] = deque()
        self._mutex = threading.Lock()
        self.holders = 0                    # observed by tests and benchmarks
        self.peak = 0

    def _grant_locked(self):
        if self._queue:
            ticket = self._queue.popleft()
            ticket.granted = True
            ticket.event.set()
        else:
            self._free += 1

    def waiting(self) -> int:
        with self._mutex:
            return len(self._queue)

    @contextmanager
    def hold(self, report=None):
        ticket = _Ticket()
        with self._mutex:
            if self._free and not self._queue:
                self._free -= 1
                ticket.granted = True
            else:
                self._queue.append(ticket)
        try:
            while not ticket.granted and not ticket.event.wait(0.1):
                if report is not None:
                    report()
            if report is not None:
                report()                      # cancelled as the permit arrived: never start
        except BaseException:
            with self._mutex:
                if ticket.granted:
                    self._grant_locked()      # granted while leaving: pass the permit on
                else:
                    self._queue.remove(ticket)
            raise
        with self._mutex:
            self.holders += 1
            self.peak = max(self.peak, self.holders)
        try:
            yield
        finally:
            with self._mutex:
                self.holders -= 1
                self._grant_locked()
