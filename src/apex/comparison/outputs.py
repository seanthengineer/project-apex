"""Machine-readable outputs, manifest and report files of one M07 run.

Layout (git-ignored scratch, outputs/generated/m07/<year>/<event-slug>/):
  session.json                request, status, reasons, provenance, segment windows, sigma_eps
  battles.csv                 every M03 battle of the session (not only the requested ones)
  selected_laps.csv           the deciding laps with their lap evidence (M03 format)
  lap_validity_audit.csv      every provider lap: segment, validity, conflicts
  race_control_deletions.csv  matched race-control deletions
  lap_cleaning.csv            removed unreliable samples per lap (default mode)
  calibration_eligibility.csv alignment eligibility of every lap
  heldout_timing_errors.csv   leave-one-team-out errors behind sigma_eps (if run)
  report.md                   human-readable session report
  manifest.json               versions, git state, input cache hashes, output hashes
  <battle>/                   battle.json, report.md, one CSV per table, figures/*.png
All tables are plain CSV/JSON; nothing needs unpickling.
"""

from __future__ import annotations

import hashlib
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from apex.qualifying.battles import battles_frame

ROOT = Path(__file__).resolve().parents[3]


def _json_default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.isoformat()
    if isinstance(o, Path):
        return str(o)
    return str(o)


def dump_json(obj, path: Path):
    path.write_text(json.dumps(obj, indent=2, default=_json_default, allow_nan=False,
                               sort_keys=False) if _finite(obj) else
                    json.dumps(_clean(obj), indent=2, default=_json_default),
                    encoding="utf-8")


def _finite(obj) -> bool:
    try:
        json.dumps(obj, default=_json_default, allow_nan=False)
        return True
    except ValueError:
        return False


def _clean(obj):
    if isinstance(obj, dict):
        return {k: _clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_clean(v) for v in obj]
    if isinstance(obj, float) and not np.isfinite(obj):
        return None
    return obj


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git_state() -> dict:
    def run(*args):
        try:
            return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True,
                                  timeout=20).stdout.strip()
        except Exception:  # noqa: BLE001
            return None
    status = run("status", "--porcelain")
    return {"commit": run("rev-parse", "HEAD"), "branch": run("rev-parse", "--abbrev-ref",
                                                               "HEAD"),
            "dirty": bool(status) if status is not None else None}


def versions() -> dict:
    import matplotlib

    out = {"python": sys.version.split()[0], "platform": platform.platform(),
           "numpy": np.__version__, "pandas": pd.__version__,
           "matplotlib": matplotlib.__version__}
    try:
        import fastf1
        out["fastf1"] = fastf1.__version__
    except Exception:  # noqa: BLE001
        out["fastf1"] = None
    return out


def cache_inputs(cache_dir: Path, year: int, event: str) -> list[dict]:
    """Files of the session's FastF1 cache folder with size and SHA-256 (inputs record)."""
    base = Path(cache_dir) / str(year)
    if not base.exists():
        return []
    key = event.replace(" ", "_")
    rows = []
    for d in sorted(base.iterdir()):
        if d.is_dir() and d.name.endswith(key):
            for f in sorted(d.rglob("*")):
                if f.is_file():
                    rows.append({"path": str(f.relative_to(cache_dir)).replace("\\", "/"),
                                 "bytes": f.stat().st_size, "sha256": sha256(f)})
    return rows


