"""Bounded local jobs with cooperative cancellation and stage progress."""
import logging
import traceback
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass, field
from threading import Lock, RLock, local
from time import monotonic
from uuid import uuid4

from .models import ErrorDetail, Job

LOG = logging.getLogger(__name__)


def _forget_frames(error):
    """Clear the locals of the finished frames of `error` and every exception chained to it.
    The traceback keeps its files and lines for logging, but a handler that keeps the record
    no longer keeps what the job was using (a decoded session holds reserved capacity)."""
    pending, seen = [error], set()
    while pending:
        current = pending.pop()
        if current is None or id(current) in seen:
            continue
        seen.add(id(current))
        traceback.clear_frames(current.__traceback__)
        pending += [current.__cause__, current.__context__]
ACTIVE = {"queued", "running", "cancelling"}
LEASE_SECONDS = 300.0      # a lease nobody renews (by polling its job) lapses after this
GRACE_SECONDS = 3.0        # an unwanted job is cancelled only after staying unwanted this long
VISITORS = 4096            # intent records kept, most recently active first


@dataclass(frozen=True)
class Holder:
    """Who a request speaks for. `visitor` is one browser tab, as an opaque digest the website
    proxy derives; `generation` is that tab's selection counter. A request without both, or
    from the operator, is anonymous: what it submits is never cancelled for lack of interest."""
    visitor: str | None = None
    generation: int = 0
    admin: bool = False

    @property
    def named(self) -> bool:
        return self.visitor is not None and not self.admin


ANONYMOUS = Holder()


@dataclass
class Intent:
    """A tab's latest selection, and the generations it has released."""
    highest: int = 0
    released: int = 0
    seen: float = 0.0


class ServiceError(Exception):
    def __init__(self, status: int, code: str, message: str, *, retryable=False):
        super().__init__(message)
        self.status = status
        self.detail = ErrorDetail(code=code, message=message, retryable=retryable)


class Cancelled(Exception):
    pass


def is_control(error: BaseException) -> bool:
    """A cancellation or time-limit signal raised through `report()`. Isolation guards that
    catch broad exceptions around optional work must let these through."""
    return isinstance(error, Cancelled) or (
        isinstance(error, ServiceError) and error.detail.code == "processing_timeout")


class PartialResult(str):
    """URL of timing already published after the spatial deadline was handled."""


def _timeout():
    return ServiceError(504, "processing_timeout",
                        "Processing exceeded its time limit. Try again.", retryable=True)


def _failure(error):
    return {"state": "failed", "message": error.detail.message, "error": error.detail}


_CANCELLED = {"state": "cancelled", "message": "Processing cancelled."}


@dataclass
class Entry:
    view: Job
    deadline: float
    revision: str | None = None
    cancelled: float | None = None
    key: str = ""
    # visitor -> [generation, last renewed]. A named lease makes the job cancellable once the
    # set stays empty through the grace; an anonymous or operator hold never lets it be.
    leases: dict = field(default_factory=dict)
    named: bool = False
    held: bool = False
    orphaned: float | None = None

    def finish(self, update):
        self.view = self.view.model_copy(update=update | {"retry_after_ms": None})


