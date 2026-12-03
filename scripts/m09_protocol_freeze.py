"""Freeze record of the M09 protocol (docs/research/m09/protocol.md, section H).

    python scripts/m09_protocol_freeze.py --verify            check the latest record
    python scripts/m09_protocol_freeze.py --write NAME NOTE   write NAME (e.g. protocol-A1.sha256)

Hash: SHA-256 of each file's bytes with CRLF normalised to LF, so a Windows working copy
(core.autocrlf) and a Linux checkout give the same digest. Records are never overwritten;
an amendment adds protocol-A<n>.sha256 and the latest record is the one verified.
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECORD_DIR = ROOT / "docs" / "research" / "m09"
ORIGINAL = "protocol.sha256"
FILES = (
    "docs/research/m09/protocol.md",
    "src/apex/corner_analysis/contracts.py",
    "src/apex/corner_analysis/evidence_gate.py",
    "src/apex/evidence/measurement.py",
    "src/apex/evidence/authorize.py",
    "src/apex/evidence/model.py",
)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def records() -> list[Path]:
    """The original record, then amendment records in amendment order."""
    out = [RECORD_DIR / ORIGINAL] if (RECORD_DIR / ORIGINAL).exists() else []
    amend = []
    for p in RECORD_DIR.glob("protocol-A*.sha256"):
        m = re.fullmatch(r"protocol-A(\d+)\.sha256", p.name)
        if m:
            amend.append((int(m.group(1)), p))
    return out + [p for _, p in sorted(amend)]


def parse(record: Path) -> dict[str, str]:
    out = {}
    for line in record.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        h, path = line.split(maxsplit=1)
        out[path.strip()] = h
    return out


def verify(record: Path | None = None) -> list[str]:
    """Mismatches against `record` (default: the latest); empty when everything matches."""
    rs = records()
    if record is None:
        if not rs:
            return ["no freeze record"]
        record = rs[-1]
    want = parse(record)
    bad = [f"{p}: not in {record.name}" for p in FILES if p not in want]
    for p, h in want.items():
        f = ROOT / p
        if not f.exists():
            bad.append(f"{p}: missing")
        elif digest(f) != h:
            bad.append(f"{p}: hash differs from {record.name}")
    return bad


def write(name: str, note: str) -> Path:
    if not re.fullmatch(r"protocol(-A\d+)?\.sha256", name):
        raise ValueError("record name must be protocol.sha256 or protocol-A<n>.sha256")
    out = RECORD_DIR / name
    if out.exists():
        raise FileExistsError(f"{out} exists; freeze records are never overwritten")
    stamp = datetime.now(UTC).strftime("%Y-%m-%dT%H:%MZ")
    lines = [f"# M09 protocol freeze record {name}, written {stamp}.", f"# {note}",
             "# SHA-256 of each file with CRLF normalised to LF "
             "(scripts/m09_protocol_freeze.py)."]
    lines += [f"{digest(ROOT / p)}  {p}" for p in FILES]
    out.write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="M09 protocol freeze record")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--write", nargs=2, metavar=("NAME", "NOTE"))
    a = ap.parse_args(argv)
    if a.write:
        print(f"wrote {write(*a.write)}")
    bad = verify()
    for b in bad:
        print(b)
    print("freeze record: " + ("OK" if not bad else "MISMATCH"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
