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


# every amendment record must also cover the measurement and hypothesis implementation
# (amendment M09-A1, A1.6); the panel record must cover the ledger copy and its runner (M09.5B)
IMPLEMENTATION = tuple(f"src/apex/corner_analysis/{m}.py" for m in
                       ("session", "phases", "cohort", "downstream", "pipeline", "hypotheses"))
PANEL_RECORD = "panel.sha256"
PANEL_FILES = ("docs/research/m09/dataset-ledger.freeze.md", "scripts/m09_panel.py")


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
    need = FILES + (IMPLEMENTATION if record.name != ORIGINAL else ())
    bad = [f"{p}: not in {record.name}" for p in need if p not in want]
    return bad + check(record)


def verify_panel(record_dir: Path | None = None) -> list[str]:
    """Mismatches of the panel record(s); a missing panel.sha256 or a missing required path
    is itself a mismatch."""
    d = record_dir or RECORD_DIR
    main = d / PANEL_RECORD
    if not main.exists():
        return [f"{PANEL_RECORD}: missing"]
    bad = [f"{p}: not in {PANEL_RECORD}" for p in PANEL_FILES if p not in parse(main)]
    for rec in sorted(d.glob("panel*.sha256")):
        bad += check(rec)
    return bad


def check(record: Path) -> list[str]:
    """Mismatches of every file listed in any freeze record (e.g. panel.sha256)."""
    bad = []
    for p, h in parse(record).items():
        f = ROOT / p
        if not f.exists():
            bad.append(f"{p}: missing")
        elif digest(f) != h:
            bad.append(f"{p}: hash differs from {record.name}")
    return bad


def write(name: str, note: str, extra: tuple[str, ...] = ()) -> Path:
    """Write a protocol record (protocol.sha256, protocol-A<n>.sha256: the frozen protocol
    files plus `extra` implementing files) or a panel record (panel.sha256: `extra` only)."""
    if re.fullmatch(r"protocol(-A\d+)?\.sha256", name):
        files = tuple(dict.fromkeys(FILES + tuple(extra)))
    elif re.fullmatch(r"panel(-A\d+)?\.sha256", name):
        if not extra:
            raise ValueError("a panel record needs its files")
        files = tuple(extra)
    else:
        raise ValueError("record name must be protocol[-A<n>].sha256 or panel[-A<n>].sha256")
    out = RECORD_DIR / name
    if out.exists():
        raise FileExistsError(f"{out} exists; freeze records are never overwritten")
    stamp = datetime.now(UTC).strftime("%Y-%m-%dT%H:%MZ")
    lines = [f"# M09 freeze record {name}, written {stamp}.", f"# {note}",
             "# SHA-256 of each file with CRLF normalised to LF "
             "(scripts/m09_protocol_freeze.py)."]
    lines += [f"{digest(ROOT / p)}  {p}" for p in files]
    out.write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="M09 protocol freeze record")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--write", nargs=2, metavar=("NAME", "NOTE"))
    ap.add_argument("--extra", nargs="*", default=[])
    a = ap.parse_args(argv)
    if a.write:
        print(f"wrote {write(*a.write, extra=tuple(a.extra))}")
    pbad = verify_panel()
    for b in pbad:
        print(b)
    print("panel record: " + ("OK" if not pbad else "MISMATCH"))
    bad = verify()
    for b in bad:
        print(b)
    rs = records()
    print(f"freeze record ({rs[-1].name if rs else 'none'}): " + ("OK" if not bad
                                                                  else "MISMATCH"))
    return 1 if bad or pbad else 0


if __name__ == "__main__":
    sys.exit(main())