class Jobs:
    """Keep waiting callbacks here so cancelled work cannot pile up in the executor.

    The deadline includes queue time. A blocked thread keeps its physical slot until it exits;
    a cancelled one gives up its deduplication key at once, so a resubmission gets a successor
    that waits for the slot. The process supervisor handles hard stalls.

    Latest selection wins: each submitter holds a lease on the job. A tab's newer selection
    supersedes its older leases, a release or a lapse drops them, and a job that had a named
    lease is cancelled when it has had none for the grace period, unless an anonymous or
    operator submitter holds it. Advancing a tab's intent, superseding and attaching a lease
    happen under one lock.
    """

    def __init__(self, workers: int, max_pending: int, timeout: float, retention=1800, *,
                 lease_seconds=LEASE_SECONDS, grace=GRACE_SECONDS):
        self.pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="trackside")
        self.workers = workers
        self.max_pending = max_pending
        self.timeout = timeout
        self.retention = retention
        self.entries: dict[str, Entry] = {}
        self.active: dict[str, str] = {}
        self.pending = {}
        self.finished: dict[str, float] = {}
        self.retiring: set[str] = set()     # cancelled, still executing, key already free
        self.visitors: OrderedDict[str, Intent] = OrderedDict()
        self.lease_seconds = lease_seconds
        self.grace = grace
        self.lock = RLock()
        self._worker = local()              # the job the calling worker thread runs
        self.ingress = Lock()
        self.closed = False

    @contextmanager
    def acquisition(self, report):
        """Only one provider operation, including its bounded fan-out, at once."""
        while not self.ingress.acquire(timeout=0.1):
            report()
        try:
            report()
            yield
        finally:
            self.ingress.release()

    def _release(self, key, update):
        ident = self.active.pop(key)
        entry = self.entries[ident]
        if entry.view.state in ACTIVE:
            entry.finish(update)
        self.finished[ident] = monotonic()

    # ----- leases

    def _vacated(self, entry, now):
        if entry.named and not entry.held and not entry.leases and entry.orphaned is None:
            entry.orphaned = now

    def _lapse(self, ident, now):
        """Drop the entry's lapsed leases; cancel it once it has been unwanted for the grace."""
        entry = self.entries[ident]
        for visitor, (_, renewed) in list(entry.leases.items()):
            if now - renewed > self.lease_seconds:
                del entry.leases[visitor]
        self._vacated(entry, now)
        if (entry.orphaned is not None and now >= entry.orphaned + self.grace
                and entry.cancelled is None and self.active.get(entry.key) == ident):
            LOG.info("Trackside job %s cancelled: no viewer wants it", ident)
            self._cancel(ident, now)

    def _advance(self, holder, now):
        """Record a tab's selection generation. False when the request is stale: older than the
        tab's latest selection, or released. A newer generation supersedes the tab's older
        leases everywhere."""
        if not holder.named:
            return True
        intent = self.visitors.get(holder.visitor)
        if intent is None:
            intent = self.visitors[holder.visitor] = Intent()
        intent.seen = now
        self.visitors.move_to_end(holder.visitor)
        while self.visitors:
            oldest = next(iter(self.visitors.values()))
            if len(self.visitors) <= VISITORS and now - oldest.seen <= 2 * self.lease_seconds:
                break
            self.visitors.popitem(last=False)
        if holder.generation <= intent.released or holder.generation < intent.highest:
            return False
        if holder.generation > intent.highest:
            intent.highest = holder.generation
            self._drop(holder.visitor, lambda generation: generation < holder.generation, now)
        return True

    def _drop(self, visitor, which, now):
        for ident in list(self.active.values()):
            entry = self.entries[ident]
            lease = entry.leases.get(visitor)
            if lease is not None and which(lease[0]):
                del entry.leases[visitor]
                self._vacated(entry, now)

    def _attach(self, entry, holder, now):
        if holder.named:
            entry.leases[holder.visitor] = [holder.generation, now]
            entry.named = True
            entry.orphaned = None
        else:
            entry.held = True

    def intent(self, holder=ANONYMOUS):
        """Register a request's selection (a cache hit submits nothing). False when stale."""
        with self.lock:
            now = monotonic()
            fresh = self._advance(holder, now)
            self._expire(now)
            return fresh

    def attach(self, key, holder):
        """`holder` also needs the active job for `key` (a comparison waits for its session's
        load): it gets a lease there, so the load stays wanted while the comparison is."""
        with self.lock:
            now = monotonic()
            if not self._advance(holder, now):
                return
            ident = self.active.get(key)
            if ident is not None and self.entries[ident].view.state in ("queued", "running"):
                self._attach(self.entries[ident], holder, now)

    def release(self, holder):
        """Best effort, from a closing tab: drop its leases up to `holder.generation`, and treat
        any later request at or below it as stale."""
        if not holder.named:
            return
        with self.lock:
            now = monotonic()
            self._advance(holder, now)
            intent = self.visitors.get(holder.visitor)
            if intent is not None:
                intent.released = max(intent.released, holder.generation)
            self._drop(holder.visitor, lambda generation: generation <= holder.generation, now)
            self._expire(now)

    def _expire(self, now):
        for ident in list(self.active.values()):
            self._lapse(ident, now)
        for key, ident in list(self.active.items()) + [(None, i) for i in self.retiring]:
            entry = self.entries[ident]
            if key in self.pending and now >= entry.deadline:
                del self.pending[key]
                self._release(key, _failure(_timeout()))
            elif entry.view.state in ACTIVE:
                # Allow a cooperative worker to finish publishing an explicitly
                # limited comparison before exposing the timeout to pollers.
                if entry.cancelled is not None and now >= entry.cancelled + 0.25:
                    entry.finish(_CANCELLED)
                elif now >= entry.deadline + 0.25:
                    entry.finish(_failure(_timeout()))
        while self.finished:
            ident = next(iter(self.finished))
            if len(self.finished) <= 1024 and now - self.finished[ident] <= self.retention:
                break
            del self.finished[ident], self.entries[ident]

    def stalled(self, grace=30.0):
        """Called by the production watchdog even when there is no polling traffic."""
        with self.lock:
            now = monotonic()
            self._expire(now)
            for ident in [*self.active.values(), *self.retiring]:
                entry = self.entries[ident]
                stop = entry.deadline
                if entry.cancelled is not None:
                    stop = min(stop, entry.cancelled)
                if now >= stop + grace:
                    return True
            return False

    def _dispatch(self):
        self._expire(monotonic())
        while (self.pending
               and len(self.active) - len(self.pending) + len(self.retiring) < self.workers):
            key = next(iter(self.pending))
            run = self.pending.pop(key)
            self.pool.submit(self._run, key, self.entries[self.active[key]], run)

    def submit(self, key, kind, session_id, run, *, revision=None, holder=ANONYMOUS):
        with self.lock:
            now = monotonic()
            if not self._advance(holder, now):
                raise ServiceError(409, "selection_superseded",
                                   "A newer selection replaced this request.")
            self._expire(now)
            if not self.closed and key in self.active:
                entry = self.entries[self.active[key]]
                if entry.view.state in ("queued", "running"):
                    self._attach(entry, holder, now)
                    return entry.view.model_copy(deep=True)
            if self.closed or key in self.active or len(self.active) >= self.max_pending:
                raise ServiceError(503, "queue_full", "Trackside is busy. Try again shortly.",
                                   retryable=True)
            ident = uuid4().hex
            entry = Entry(Job(job_id=ident, kind=kind, session_id=session_id, state="queued",
                              stage="queued", message="Waiting for a processing slot.",
                              retry_after_ms=750), now + self.timeout, revision, key=key)
            self._attach(entry, holder, now)
            self.active[key] = ident
            self.entries[ident] = entry
            self.pending[key] = run
            self._dispatch()
            return entry.view.model_copy(deep=True)

    def get(self, ident, holder=ANONYMOUS):
        """The job's state. A poll from a tab's current selection is that selection wanting
        the job: it takes or renews the tab's lease on it while the job is active, and renews
        the selection's other leases (a comparison's poll keeps the load it waits for)."""
        with self.lock:
            now = monotonic()
            fresh = self._advance(holder, now)
            entry = self.entries.get(ident)
            if fresh and holder.named and entry is not None:
                if (entry.view.state in ("queued", "running")
                        and self.active.get(entry.key) == ident):
                    self._attach(entry, holder, now)
                for each in self.active.values():
                    lease = self.entries[each].leases.get(holder.visitor)
                    if lease is not None and lease[0] == holder.generation:
                        lease[1] = now
            self._expire(now)
            entry = self.entries.get(ident)    # history may have just expired
            if entry is None:
                raise ServiceError(404, "job_not_found", "This processing job is unavailable.")
            return entry.view.model_copy(deep=True)

    def _cancel(self, ident, now):
        entry = self.entries[ident]
        if entry.view.state not in ("queued", "running"):
            return
        entry.cancelled = now
        key = entry.key
        if key in self.pending and self.active.get(key) == ident:
            del self.pending[key]
            self._release(key, _CANCELLED)
            return
        entry.view = entry.view.model_copy(update={"state": "cancelling",
                                                   "message": "Cancellation requested."})
        if self.active.get(key) == ident:
            # Still executing until its next report(): it keeps its worker, not its key.
            del self.active[key]
            self.retiring.add(ident)

    def cancel(self, ident):
        with self.lock:
            self.get(ident)
            self._cancel(ident, monotonic())
            return self.entries[ident].view.model_copy(deep=True)

    def current(self):
        """The ID of the job the calling thread is running, or None outside a job."""
        return getattr(self._worker, "ident", None)

    def live(self, ident):
        """Whether the job still runs for its viewers: queued or running, not cancelled and
        within its time limit (False once it has ended, even while its worker unwinds)."""
        with self.lock:
            now = monotonic()
            self._expire(now)
            entry = self.entries.get(ident)
            return (entry is not None and entry.view.state in ("queued", "running")
                    and entry.cancelled is None and now < entry.deadline)

    def revision(self, ident):
        with self.lock:
            self.get(ident)
            return self.entries[ident].revision

    def _run(self, key, entry, run):
        def report(stage=None, message=None, **changes):
            with self.lock:
                if entry.cancelled is None and self.active.get(key) == entry.view.job_id:
                    self._lapse(entry.view.job_id, monotonic())
                if entry.cancelled is not None:
                    raise Cancelled
                if monotonic() >= entry.deadline:
                    raise _timeout()
                if stage is not None:
                    if revision := changes.pop("revision", None):
                        entry.revision = revision
                    entry.view = entry.view.model_copy(update={
                        "state": "running", "stage": stage, "message": message, **changes})

        partial = False
        self._worker.ident = entry.view.job_id
        try:
            report()
            result_url = run(report)
            partial = isinstance(result_url, PartialResult)
        except Cancelled as error:
            _forget_frames(error)
            update = _CANCELLED
        except ServiceError as error:
            _forget_frames(error)
            update = _failure(error)
        except Exception as error:
            _forget_frames(error)
            LOG.exception("Trackside job %s failed", entry.view.job_id)
            update = _failure(ServiceError(500, "processing_failed",
                                           "Trackside processing failed.", retryable=True))
        else:
            update = {"state": "succeeded", "stage": "complete", "message": "Ready.",
                      "result_url": result_url}
        finally:
            self._worker.ident = None
        with self.lock:
            if entry.cancelled is not None:
                update = _CANCELLED
            elif not partial and monotonic() >= entry.deadline:
                update = _failure(_timeout())
            ident = entry.view.job_id
            if self.active.get(key) == ident:
                self._release(key, update)
            else:                                # cancelled while running: key already free
                self.retiring.discard(ident)
                if entry.view.state in ACTIVE:
                    entry.finish(update)
                self.finished[ident] = monotonic()
            self._dispatch()

    def shutdown(self):
        with self.lock:
            self.closed = True
            for ident in list(self.active.values()):
                self.cancel(ident)
        self.pool.shutdown(wait=True)
