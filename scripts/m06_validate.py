"""M06 Stage 5 runner: score ONE reserved validation session with the frozen M06 pipeline.

Refuses to run unless (1) docs/research/m06/validation-release.md exists and records
"RELEASE: GRANTED", and (2) F2 and F2.1 match their frozen SHA-256 files. The frozen scoring
script (scripts/m06_session.py, hash in F2 section 8) is executed unchanged; only the access
guard is called with purpose="validation" and the verified release record, so the reserved
session can be requested. Outputs go to outputs/generated/m06/sessions_val/<tag>/.

Run:  python scripts/m06_validate.py <year> "<event>" <Q|SQ> [--online] [--followup]
      (--followup additionally runs the descriptive P2/P3 analyses, F2 section 6)
"""

from __future__ import annotations

import os
import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
M06 = ROOT / "docs" / "research" / "m06"
SESS_VAL = ROOT / "outputs" / "generated" / "m06" / "sessions_val"


def _check_freezes():
    from apex.validation.catalogue import Release, file_sha256

    for doc, sha in (("F2-validation-amendment.md", "F2.sha256"),
                     ("F2.1-leakage-amendment.md", "F2.1.sha256")):
        if not (M06 / sha).exists() or not (M06 / doc).exists():
            raise SystemExit(f"missing frozen file {doc} / {sha}: access refused")
        want = (M06 / sha).read_text().split()[0]
        if file_sha256(M06 / doc) != want:
            raise SystemExit(f"frozen file changed: {doc}")
    rel = M06 / "validation-release.md"
    if not rel.exists() or "RELEASE: GRANTED" not in rel.read_text(encoding="utf-8"):
        raise SystemExit("no granted validation release record: access refused")
    return Release(M06 / "F2-validation-amendment.md", (M06 / "F2.sha256").read_text().split()[0])


def main():
    args = sys.argv[1:]
    year, event, session = args[0], args[1], args[2]
    online, followup = "--online" in args, "--followup" in args
    release = _check_freezes()

    from apex.validation import fastf1_adapter as va

    original = va.load_session_guarded

    def guarded(y, ev, ss, *, purpose, cache_dir, offline, **kw):   # noqa: ARG001
        kw.pop("release", None)
        return original(y, ev, ss, purpose="validation", cache_dir=cache_dir,
                        offline=offline, release=release, **kw)

    va.load_session_guarded = guarded
    os.environ["M06_SESS"] = str(SESS_VAL)
    sys.path.insert(0, str(ROOT / "scripts"))
    argv = [year, event, session, "--perturb", "--check-banded", "10", "--out-root",
            str(SESS_VAL)] + (["--online"] if online else [])
    sys.argv = ["m06_session.py", *argv]
    runpy.run_path(str(ROOT / "scripts" / "m06_session.py"), run_name="__main__")
    if followup:
        for what in ("offsets", "lineonly"):
            sys.argv = ["m06_followup.py", what, year, event, session]
            runpy.run_path(str(ROOT / "scripts" / "m06_followup.py"), run_name="__main__")


if __name__ == "__main__":
    main()
