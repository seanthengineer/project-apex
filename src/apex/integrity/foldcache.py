"""Fold-cache namespace isolation (M08A; closes the M08 A3 fold-cache window without
changing the frozen M06 preparation).

The problem (M08 amendment A3). The frozen preparation (scripts/m06_session.prepare) writes
the LOTO folds it builds to `<out>/folds_<pool_id>.pkl` and, on a later call, loads any file
of that name as validated. Under M08 amendment A1 the prospective runner patches the builder
to return unchecked DIAGNOSTIC folds after a FoldError, so for a moment, or permanently after
a crash, unchecked folds sit at the validated path, where the R0 runner (through the same
frozen preparation) would load them.

The remedy here works at the namespace boundary:
  1. the frozen preparation is pointed at a private, process-unique STAGING directory that
     no consumer reads (`staging_dir`);
  2. the staging directory is seeded only with fold files that carry a verification record
     whose SHA-256 matches (`seed_verified`); anything else is rebuilt;
  3. after preparation the runner classifies the build, and `publish` places VALIDATED folds
     at the validated path (atomic replace, record written last) and DIAGNOSTIC folds under
     `diagnostic/` with an `.unchecked.pkl` name. A diagnostic build never touches the
     validated namespace, at any moment.
Readers must accept a fold file only through `is_verified` (or a staging seed). A file at the
validated path without a matching record is treated as unverified.

No FastF1 or pickle loading here: this module moves bytes and records hashes.
"""

from __future__ import annotations

import errno
import hashlib
import json
import os
import shutil
import sys
import threading
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

RECORD_SUFFIX = ".verified.json"
STAGING = ".staging"
DIAGNOSTIC = "diagnostic"
STATUSES = ("validated", "diagnostic")


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def record_path(fold_file: Path) -> Path:
    return fold_file.with_name(fold_file.name + RECORD_SUFFIX)


