"""Single-process production guardrails. Retire only regenerable store records."""
import logging
import os
import re
import shutil
from threading import Event, Thread
from time import time

from . import models as m

LOG = logging.getLogger(__name__)
DERIVED = ("comparison-final", "damaged", "series", "observations", "reference",
           "reference-inputs", "reference-failure", "lap-tracks", "session-details",
           "session-current")
MIN_FREE = 512 * 1024**2


def prune(root, *, limit=4 * 1024**3, days=30):
    """Under the exclusive startup lock. Evict whole generations to avoid dangling links."""
    records = []
    size = 0
    cutoff = time() - days * 86400
    expired = False
    for namespace in DERIVED:
        folder = root / namespace
        if folder.is_symlink():
            raise ValueError("Derived storage cannot be a symlink.")
        # An interrupted atomic write can leave its temporary file behind. No writers
        # are active while the exclusive startup lock is held.
        for path in folder.glob("tmp*.tmp"):
            if (re.fullmatch(r"tmp[a-z0-9_]{8}\.tmp", path.name)
                    and path.is_file() and not path.is_symlink()):
                path.unlink()
        for path in folder.glob("*.json"):
            if not re.fullmatch(r"[a-f0-9]{64}\.json", path.name) or path.is_symlink():
                continue
            info = path.stat()
            records.append(path)
            size += info.st_size
            expired |= info.st_mtime < cutoff
    if expired or size > limit or not has_space(root):
        LOG.warning("Retiring %d generated records (%d bytes)", len(records), size)
        for path in records:
            path.unlink()


def has_space(root):
    return shutil.disk_usage(root).free >= MIN_FREE


def watchdog(jobs, stop: Event):
    while not stop.wait(5):
        if jobs.stalled():
            # A Python thread blocked in provider/native code cannot be killed safely.
            # systemd restarts this single process. Published records are atomic.
            LOG.critical("Worker failed to stop within its grace period. Restart required.")
            os._exit(1)


def supervise(jobs):
    stop = Event()
    Thread(target=watchdog, args=(jobs, stop), daemon=True).start()
    return stop


class RequestLimit:
    """Count streamed bytes before FastAPI parses the selection, regardless of framing."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.app(scope, receive, send)
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            if len(body) + len(chunk) > 16384:
                from starlette.responses import JSONResponse
                error = m.ErrorDetail(code="request_too_large", message="Request exceeds 16 KiB.")
                response = JSONResponse(m.Failure(error=error).model_dump(mode="json"), 413,
                                        headers={"Cache-Control": "private, no-store"})
                return await response(scope, receive, send)
            body.extend(chunk)
            if not message.get("more_body"):
                break
        pending = True

        async def replay():
            nonlocal pending
            if pending:
                pending = False
                return {"type": "http.request", "body": bytes(body)}
            return await receive()

        await self.app(scope, replay, send)
