"""Bounded local jobs with cooperative cancellation and stage progress."""
import logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from threading import Event, RLock
from time import monotonic
from uuid import uuid4

from .models import ErrorDetail, Job

LOG = logging.getLogger(__name__)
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


@dataclass
class Entry:
    view: Job
    limit: float
    revision: str | None = None
    cancelled: Event = field(default_factory=Event)
    finished: float | None = None


class Jobs:
    def __init__(self, workers: int, max_pending: int, timeout: float, retention=1800):
        self.pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="trackside")
        self.max_pending = max_pending
        self.timeout = timeout
        self.retention = retention
        self.entries: dict[str, Entry] = {}
        self.active: dict[str, str] = {}
        self.lock = RLock()

    def submit(self, key, kind, session_id, run, *, revision=None):
        with self.lock:
            now = monotonic()
            for ident, entry in list(self.entries.items()):
                if entry.finished is not None and now - entry.finished > self.retention:
                    del self.entries[ident]
            if key in self.active:
                return self.entries[self.active[key]].view.model_copy(deep=True)
            if len(self.active) >= self.max_pending:
                raise ServiceError(503, "queue_full", "Trackside is busy. Try again shortly.",
                                   retryable=True)
            ident = uuid4().hex
            entry = Entry(Job(job_id=ident, kind=kind, session_id=session_id, state="queued",
                              stage="queued", message="Waiting for a processing slot.",
                              retry_after_ms=750), self.timeout, revision)
            self.active[key] = ident
            self.entries[ident] = entry
            self.pool.submit(self._run, key, entry, run)
            return entry.view.model_copy(deep=True)

    def get(self, ident):
        with self.lock:
            entry = self.entries.get(ident)
            if entry is None:
                raise ServiceError(404, "job_not_found", "This processing job is unavailable.")
            return entry.view.model_copy(deep=True)

    def cancel(self, ident):
        with self.lock:
            view = self.get(ident)
            if view.state in ACTIVE:
                entry = self.entries[ident]
                entry.cancelled.set()
                entry.view = view.model_copy(update={"state": "cancelling",
                                                     "message": "Cancellation requested."})
            return self.get(ident)

    def revision(self, ident):
        with self.lock:
            self.get(ident)
            return self.entries[ident].revision

    def _run(self, key, entry, run):
        deadline = monotonic() + entry.limit

        def report(stage=None, message=None, **changes):
            if entry.cancelled.is_set():
                raise Cancelled
            if monotonic() >= deadline:
                raise ServiceError(504, "processing_timeout",
                                   "Processing exceeded its time limit. Try again.",
                                   retryable=True)
            if stage is not None:
                with self.lock:
                    if revision := changes.pop("revision", None):
                        entry.revision = revision
                    entry.view = entry.view.model_copy(update={
                        "state": "running", "stage": stage, "message": message, **changes})

        try:
            report()
            result_url = run(report)
        except Cancelled:
            update = {"state": "cancelled", "message": "Processing cancelled."}
        except ServiceError as error:
            update = {"state": "failed", "message": error.detail.message, "error": error.detail}
        except Exception:
            LOG.exception("Trackside job %s failed", entry.view.job_id)
            update = {"state": "failed", "message": "Trackside processing failed.",
                      "error": ErrorDetail(code="processing_failed",
                                           message="Trackside processing failed.", retryable=True)}
        else:
            update = {"state": "succeeded", "stage": "complete", "message": "Ready.",
                      "result_url": result_url}
        with self.lock:
            entry.finished = monotonic()
            entry.view = entry.view.model_copy(update=update | {"retry_after_ms": None})
            self.active.pop(key, None)

    def shutdown(self):
        with self.lock:
            for ident in self.active.values():
                self.entries[ident].cancelled.set()
        self.pool.shutdown(wait=True)
