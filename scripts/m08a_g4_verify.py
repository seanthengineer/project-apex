"""M08A supplementary verification of M08 gate G4 (M07 default path unchanged).

The frozen G4 criterion ("position_screen=False leaves records byte-identical") keeps its
original verdict. This script separates four properties that the literal criterion merges:

  1. scientific payload identity  every output file byte-identical, except the run-record
     files, which must be identical after removing the declared execution metadata
     (session.json: session.runtime_s; manifest.json: generated_utc, git, and the hashes of
     files that themselves carry execution metadata)
  2. serialized schema            identical CSV headers and JSON key structure
  3. provenance correctness       the manifest names the producing commit, a clean tree, the
     runtime versions, and the exact bytes and SHA-256 of every output and input file
  4. repeat reproducibility       two executions of the same commit agree on the payload

Runs (python -m apex.comparison --no-figures, default path, offline, same cache):
  base   M07 published head a20fe46 (worktree)   head1, head2   M08 head d180815 (worktree)
The comparison also checks the payload against the published M07 run snapshot of Suzuka 2025
(docs/research/m07/runs/suzuka-2025/SNAPSHOT.json).

Run:  python scripts/m08a_g4_verify.py   (writes docs/research/m08a/results/g4/)
"""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
G4 = ROOT / "outputs" / "generated" / "m08a" / "g4"
OUT = ROOT / "docs" / "research" / "m08a" / "results" / "g4"
CACHE = ROOT / "data" / "cache"
SESSIONS = ("2019/german-grand-prix", "2025/japanese-grand-prix")
COMMITS = {"base": "a20fe46", "head1": "d180815", "head2": "d180815"}
META_FILES = ("session.json", "manifest.json")
SESSION_META = (("session", "runtime_s"),)
MANIFEST_META = ("generated_utc",)          # git.commit is removed separately; branch and
                                            # dirty must agree (review cycle 1, finding 4)


def runtime_versions() -> dict:
    """Library versions of the environment that produced the runs (same .venv)."""
    import fastf1
    import matplotlib
    import numpy
    import pandas
    return dict(numpy=numpy.__version__, pandas=pandas.__version__,
                matplotlib=matplotlib.__version__, fastf1=fastf1.__version__)


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def files(run: str, s: str) -> dict[str, Path]:
    base = G4 / run / s
    return {p.relative_to(base).as_posix(): p for p in sorted(base.rglob("*")) if p.is_file()}


def strip_session(d: dict) -> dict:
    d = json.loads(json.dumps(d))
    for a, b in SESSION_META:
        d.get(a, {}).pop(b, None)
    return d


def strip_manifest(d: dict) -> dict:
    d = json.loads(json.dumps(d))
    for k in MANIFEST_META:
        d.pop(k, None)
    d.get("git", {}).pop("commit", None)
    d["outputs"] = [{k: v for k, v in o.items() if not (o["path"] in META_FILES
                                                        and k in ("sha256", "bytes"))}
                    for o in d.get("outputs", [])]
    return d


def keys(o, p=""):
    if isinstance(o, dict):
        out = {p + "{}"}
        for k, v in o.items():
            out |= keys(v, f"{p}.{k}")
        return out
    if isinstance(o, list):
        out = {p + "[]"}
        for v in o:
            out |= keys(v, p + "[]")
        return out
    return {f"{p}:{type(o).__name__}"}


def payload(run_a: str, run_b: str, s: str) -> dict:
    A, B = files(run_a, s), files(run_b, s)
    names = sorted(set(A) | set(B))
    byte_same, meta_only, differ, missing = [], [], [], []
    for n in names:
        if n not in A or n not in B:
            missing.append(n)
            continue
        if A[n].read_bytes() == B[n].read_bytes():
            byte_same.append(n)
            continue
        if n.endswith("session.json") or n.endswith("manifest.json"):
            fa, fb = json.loads(A[n].read_text()), json.loads(B[n].read_text())
            f = strip_session if n.endswith("session.json") else strip_manifest
            if f(fa) == f(fb):
                meta_only.append(n)
                continue
        differ.append(n)
    return dict(files=len(names), byte_identical=len(byte_same),
                metadata_only=meta_only, payload_differs=differ, missing=missing,
                payload_identical=not differ and not missing)


def schema(run_a: str, run_b: str, s: str) -> dict:
    A, B = files(run_a, s), files(run_b, s)
    bad = []
    for n in sorted(set(A) & set(B)):
        if n.endswith(".csv"):
            with open(A[n], newline="", encoding="utf-8") as fa, \
                    open(B[n], newline="", encoding="utf-8") as fb:
                ha, hb = next(csv.reader(fa), []), next(csv.reader(fb), [])
            if ha != hb:
                bad.append(n)
        elif n.endswith(".json"):
            if keys(json.loads(A[n].read_text())) != keys(json.loads(B[n].read_text())):
                bad.append(n)
    return dict(schema_compatible=not bad and set(A) == set(B), schema_differs=bad)