def write_rejection(result):
    """session.json, report.md and manifest.json for a session rejected before analysis."""
    from apex.comparison.report import session_report

    out = Path(result.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    dump_json(result.to_dict(), out / "session.json")
    (out / "report.md").write_text(session_report(result, None), encoding="utf-8")
    files = sorted(p for p in out.rglob("*") if p.is_file() and p.name != "manifest.json")
    dump_json({"generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "tool": "apex.comparison (M07 qualifying comparison backend)",
               "request": result.to_dict()["request"], "status": result.status,
               "git": git_state(), "versions": versions(),
               "outputs": [{"path": str(p.relative_to(out)).replace("\\", "/"),
                            "bytes": p.stat().st_size, "sha256": sha256(p)} for p in files]},
              out / "manifest.json")


def write_outputs(result, disc, store, heldout, *, battle_laps: pd.DataFrame):
    from apex.comparison.report import battle_report, session_report

    out = Path(result.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    battles_frame(disc.analysis).to_csv(out / "battles.csv", index=False)
    battle_laps.to_csv(out / "selected_laps.csv", index=False)
    cols = [c for c in ["driver", "driver_number", "segment", "lap_number", "lap_time_ms",
                        "valid", "rc_deleted", "rc_reason", "provider_deleted",
                        "validity_conflict", "validity_note", "is_accurate", "track_status",
                        "track_status_decoded", "pit_in", "pit_out", "compound", "tyre_life",
                        "provider_segment"] if c in disc.audit.columns]
    disc.audit[cols].to_csv(out / "lap_validity_audit.csv", index=False)
    disc.deletions.to_csv(out / "race_control_deletions.csv", index=False)
    if len(disc.crosscheck):
        disc.crosscheck.to_csv(out / "classification_crosscheck.csv", index=False)
    if disc.fia is not None:
        # the full field table holds FIA values for every driver: scratch output only, never
        # in the published snapshot (data/reference/fia/README.md). The summary keeps the
        # counts and the disagreeing fields alone.
        disc.fia.fields.to_csv(out / "fia_verification.csv", index=False)
        bad = disc.fia.fields[disc.fia.fields.outcome.isin(["disagree", "note", "unavailable"])]
        (out / "fia_verification_summary.json").write_text(json.dumps(
            {"status": disc.fia.status, **disc.fia.summary,
             "non_agreeing_fields": bad.to_dict("records")}, indent=2, default=str),
            encoding="utf-8")
    if store is not None:
        if len(store.cleaning):
            store.cleaning.to_csv(out / "lap_cleaning.csv", index=False)
        store.eligibility.to_csv(out / "calibration_eligibility.csv", index=False)
    if heldout is not None:
        heldout.to_csv(out / "heldout_timing_errors.csv", index=False)
    for b in result.battles:
        bdir = out / b.battle
        bdir.mkdir(exist_ok=True)
        for name, df in b.tables.items():
            df.to_csv(bdir / f"{name}.csv", index=False)
        dump_json(b.to_dict(), bdir / "battle.json")
        (bdir / "report.md").write_text(battle_report(result, b), encoding="utf-8")
    dump_json(result.to_dict(), out / "session.json")
    (out / "report.md").write_text(session_report(result, disc), encoding="utf-8")
    req = result.request
    cache_dir = Path(req.cache_dir) if req.cache_dir else ROOT / "data" / "cache"
    files = sorted(p for p in out.rglob("*") if p.is_file() and p.name != "manifest.json")
    manifest = {
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "tool": "apex.comparison (M07 qualifying comparison backend)",
        "command": ("python -m apex.comparison --year {} --event \"{}\" --battle {}{}{}".format(
            req.year, result.session.get("event", req.event), req.battle,
            "" if req.offline else " --online", " --legacy-m04" if req.legacy_m04 else "")
            + (" --timing-check" if req.timing_check else "")
            + (" --position-screen" if req.position_screen else "")),
        "request": result.to_dict()["request"], "status": result.status,
        "git": git_state(), "versions": versions(),
        "inputs": {"fastf1_cache": cache_inputs(cache_dir, req.year,
                                                result.session.get("event", str(req.event))),
                   "fia_reference": result.session.get("fia_note")},
        "outputs": [{"path": str(p.relative_to(out)).replace("\\", "/"),
                     "bytes": p.stat().st_size, "sha256": sha256(p)} for p in files],
    }
    dump_json(manifest, out / "manifest.json")
