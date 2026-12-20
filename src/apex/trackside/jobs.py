"""Bounded local jobs with cooperative cancellation and stage progress."""
import logging
import traceback
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from threading import Lock, RLock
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

    def finish(self, update):
        self.view = self.view.model_copy(update=update | {"retry_after_ms": None})


class Jobs:
    """Keep waiting callbacks here so cancelled work cannot pile up in the executor.

    The deadline includes queue time. A blocked thread keeps its physical slot and
    deduplication key until it exits. The process supervisor handles hard stalls.
    """

    def __init__(self, workers: int, max_pending: int, timeout: float, retention=1800):
        self.pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="trackside")
        self.workers = workers
        self.max_pending = max_pending
        self.timeout = timeout
        self.retention = retention
        self.entries: dict[str, Entry] = {}
        self.active: dict[str, str] = {}
        self.pending = {}
        self.finished: dict[str, float] = {}
        self.lock = RLock()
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

    def _expire(self, now):
        for key, ident in list(self.active.items()):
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
            for ident in self.active.values():
                entry = self.entries[ident]
                stop = entry.deadline
                if entry.cancelled is not None:
                    stop = min(stop, entry.cancelled)
                if now >= stop + grace:
                    return True
            return False

    def _dispatch(self):
        self._expire(monotonic())
        while self.pending and len(self.active) - len(self.pending) < self.workers:
            key = next(iter(self.pending))
            run = self.pending.pop(key)
            self.pool.submit(self._run, key, self.entries[self.active[key]], run)

    def submit(self, key, kind, session_id, run, *, revision=None):
        with self.lock:
            now = monotonic()
            self._expire(now)
            if not self.closed and key in self.active:
                view = self.entries[self.active[key]].view
                if view.state in ("queued", "running"):
                    return view.model_copy(deep=True)
            if self.closed or key in self.active or len(self.active) >= self.max_pending:
                raise ServiceError(503, "queue_full", "Trackside is busy. Try again shortly.",
                                   retryable=True)
            ident = uuid4().hex
            entry = Entry(Job(job_id=ident, kind=kind, session_id=session_id, state="queued",
                              stage="queued", message="Waiting for a processing slot.",
                              retry_after_ms=750), now + self.timeout, revision)
            self.active[key] = ident
            self.entries[ident] = entry
            self.pending[key] = run
            self._dispatch()
            return entry.view.model_copy(deep=True)

    def get(self, ident):
        with self.lock:
            self._expire(monotonic())
            entry = self.entries.get(ident)
            if entry is None:
                raise ServiceError(404, "job_not_found", "This processing job is unavailable.")
            return entry.view.model_copy(deep=True)

    def cancel(self, ident):
        with self.lock:
            view = self.get(ident)
            if view.state in ("queued", "running"):
                entry = self.entries[ident]
                entry.cancelled = monotonic()
                key = next(k for k, value in self.active.items() if value == ident)
                if key in self.pending:
                    del self.pending[key]
                    self._release(key, _CANCELLED)
                else:
                    entry.view = view.model_copy(update={"state": "cancelling",
                                                         "message": "Cancellation requested."})
            return self.entries[ident].view.model_copy(deep=True)

    def revision(self, ident):
        with self.lock:
            self.get(ident)
            return self.entries[ident].revision

    def _run(self, key, entry, run):
        def report(stage=None, message=None, **changes):
            with self.lock:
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
        with self.lock:
            if entry.cancelled is not None:
                update = _CANCELLED
            elif not partial and monotonic() >= entry.deadline:
                update = _failure(_timeout())
            self._release(key, update)
            self._dispatch()

    def shutdown(self):
        with self.lock:
            self.closed = True
            for ident in list(self.active.values()):
                self.cancel(ident)
        self.pool.shutdown(wait=True)