def provenance(run: str, s: str) -> dict:
    base = G4 / run / s
    m = json.loads((base / "manifest.json").read_text())
    problems = []
    if not m["git"]["commit"].startswith(COMMITS[run]):
        problems.append(f"commit {m['git']['commit'][:7]} != {COMMITS[run]}")
    if m["git"].get("dirty") is not False:
        problems.append(f"tree not recorded clean (dirty={m['git'].get('dirty')!r})")
    env = runtime_versions()
    for k, v in env.items():
        if m.get("versions", {}).get(k) != v:
            problems.append(f"version {k}: manifest {m.get('versions', {}).get(k)!r}, "
                            f"environment {v!r}")
    if not m["inputs"].get("fastf1_cache"):
        problems.append("no FastF1 input recorded")
    for o in m["outputs"]:
        p = base / o["path"]
        if o["path"] == "manifest.json":
            continue
        if not p.exists():
            problems.append(f"missing output {o['path']}")
        elif p.stat().st_size != o["bytes"] or sha(p) != o["sha256"]:
            problems.append(f"hash or size mismatch {o['path']}")
    listed = {o["path"] for o in m["outputs"]} | {"manifest.json"}
    unlisted = sorted(set(files(run, s)) - listed)
    if unlisted:
        problems.append(f"outputs not in manifest: {unlisted}")
    for i in m["inputs"]["fastf1_cache"]:
        p = CACHE / i["path"]
        if not p.exists() or p.stat().st_size != i["bytes"] or sha(p) != i["sha256"]:
            problems.append(f"input mismatch {i['path']}")
    return dict(provenance_correct=not problems, provenance_problems=problems,
                commit=m["git"]["commit"][:12], dirty=m["git"].get("dirty"),
                outputs_listed=len(m["outputs"]), inputs_checked=len(m["inputs"]["fastf1_cache"]))


def published_snapshot(run: str) -> dict:
    snap = json.loads((ROOT / "docs/research/m07/runs/suzuka-2025/SNAPSHOT.json").read_text())
    F = files(run, "2025/japanese-grand-prix")
    same, differ, absent = [], [], []
    for f in snap["files"]:
        n = f["path"]
        if n not in F:
            absent.append(n)
        elif sha(F[n]) == f["sha256"]:
            same.append(n)
        else:
            differ.append(n)
    return dict(snapshot_files=len(snap["files"]), snapshot_identical=len(same),
                snapshot_differs=differ, snapshot_absent=absent)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    rows, summary = [], {}
    for s in SESSIONS:
        for a, b, what in (("base", "head1", "M07 published head vs M08 head"),
                           ("head1", "head2", "repeat execution, same commit")):
            r = dict(session=s, run_a=a, run_b=b, comparison=what, **payload(a, b, s),
                     **schema(a, b, s))
            rows.append(r)
        for run in COMMITS:
            summary[f"{s}|{run}"] = provenance(run, s)
    for run in COMMITS:
        summary[f"snapshot|{run}"] = published_snapshot(run)
    literal = all(r["byte_identical"] == r["files"] for r in rows)
    summary["literal_byte_identity_all_files"] = literal
    summary["payload_identity_all"] = all(r["payload_identical"] for r in rows)
    summary["schema_compatible_all"] = all(r["schema_compatible"] for r in rows)
    summary["provenance_correct_all"] = all(v["provenance_correct"] for k, v in summary.items()
                                            if isinstance(v, dict) and "provenance_correct" in v)
    with open(OUT / "comparisons.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        for r in rows:
            w.writerow({k: (";".join(v) if isinstance(v, list) else v) for k, v in r.items()})
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    for r in rows:
        print(f"{r['session']:26s} {r['run_a']:5s} vs {r['run_b']:5s}: {r['byte_identical']}/"
              f"{r['files']} byte-identical; metadata-only {len(r['metadata_only'])}; payload "
              f"identical {r['payload_identical']}; schema {r['schema_compatible']}")
    for k, v in summary.items():
        if isinstance(v, dict):
            print(k, {x: y for x, y in v.items() if x not in ("snapshot_differs",)})
    print("literal G4 byte identity:", literal, "| payload:", summary["payload_identity_all"],
          "| schema:", summary["schema_compatible_all"], "| provenance:",
          summary["provenance_correct_all"])
    return 0 if summary["payload_identity_all"] and summary["schema_compatible_all"] \
        and summary["provenance_correct_all"] else 1


if __name__ == "__main__":
    sys.exit(main())
