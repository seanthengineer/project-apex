"""Validated atomic file records and input fingerprints for the private data store."""
import hashlib
import json
import os
import zlib
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import RLock
from time import time_ns

from pydantic import ValidationError

# .2 (16 Dec 2026): the reference length rule on every tier, the merged-telemetry reference
# profile by C, and withheld sample-timed quantities. Every revision derives from METHOD, so
# comparisons, references and intermediates of .1 fail the revision check and are rebuilt.
METHOD = "trackside-v1-m07-m09.2"
# Access and presentation policy. It is part of every key that holds a decision (session
# details, the current session summary, comparison ids), so records written under an earlier
# policy, such as a rejected or restricted session, are never reused. It is deliberately NOT
# part of METHOD: the session fingerprint, reference-inputs and lap-tracks keys derive from
# METHOD and the input files, so the expensive registration intermediates stay valid.
POLICY = "exploratory-2"
COMPARISON_POLICY = "spatial-3"  # Before this, transient failures could be cached as final.
# Recent same-size writes can share a filesystem timestamp, particularly on Windows.
_FINGERPRINT_STAMP_SETTLE_NS = 1_000_000_000


def _stat_stamp(info: os.stat_result):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def digest(value) -> str:
    data = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(data.encode()).hexdigest()


def stable_id(prefix, value) -> str:
    return f"{prefix}-{digest(value)[:32]}"


def policy_key(key: str) -> str:
    """Key for a record that stores a decision made under the current access policy."""
    return f"{POLICY}:{key}"


def comparison_id(revision, session_id, selection) -> str:
    """Comparison identity: input revision, session, selection and the access policy."""
    return stable_id("cmp", [POLICY, COMPARISON_POLICY, revision, session_id,
                             selection.model_dump(mode="json")])


class Store:
    def __init__(self, root: Path):
        self.root = root
        self._lock = RLock()
        self._fingerprints = {}
        self._archive_hashes = {}

    def matches_archive(self, files):
        """Validate the gzip members behind a manifest before reusing derived products."""
        from .tracinginsights import read_body

        try:
            for path, expected in files:
                stamp = _stat_stamp(path.stat())
                if self._archive_hashes.get(path) == (stamp, expected):
                    continue
                if (hashlib.sha256(read_body(path)).hexdigest() != expected
                        or _stat_stamp(path.stat()) != stamp):
                    return False
                self._archive_hashes[path] = (stamp, expected)
        except (OSError, ValueError, TypeError, EOFError, AttributeError, zlib.error):
            return False
        return True

    def _path(self, namespace: str, key: str) -> Path:
        return self.root / namespace / f"{digest(key)}.json"

    def write(self, namespace: str, key: str, payload):
        path = self._path(namespace, key)
        path.parent.mkdir(parents=True, exist_ok=True)
        if hasattr(payload, "model_dump"):
            data = payload.model_dump(mode="json")
        else:
            # JSON object keys become strings on the wire. Hash that same shape so
            # an integer-keyed scientific table validates after being read back.
            data = json.loads(json.dumps(payload, allow_nan=False))
        with self._lock:
            tmp = None
            try:
                with NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False) as file:
                    tmp = Path(file.name)
                    file.write(json.dumps({"checksum": digest(data), "payload": data},
                                          separators=(",", ":"), allow_nan=False).encode())
                    file.flush()
                    os.fsync(file.fileno())
                tmp.replace(path)
            finally:
                if tmp is not None:
                    tmp.unlink(missing_ok=True)

    def read(self, namespace, key, schema=None):
        try:
            record = json.loads(self._path(namespace, key).read_bytes())
            data = record["payload"]
            if digest(data) != record["checksum"]:
                return None
            return data if schema is None else schema.model_validate(data)
        except (OSError, KeyError, TypeError, ValueError, ValidationError):
            return None

    def fingerprint(self, files: list[Path], basis: str) -> str:
        """Hash file bytes, reusing hashes when a stable filesystem identity is unchanged."""
        identities = []
        with self._lock:
            for path in sorted(files):
                try:
                    before = path.stat()
                    stamp = _stat_stamp(before)
                    previous = self._fingerprints.get(path)
                    settled = time_ns() - before.st_mtime_ns > _FINGERPRINT_STAMP_SETTLE_NS
                    if settled and previous and previous[0] == stamp:
                        identities.append((path.name, previous[1]))
                        continue
                    with path.open("rb") as stream:
                        fingerprint = hashlib.file_digest(stream, "sha256").hexdigest()
                    after = path.stat()
                    if _stat_stamp(after) != stamp:
                        raise OSError("Session cache was modified during validation.")
                except FileNotFoundError:
                    identities.append((path.name, None))
                    continue
                if settled:
                    self._fingerprints[path] = (stamp, fingerprint)
                else:
                    self._fingerprints.pop(path, None)
                identities.append((path.name, fingerprint))
        return digest([METHOD, basis, identities])
