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

import hashlib
import json
import os
import shutil
import uuid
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


def is_verified(fold_file: Path) -> bool:
    """True only for a fold file at a validated path whose record says 'validated' and whose
    SHA-256 matches the record."""
    rp = record_path(fold_file)
    if not (fold_file.is_file() and rp.is_file()):
        return False
    try:
        rec = json.loads(rp.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return rec.get("status") == "validated" and rec.get("sha256") == sha256(fold_file) \
        and rec.get("file") == fold_file.name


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
    for f in sorted(Path(final_dir).glob("folds_*.pkl")):
        if f.name.endswith(".unchecked.pkl") or f.name.endswith(".unverified.pkl"):
            continue
        if is_verified(f):
            shutil.copyfile(f, stage_dir / f.name)
            if not is_verified(f) or sha256(stage_dir / f.name) != \
                    json.loads(record_path(f).read_text(encoding="utf-8"))["sha256"]:
                (stage_dir / f.name).unlink()              # changed while copying
                continue
            out.append(f.name)
    return out


def _atomic_copy(src: Path, dst: Path):
    tmp = dst.with_name(f".{dst.name}.{uuid.uuid4().hex[:8]}.tmp")
    shutil.copyfile(src, tmp)
    os.replace(tmp, dst)


def _atomic_write(dst: Path, text: str):
    tmp = dst.with_name(f".{dst.name}.{uuid.uuid4().hex[:8]}.tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, dst)


def publish(stage_dir: Path, final_dir: Path, status: str, *, run_id: str = "",
            error: str = "") -> dict:
    """Move the fold files of a finished preparation out of staging.

    validated   -> final_dir/folds_<id>.pkl, then its record (atomic replace each)
    diagnostic  -> final_dir/diagnostic/folds_<id>.unchecked.pkl (never the validated path)
    """
    if status not in STATUSES:
        raise ValueError(f"status must be one of {STATUSES}")
    final_dir = Path(final_dir)
    final_dir.mkdir(parents=True, exist_ok=True)
    moved = []
    for f in sorted(Path(stage_dir).glob("folds_*.pkl")):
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
    return dict(status=status, files=moved)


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