def _record(fold_file: Path) -> dict | None:
    try:
        rec = json.loads(record_path(fold_file).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return rec if isinstance(rec, dict) else None


def is_verified(fold_file: Path) -> bool:
    """True only for a fold file at a validated path whose record says 'validated' and whose
    SHA-256 matches the record. Never raises: a missing, malformed or vanishing file is
    simply not verified."""
    rec = _record(Path(fold_file))
    if rec is None or rec.get("status") != "validated" or rec.get("file") != fold_file.name:
        return False
    try:
        return rec.get("sha256") == sha256(fold_file)
    except OSError:
        return False


_THREAD_LOCKS: dict[str, threading.Lock] = {}
_THREAD_LOCKS_GUARD = threading.Lock()


def _try_os_lock(fd: int) -> bool:
    """Non-blocking exclusive OS lock on the first byte of fd. The operating system releases
    it when the holding process exits, so a killed holder cannot wedge the folder (review
    cycle 2, finding 19). False means held by another process; other errors propagate."""
    if sys.platform == "win32":
        import msvcrt
        try:
            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            return True
        except OSError as ex:
            if ex.errno in (errno.EACCES, errno.EDEADLK):
                return False
            raise
    import fcntl
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except BlockingIOError:
        return False


def _os_unlock(fd: int):
    if sys.platform == "win32":
        import msvcrt
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
    else:
        import fcntl
        fcntl.flock(fd, fcntl.LOCK_UN)


@contextmanager
def _locked(final_dir: Path, timeout_s: float = 120.0):
    """Serialise publication and verified seeding per destination folder: a per-folder
    thread lock inside the process, and an OS byte-range lock on a persistent
    `.foldcache.lock` file across processes. The lock file is never deleted; the OS lock
    dies with its holder. Contention is retried until timeout_s (TimeoutError); a failure
    to open the lock file (for example access denied) is raised at once.

    Process model (review cycle 3, item 24): the lock is not re-entrant (a nested
    acquisition of the same folder times out), and the CLI runners do not fork while
    holding it; a child that inherits the descriptor could otherwise keep a POSIX flock
    alive after its parent exits."""
    final_dir.mkdir(parents=True, exist_ok=True)
    lock = final_dir / ".foldcache.lock"
    key = str(lock.resolve())
    with _THREAD_LOCKS_GUARD:
        tl = _THREAD_LOCKS.setdefault(key, threading.Lock())
    t0 = time.monotonic()
    if not tl.acquire(timeout=timeout_s):
        raise TimeoutError(f"fold-cache lock held too long in this process: {lock}")
    try:
        fd = os.open(lock, os.O_CREAT | os.O_RDWR)
        try:
            # nothing is written before the lock is held: byte-range locks may lie beyond
            # the end of the file (review cycle 3, item 24)
            while not _try_os_lock(fd):
                if time.monotonic() - t0 > timeout_s:
                    raise TimeoutError(f"fold-cache lock held too long: {lock}")
                time.sleep(0.01)
            try:
                yield
            finally:
                _os_unlock(fd)
        finally:
            os.close(fd)
    finally:
        tl.release()


def staging_dir(final_root: Path) -> Path:
    """A new, process-unique staging root under final_root/.staging/."""
    d = Path(final_root) / STAGING / f"{os.getpid()}-{uuid.uuid4().hex[:12]}"
    d.mkdir(parents=True, exist_ok=False)
    return d


def seed_verified(final_dir: Path, stage_dir: Path) -> list[str]:
    """Copy into stage_dir only the verified fold files of final_dir. Returns their names."""
    stage_dir.mkdir(parents=True, exist_ok=True)
    out = []
    if not Path(final_dir).is_dir():
        return out
    with _locked(Path(final_dir)):                 # no publication can interleave
        for f in sorted(Path(final_dir).glob("folds_*.pkl")):
            if f.name.endswith((".unchecked.pkl", ".unverified.pkl")):
                continue
            rec = _record(f)
            if rec is None or not is_verified(f):
                continue
            dst = stage_dir / f.name
            shutil.copyfile(f, dst)
            if sha256(dst) != rec.get("sha256"):           # defensive: copy must match
                dst.unlink()
                continue
            out.append(f.name)
    return out


def seed_checked(src_dirs, stage_dir: Path, check=None) -> list[str]:
    """Copy fold files of src_dirs into stage_dir and keep a copy only if the STAGED bytes
    (the bytes the frozen loader will read; review cycle 2, finding 18) either match the
    source's verification record, or, when the caller supplies `check` for a declared
    legacy cache without records, pass `check(staged_path) -> bool`. Without `check`, a
    file without a valid record is never seeded. Anything that fails, cannot be read or
    raises is removed from the stage."""
    stage_dir.mkdir(parents=True, exist_ok=True)
    out = []
    for d in src_dirs:
        d = Path(d)
        if not d.is_dir():
            continue
        for f in sorted(d.glob("folds_*.pkl")):
            if f.name.endswith((".unchecked.pkl", ".unverified.pkl")) or f.name in out:
                continue
            rec = _record(f)
            dst = stage_dir / f.name
            try:
                shutil.copyfile(f, dst)
                if rec is not None and rec.get("status") == "validated" \
                        and rec.get("file") == f.name:
                    ok = sha256(dst) == rec.get("sha256")
                else:
                    ok = check is not None and bool(check(dst))
            except Exception:  # noqa: BLE001 - any failure means "not checked"
                ok = False
            if ok:
                out.append(f.name)
            elif dst.exists():
                dst.unlink()
    return out


def _atomic_copy(src: Path, dst: Path):
    tmp = dst.with_name(f".{dst.name}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        shutil.copyfile(src, tmp)
        os.replace(tmp, dst)
    finally:
        if tmp.exists():
            tmp.unlink()


def _atomic_write(dst: Path, text: str):
    tmp = dst.with_name(f".{dst.name}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, dst)
    finally:
        if tmp.exists():
            tmp.unlink()


def publish(stage_dir: Path, final_dir: Path, status: str, *, run_id: str = "",
            error: str = "") -> dict:
    """Move the fold files of a finished preparation out of staging.

    validated   -> final_dir/folds_<id>.pkl, then its record (atomic replace each)
    diagnostic  -> final_dir/diagnostic/folds_<id>.unchecked.pkl (never the validated path)

    Publication holds the destination's lock, so concurrent publishers cannot interleave a
    payload with another's record. A failed replace (for example a destination held open
    without delete sharing on Windows) removes its temporary file and raises; the previous
    pair is then either intact or, if only the payload changed, fails its hash check (a
    reader sees it as unverified, never as validated).
    """
    if status not in STATUSES:
        raise ValueError(f"status must be one of {STATUSES}")
    final_dir = Path(final_dir)
    final_dir.mkdir(parents=True, exist_ok=True)
    with _locked(final_dir):
        moved = _publish(Path(stage_dir), final_dir, status, run_id, error)
    return dict(status=status, error=error, files=moved)


def _publish(stage_dir: Path, final_dir: Path, status: str, run_id: str, error: str):
    moved = []
    for f in sorted(stage_dir.glob("folds_*.pkl")):
        digest = sha256(f)
        if status == "validated":
            dst = final_dir / f.name
            if not (is_verified(dst) and sha256(dst) == digest):
                _atomic_copy(f, dst)
                _atomic_write(record_path(dst), json.dumps(dict(
                    file=dst.name, status="validated", sha256=digest, run_id=run_id),
                    indent=1))
        else:
            dd = final_dir / DIAGNOSTIC
            dd.mkdir(exist_ok=True)
            dst = dd / (f.name[:-len(".pkl")] + ".unchecked.pkl")
            _atomic_copy(f, dst)
            _atomic_write(dd / (dst.name + ".json"), json.dumps(dict(
                file=dst.name, status="diagnostic", sha256=digest, run_id=run_id,
                error=error), indent=1))
        moved.append(dict(file=f.name, status=status, sha256=digest, dest=str(dst)))
    return moved


def discard(stage_dir: Path):
    """Remove a staging directory (only paths inside a .staging folder are accepted)."""
    stage_dir = Path(stage_dir)
    if stage_dir.parent.name != STAGING:
        raise ValueError("refusing to remove a directory outside a staging namespace")
    shutil.rmtree(stage_dir, ignore_errors=True)


def audit(root: Path) -> list[dict]:
    """Every fold file under root, classified by namespace and record."""
    rows = []
    for f in sorted(Path(root).rglob("folds_*.pkl")):
        rel = f.relative_to(root).as_posix()
        if STAGING in f.parts:
            ns = "staging"
        elif f.name.endswith((".unchecked.pkl", ".unverified.pkl")):
            ns = "quarantined"
        else:
            ns = "validated_path"
        rows.append(dict(path=rel, namespace=ns,
                         verification_record=record_path(f).is_file(),
                         verified=is_verified(f) if ns == "validated_path" else False))
    return rows
