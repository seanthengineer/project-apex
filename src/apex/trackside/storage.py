"""Validated atomic file records and input fingerprints for the private data store."""
import hashlib
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import RLock
from time import time_ns

from pydantic import ValidationError

METHOD = "trackside-v1-m07-m09.1"
# Recent same-size writes can share a filesystem timestamp, particularly on Windows.
_FINGERPRINT_STAMP_SETTLE_NS = 1_000_000_000


def _stat_stamp(info: os.stat_result):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def digest(value) -> str:
    data = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(data.encode()).hexdigest()


def stable_id(prefix, value) -> str:
    return f"{prefix}-{digest(value)[:32]}"


class Store:
    def __init__(self, root: Path):
        self.root = root
        self._lock = RLock()
        self._fingerprints = {}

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
