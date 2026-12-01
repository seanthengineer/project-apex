"""Copy reviewed M08 result tables from the git-ignored scratch area into the tracked chapter,
with a manifest (SHA-256, source, rows) and a check that nothing but derived tables is copied.

Run:  python scripts/m08_publish_results.py   ->  docs/research/m08/results/ + MANIFEST.json
"""

from __future__ import annotations

import json
import shutil

import pandas as pd
from m08_common import GEN, ROOT, environment, file_sha256, git_state

DEST = ROOT / "docs" / "research" / "m08" / "results"
COPY = {
    "position/synthetic_detection.csv": GEN / "reference" / "detect.csv",
    "position/synthetic_impact.csv": GEN / "reference" / "impact.csv",
    "position/real_references.csv": GEN / "reference" / "real.csv",
    "position/hockenheim_influence.csv": GEN / "reference" / "influence.csv",
    "position/m07_with_and_without_screen.csv": GEN / "m07_compare_status.csv",
    "position/m07_corner_deltas.csv": GEN / "m07_compare_corner_deltas.csv",
    "r0/pathways.csv": GEN / "r0_summary" / "pathways.csv",
    "r0/absorption_pooled.csv": GEN / "r0_summary" / "absorption_pooled.csv",
    "r0/absorption_by_session.csv": GEN / "r0_summary" / "absorption_by_session.csv",
    "r0/verdicts.csv": GEN / "r0_summary" / "verdicts.csv",
    "r0/scoring_contamination.csv": GEN / "r0_summary" / "scoring_contamination.csv",
    "r0/s2only_transitions.csv": GEN / "r0_summary" / "s2only_transitions.csv",
    "prospective/gates.csv": GEN / "prospective_summary" / "gates.csv",
    "prospective/session_table.csv": GEN / "prospective_summary" / "session_table.csv",
    "prospective/circuit_table.csv": GEN / "prospective_summary" / "circuit_table.csv",
    "prospective/circuit_table_common_success.csv":
        GEN / "prospective_summary" / "circuit_table_common_success.csv",
    "prospective/retention.csv": GEN / "prospective_summary" / "retention.csv",
    "prospective/target_lap_faults.csv": GEN / "prospective_summary" / "target_lap_faults.csv",
    "prospective/summary.json": GEN / "prospective_summary" / "summary.json",
}
IN_PLACE = ("position/survey_by_session.csv",)
PER_SESSION = ("screened_folds.csv", "fold_checks.json", "gates.json", "m08_manifest.json")
FORBIDDEN = (".pkl", ".npz", ".sqlite", ".ff1pkl")


def main():
    files = {}
    for dst, src in COPY.items():
        if not src.exists():
            print(f"missing (not published): {src}")
            continue
        files[dst] = src
    for d in sorted((GEN / "prospective").glob("*_Q")):
        for name in PER_SESSION:
            if (d / name).exists():
                files[f"prospective/sessions/{d.name}/{name}"] = d / name
    manifest = dict(git=git_state(), environment=environment(), files={})
    for dst, src in files.items():
        assert not dst.endswith(FORBIDDEN), dst
        out = DEST / dst
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, out)
        rec = dict(source=src.relative_to(ROOT).as_posix(), sha256=file_sha256(out),
                   bytes=out.stat().st_size)
        if out.suffix == ".csv":
            rec["rows"] = int(len(pd.read_csv(out)))
        manifest["files"][dst] = rec
    # tables committed earlier (with the protocol freeze) are hashed in place, never rewritten
    for dst in IN_PLACE:
        out = DEST / dst
        rec = dict(source="committed with the protocol freeze (0b4baab)",
                   sha256=file_sha256(out), bytes=out.stat().st_size)
        if out.suffix == ".csv":
            rec["rows"] = int(len(pd.read_csv(out)))
        manifest["files"][dst] = rec
    (DEST / "MANIFEST.json").write_text(json.dumps(manifest, indent=1))
    print(f"published {len(files)} files to {DEST.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
