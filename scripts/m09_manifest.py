"""M09.6 session manifests (protocol G.2), written beside the frozen runner's summary.json.

    python scripts/m09_manifest.py     # after m09_panel.py --stage analyse

The frozen panel runner (scripts/m09_panel.py, panel.sha256) writes summary.json without the
G.2 freeze hash, cache provenance, reference length and calibration laps (review finding V8).
The runner cannot change, so this script reads the same prepared sessions (no acquisition,
no re-analysis) and writes results/sessions/<session>/manifest.json with:
  FastF1 version and cache provenance (acquisition record, git-ignored cache location)
  deciding laps with their official times and the official margin, per battle
  reference length, its check, and the calibration laps (geometry and profile), per battle
  registration methods; analysis code commit (from summary.json); manifest commit
  protocol version and the SHA-256 of every freeze record and of the files it lists
Metadata only: no measurement, eligibility or verdict is read or changed.
"""

from __future__ import annotations

import csv
import json
import pickle
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
GEN = ROOT / "outputs" / "generated" / "m09" / "panel"
M09 = ROOT / "docs" / "research" / "m09"
RES = M09 / "results"
PROTOCOL = "M09 protocol v1.0 (amendments: see protocol_label)"


def _commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
                              text=True, check=True).stdout.strip()
    except Exception:  # noqa: BLE001 - a manifest without a commit is still useful
        return "unknown"


def _dirty(paths) -> list[str]:
    """Implementation files with uncommitted changes when the manifest was written."""
    try:
        out = subprocess.run(["git", "status", "--porcelain", "--", *paths], cwd=ROOT,
                             capture_output=True, text=True, check=True).stdout
    except Exception:  # noqa: BLE001
        return ["unknown"]
    return [ln[3:] for ln in out.splitlines() if ln.strip()]


def implementation() -> dict:
    """SHA-256 of the frozen protocol and implementation files as they are now, the latest
    freeze record they match exactly, and any uncommitted file. The tables are generated from
    these files; a HEAD commit alone does not identify them when the tree is not clean."""
    from m09_protocol_freeze import FILES, IMPLEMENTATION, digest, parse, records
    files = tuple(dict.fromkeys(FILES + IMPLEMENTATION))
    now = {p: digest(ROOT / p) for p in files}
    match = None
    for rec in records():
        listed = parse(rec)
        if all(now.get(p) == h for p, h in listed.items() if p in now) and \
                set(IMPLEMENTATION) <= set(listed):
            match = rec.name
    return dict(sha256=now, matches_freeze_record=match, uncommitted=_dirty(files))


def protocol_label() -> str:
    from m09_protocol_freeze import records
    amend = [r.name.removeprefix("protocol-").removesuffix(".sha256") for r in records()
             if r.name != "protocol.sha256"]
    return "M09 protocol v1.0" + (" + " + ", ".join(f"M09-{a}" for a in amend) if amend else "")


def freeze_records() -> dict:
    """SHA-256 (LF-normalised) of every M09 freeze record and the entries it lists."""
    from m09_protocol_freeze import PANEL_RECORD, digest, parse, records
    out = {}
    for rec in [*records(), M09 / PANEL_RECORD]:
        if rec.exists():
            out[rec.name] = dict(record_sha256=digest(rec), files=parse(rec))
    return out


def _acquisition() -> dict:
    path = RES / "acquisition.csv"
    if not path.exists():
        return {}
    with path.open(newline="", encoding="utf-8") as fh:
        return {r["session"]: r for r in csv.DictReader(fh) if r.get("session")}


def battle_manifest(ps, key: str) -> dict:
    b = ps.battle(key)
    a = b.analysis
    out = dict(battle=key, title=b.title, status=b.status, segment=b.segment,
               reasons=[str(r) for r in (b.reasons or [])],
               deciding_laps={role: {k: d.get(k) for k in
                                     ("driver", "number", "team", "lap_number", "official_ms",
                                      "official_position", "segment_rank", "lap_status")}
                              for role, d in (b.drivers or {}).items()},
               official={k: (b.official or {}).get(k) for k in
                         ("margin_ms", "delta_t_ms", "tie", "definition", "lap_evidence",
                          "sector_times_ms")})
    if a is None:
        return out | dict(reference=None, calibration=None)
    s = b.summary or {}
    cal = a.calibration or {}
    out["reference"] = dict(length_m=s.get("reference_length_m"), n_zones=s.get("n_zones"),
                            check=s.get("reference_check"))
    out["calibration"] = dict(
        summary=s.get("calibration"),
        geometry_laps=[[str(d), int(n)] for d, n in cal.get("geometry", [])],
        profile_laps=[[str(d), int(n)] for d, n in cal.get("profile", [])])
    return out


def session_manifest(sid: str, acq: dict, freeze: dict, commit: str,
                     impl: dict | None = None, label: str = PROTOCOL) -> dict:
    from apex.corners.registration import METHODS
    ps = pickle.loads((GEN / sid / "prepared.pkl").read_bytes())
    summ = json.loads((RES / "sessions" / sid / "summary.json").read_text(encoding="utf-8"))
    info = ps.result.session
    a = acq.get(sid, {})
    return dict(
        session=sid, slot=summ.get("slot"), protocol=label,
        implementation=impl or {},
        tables_generated_utc=summ.get("analysed_utc"),
        fastf1_version=info.get("fastf1"),
        cache=dict(location="data/cache (FastF1 cache, git-ignored; not committed)",
                   acquired_utc=a.get("attempted_utc"), outcome=a.get("outcome"),
                   firewall_role=a.get("role"), laps=a.get("laps"),
                   timed_laps=a.get("timed_laps")),
        event=dict((k, info.get(k)) for k in ("year", "round", "event", "location", "country",
                                              "session", "session_date", "entrants",
                                              "format", "classification_source",
                                              "fia_status", "circuit")),
        clock=info.get("clock"),
        registration_methods=list(METHODS), primary_method="D",
        # HEAD when the frozen runner wrote the tables and when this manifest was written;
        # with uncommitted implementation changes, `implementation` identifies the code
        analysis_head_commit=summ.get("code_commit"), manifest_head_commit=commit,
        freeze_records=freeze,
        battles=[battle_manifest(ps, k) for k in sorted(summ.get("battles", {}))])


def main() -> int:
    st = json.loads((GEN / "state.json").read_text(encoding="utf-8"))
    acq, freeze, commit = _acquisition(), freeze_records(), _commit()
    impl, label = implementation(), protocol_label()
    print("implementation matches", impl["matches_freeze_record"], "; uncommitted:",
          impl["uncommitted"])
    n = 0
    for d in st["slots"].values():
        sid = d.get("session")
        if not sid or not (GEN / sid / "prepared.pkl").exists():
            continue
        m = session_manifest(sid, acq, freeze, commit, impl, label)
        (RES / "sessions" / sid / "manifest.json").write_text(
            json.dumps(m, indent=1, default=str), encoding="utf-8")
        n += 1
        print(sid, [(b["battle"], b["reference"]["length_m"] if b["reference"] else None,
                     len(b["calibration"]["geometry_laps"]) if b["calibration"] else None)
                    for b in m["battles"]])
    print(n, "manifests written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
