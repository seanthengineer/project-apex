"""M08A artifact manifest: SHA-256 and size of every published M08A record file.

Covers docs/research/m08a/ (protocol, ledger, registry, results, figures) and the governance
specification. Refuses regenerable or raw artifacts (.pkl, .npz, .sqlite, .ff1pkl).

Run:  python scripts/m08a_publish_manifest.py   (writes docs/research/m08a/results/MANIFEST.json)
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "docs" / "research" / "m08a"
EXTRA = (ROOT / "engineering" / "evidence-governance.md",)
FORBIDDEN = (".pkl", ".npz", ".sqlite", ".ff1pkl")
OUT = BASE / "results" / "MANIFEST.json"


def main() -> int:
    files = sorted(p for p in BASE.rglob("*") if p.is_file() and p != OUT) + list(EXTRA)
    bad = [str(p) for p in files if p.suffix in FORBIDDEN]
    if bad:
        print("refusing forbidden artifacts:", bad)
        return 1
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
                            text=True).stdout.strip()
    entries = [dict(path=p.relative_to(ROOT).as_posix(), bytes=p.stat().st_size,
                    sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in files]
    OUT.write_text(json.dumps(dict(description="M08A published records", base_commit=commit,
                                   files=entries), indent=1) + "\n", encoding="utf-8")
    print(f"{len(entries)} files -> {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
