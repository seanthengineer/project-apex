"""M07 cross-season verification: run the backend on the panel and on every cached development
session, check per-battle parity, and write one summary table.

Run from the repository root (offline; nothing is downloaded):
    python scripts/m07_verification.py sweep      # every listed session, all battles, figures
    python scripts/m07_verification.py parity     # A, B, C run alone vs the 'all' run
    python scripts/m07_verification.py summary    # collect session.json files into one table
Outputs: outputs/generated/m07/verification/ (scratch). Reviewed tables are copied to
docs/research/m07/results/ by hand after inspection.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

from apex.comparison import run_qualifying_comparison
from apex.comparison.engine import DEFAULT_OUTPUT, slug

OUT = DEFAULT_OUTPUT / "verification"
# (year, event, role). Panel first; then every other cached development session.
SESSIONS = [
    (2026, "Azerbaijan Grand Prix", "panel: regression baseline, 22 cars"),
    (2025, "Japanese Grand Prix", "panel: other season and circuit, 20 cars, Q2 red flag"),
    (2026, "Canadian Grand Prix", "sweep: Montreal 2026"),
    (2026, "Australian Grand Prix", "sweep: two red flags"),
    (2026, "Singapore Grand Prix", "sweep"),
    (2026, "Mexico City Grand Prix", "sweep: Q1 red flag"),
    (2026, "Las Vegas Grand Prix", "sweep"),
    (2025, "Saudi Arabian Grand Prix", "sweep: Q3 red flag"),
    (2022, "French Grand Prix", "sweep"),
    (2021, "Portuguese Grand Prix", "sweep"),
    (2021, "Russian Grand Prix", "sweep: wet (intermediates)"),
    (2020, "Russian Grand Prix", "sweep: Q2 red flag"),
    (2020, "Sakhir Grand Prix", "sweep: short outer layout"),
    # prospective sessions, first opened in the final verification (dataset ledger)
    (2024, "Canadian Grand Prix", "prospective: Q3 tie RUS-VER, damp"),
    (2023, "Dutch Grand Prix", "prospective: wet and drying, red flags"),
    (2024, "British Grand Prix", "prospective: changing weather"),
    (2023, "Austrian Grand Prix", "prospective: many track-limit deletions"),
    (2024, "Abu Dhabi Grand Prix", "prospective: night, permanent circuit"),
    (2019, "German Grand Prix", "prospective: 2019 season, Hockenheim"),
    (2024, "Chinese Grand Prix", "prospective: sprint weekend, Shanghai"),
]
PARITY = [(2026, "Azerbaijan Grand Prix"), (2025, "Japanese Grand Prix")]
PARITY_TABLES = ("official_sectors", "zones", "corners", "corner_summary", "downstream",
                 "zone_time_summary", "checkpoints", "lap_quality")


def sweep(only=None):
    OUT.mkdir(parents=True, exist_ok=True)
    for year, event, role in SESSIONS:
        if only and slug(event) not in only:
            continue
        t0 = time.time()
        res = run_qualifying_comparison(year, event, battle="all", offline=True)
        print(f"== {year} {event}: {res.status} ({time.time() - t0:.0f} s) [{role}]",
              flush=True)


def _same(a: pd.DataFrame, c: pd.DataFrame) -> bool:
    if a.shape != c.shape or list(a.columns) != list(c.columns):
        return False
    for k in a.columns:
        if pd.api.types.is_numeric_dtype(a[k]) and pd.api.types.is_numeric_dtype(c[k]):
            if not np.allclose(a[k].to_numpy(float), c[k].to_numpy(float), equal_nan=True,
                               rtol=0, atol=1e-9):
                return False
        elif not (a[k].fillna("").astype(str) == c[k].fillna("").astype(str)).all():
            return False
    return True


def parity():
    rows = []
    for year, event in PARITY:
        full = DEFAULT_OUTPUT / str(year) / slug(event)
        for b in ("A", "B", "C"):
            tmp = OUT / "parity" / f"{year}-{slug(event)}"
            res = run_qualifying_comparison(year, event, battle=b, figures=False,
                                            output_dir=tmp, log=lambda *a: None)
            one = res.battle(b)
            ref = json.loads((full / b / "battle.json").read_text(encoding="utf-8"))
            rec = dict(session=f"{year} {event}", battle=b, status_all=ref["status"],
                       status_alone=one.status,
                       reasons_equal=[r["code"] for r in ref["reasons"]
                                      if r["code"] != "figures_unavailable"]
                       == [r.code for r in one.reasons])
            for t in PARITY_TABLES:
                p = full / b / f"{t}.csv"
                q = Path(res.output_dir) / b / f"{t}.csv"
                if not p.exists() or not q.exists():
                    rec[t] = "absent" if not p.exists() and not q.exists() else "MISSING"
                    continue
                rec[t] = "identical" if _same(pd.read_csv(p), pd.read_csv(q)) else "DIFFERENT"
            rows.append(rec)
            print(rec, flush=True)
    df = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT / "parity.csv", index=False)
    print(df.to_string(index=False))
    bad = parity_failures(df)
    if len(bad):                    # Codex cycle 2, finding 10: a failed gate must fail
        raise SystemExit(f"PARITY FAILED for {len(bad)} battle(s)")
    print("parity: all battles identical")


def parity_failures(df: pd.DataFrame) -> pd.DataFrame:
    """Rows where the battle run alone differs from the all-battle run: status, reason codes,
    any compared table DIFFERENT or MISSING, or a table absent from both runs (Codex cycle 3,
    finding 6: absence on both sides must not pass)."""
    tables = [t for t in PARITY_TABLES if t in df.columns]
    return df[(df.status_all != df.status_alone) | ~df.reasons_equal.astype(bool)
              | df[tables].isin(["DIFFERENT", "MISSING", "absent"]).any(axis=1)]


def summary():
    rows = []
    for year, event, role in SESSIONS:
        p = DEFAULT_OUTPUT / str(year) / slug(event) / "session.json"
        if not p.exists():
            rows.append(dict(year=year, event=event, role=role, session_status="not run"))
            continue
        s = json.loads(p.read_text(encoding="utf-8"))
        info = s["session"]
        base = dict(year=year, event=event, location=info.get("location"), role=role,
                    entrants=info.get("entrants"), format=info.get("format"),
                    interrupted=" ".join(info.get("interrupted_segments", [])),
                    classification=info.get("classification_source"),
                    session_status=s["status"],
                    session_reasons=" | ".join(r["code"] for r in s["reasons"]))
        if not s["battles"]:
            rows.append(base)
        for b in s["battles"]:
            d = b["drivers"]
            rows.append(dict(base, battle=b["battle"], segment=b["segment"],
                             driver_a=d["A"]["driver"], lap_a=d["A"]["lap_number"],
                             driver_b=d["B"]["driver"], lap_b=d["B"]["lap_number"],
                             margin_ms=b["official"].get("margin_ms"), status=b["status"],
                             limits=" | ".join(r["code"] for r in b["reasons"]
                                               if r["severity"] != "note"),
                             notes=" | ".join(sorted({r["code"] for r in b["reasons"]
                                                      if r["severity"] == "note"})),
                             zones=b["summary"].get("n_zones"),
                             figures=len(b["figures"])))
    df = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT / "verification_summary.csv", index=False)
    with pd.option_context("display.width", 250, "display.max_colwidth", 60):
        print(df[[c for c in ("year", "event", "battle", "driver_a", "driver_b", "margin_ms",
                              "status", "limits") if c in df]].to_string(index=False))


# frozen eligibility (docs/research/m07/acceptance-protocol.md, 28 Nov 2026)
E_CODES = {"E1": ("fia_unverified", "fia_boundary_disagrees"),
           "E2": ("lap_not_identified", "deciding_lap_deleted", "lap_validity_unresolved",
                  "lap_segment_conflict", "lap_spans_suspension"),
           "E3": ("missing_telemetry", "partial_coverage", "registration_incomplete",
                  "telemetry_gaps"),
           "E4": ("markers_unavailable", "race_control_missing")}
# environmental context (notes under the M07 final rules; limited codes before them)
ENVIRONMENT = ("red_flag_context", "wet_conditions", "yellow_flag_regions",
               "segment_interrupted", "wet_tyres", "yellow_flag_exposure")
UNEXPLAINED = ("analysis_error", "discovery_error", "output_error", "internal_inconsistency")


def matrix():
    """Evidence matrix of every battle of the sweep and the acceptance-protocol figures."""
    root = Path(__file__).resolve().parents[1]
    acq = pd.read_csv(root / "docs/research/m07/results/circuit_marker_acquisition.csv")
    acq = acq.set_index(["year", "event"])
    rows = []
    for year, event, role in SESSIONS:
        d = DEFAULT_OUTPUT / str(year) / slug(event)
        s = json.loads((d / "session.json").read_text(encoding="utf-8"))
        info = s["session"]
        fsum = info.get("fia_summary") or {}
        fia_rows = (pd.read_csv(d / "fia_verification.csv", dtype=str)
                    if (d / "fia_verification.csv").exists() else pd.DataFrame())
        sel = pd.read_csv(d / "selected_laps.csv", dtype={"driver_number": str})
        mk = acq.loc[(year, event)] if (year, event) in acq.index else None
        for b in s["battles"]:
            bdir = d / b["battle"]
            codes = [r["code"] for r in b["reasons"]]
            dr = b["drivers"]
            nums = {str(dr["A"]["number"]), str(dr["B"]["number"])}
            mine = (fia_rows[fia_rows.driver_number.isin(nums)] if len(fia_rows)
                    else fia_rows)
            lq = (pd.read_csv(bdir / "lap_quality.csv").set_index("role")
                  if (bdir / "lap_quality.csv").exists() else None)
            cov = (pd.read_csv(bdir / "registration_coverage.csv")
                   if (bdir / "registration_coverage.csv").exists() else None)
            bs = sel[sel.battle_id == b["battle_id"]].set_index("role")
            elig = {k: not any(c in codes for c in v) for k, v in E_CODES.items()}
            row = dict(
                year=year, event=event, location=info.get("location"), role=role,
                circuit_key=(info.get("circuit") or {}).get("circuit_key"),
                format=info.get("format"), battle=b["battle"], segment=b["segment"],
                definition=b["official"].get("definition"),
                driver_a=dr["A"]["driver"], lap_a=dr["A"]["lap_number"],
                driver_b=dr["B"]["driver"], lap_b=dr["B"]["lap_number"],
                margin_ms=b["official"].get("margin_ms"),
                fia_document=fsum.get("document"), fia_url=fsum.get("url"),
                fia_session=info.get("fia_status"),
                fia_fields_compared=fsum.get("fields_compared"),
                fia_session_disagreements=fsum.get("disagreements"),
                fia_boundary_disagreements=fsum.get("boundary_disagreements"),
                fia_battle_driver_fields=int(len(mine)),
                fia_battle_driver_disagreements=int((mine.outcome == "disagree").sum())
                if len(mine) else None,
                set_time_check_a=bs.loc["A", "set_time_check"] if "A" in bs.index else None,
                set_time_offset_a_s=bs.loc["A", "set_time_offset_s"] if "A" in bs.index
                else None,
                set_time_check_b=bs.loc["B", "set_time_check"] if "B" in bs.index else None,
                set_time_offset_b_s=bs.loc["B", "set_time_offset_s"] if "B" in bs.index
                else None,
                marker_source="FastF1 CircuitInfo (MultiViewer circuit API)"
                if mk is not None else None,
                markers_corners=None if mk is None else int(mk["corners"]),
                markers_marshal_sectors=None if mk is None else int(mk["marshal_sectors"]),
                removed_fraction_a=None if lq is None else round(float(lq.loc["A",
                                                                    "removed_fraction"]), 4),
                removed_fraction_b=None if lq is None else round(float(lq.loc["B",
                                                                    "removed_fraction"]), 4),
                max_gap_a_s=None if lq is None else round(float(lq.loc["A", "max_in_lap_gap_s"]),
                                                          2),
                max_gap_b_s=None if lq is None else round(float(lq.loc["B", "max_in_lap_gap_s"]),
                                                          2),
                coverage_missing_end_m=None if cov is None or not len(cov)
                else round(float(cov.missing_end_m.max()), 1),
                status=b["status"],
                limits=" | ".join(r["code"] for r in b["reasons"] if r["severity"] != "note"),
                **{k: v for k, v in elig.items()},
                eligible=all(elig.values()),
                environmental=" ".join(sorted({c for c in ENVIRONMENT if c in codes})),
                unexplained=" ".join(c for c in UNEXPLAINED if c in codes),
                explanation=" || ".join(f"{r['code']}: {r['message']}" for r in b["reasons"]
                                        if r["severity"] != "note")[:900])
            rows.append(row)
    df = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT / "evidence_matrix.csv", index=False)
    before = root / "docs/research/m07/results/verification_summary_before_remediation.csv"
    if before.exists():
        b = pd.read_csv(before)[["year", "event", "battle", "status", "limits"]]
        ba = b.merge(df[["year", "event", "location", "battle", "driver_a", "driver_b",
                         "status", "limits"]], on=["year", "event", "battle"],
                     suffixes=("_before", "_after"))
        ba.to_csv(OUT / "before_after.csv", index=False)
    def figures(d: pd.DataFrame) -> dict:
        el = d[d.eligible]
        ce = el[el.environmental == ""]
        return {
            "sessions_attempted": int(d[["year", "event"]].drop_duplicates().shape[0]),
            "battles_attempted": int(len(d)),
            "battles_analysed": int(d.status.isin(["complete", "limited"]).sum()),
            "battles_fia_verified_E1": int(d.E1.sum()),
            "complete": int((d.status == "complete").sum()),
            "limited": int((d.status == "limited").sum()),
            "rejected": int((d.status == "rejected").sum()),
            "eligible_E1_to_E4": int(len(el)),
            "complete_among_eligible": int((el.status == "complete").sum()),
            "primary_rate": None if not len(el) else round(
                float((el.status == "complete").mean()), 4),
            "eligible_without_environmental_context": int(len(ce)),
            "complete_among_those": int((ce.status == "complete").sum()),
            "unexplained_failures": int((d.unexplained != "").sum()),
            "ineligible_by_condition": {k: int((~d[k]).sum()) for k in E_CODES}}

    prospective = df.role.str.startswith("prospective")
    fig = {"protocol": "acceptance-protocol.md with amendment A1",
           "all_sessions": figures(df), "original_13_under_A1": figures(df[~prospective]),
           "prospective": figures(df[prospective])}
    (OUT / "acceptance_figures.json").write_text(json.dumps(fig, indent=2), encoding="utf-8")
    print(json.dumps(fig, indent=2))
    with pd.option_context("display.width", 250, "display.max_colwidth", 70):
        print(df[["year", "location", "battle", "driver_a", "driver_b", "status", "eligible",
                  "environmental", "limits"]].to_string(index=False))

def compare_m04():
    """Default-mode Baku against the published M04 tables (battles A and C): what changed and
    by how much. n_changed counts any change above 1e-6 (0.01 for stations); n_changed_material
    counts changes above 0.5 m or 0.5 km/h (1 ms for zone times). Causes: cleaning before registration (M05 D1), gap-aware descriptors and
    calibration (M05 D, M07 review finding 5), and the M07 zone-time rule."""
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    pub = {"A": root / "docs/research/m04/results",
           "C": root / "docs/research/m04/supplemental/c-law-bor/results"}
    new = DEFAULT_OUTPUT / "2026" / "azerbaijan-grand-prix"
    rows = []
    for b, p in pub.items():
        zo, zn = pd.read_csv(p / "zones.csv"), pd.read_csv(new / b / "zones.csv")
        rows.append(dict(battle=b, item="zones (count)", published=len(zo), m07=len(zn),
                         max_abs_change=abs(len(zo) - len(zn))))
        if len(zo) == len(zn):
            for col in ("start_m", "apex_ref_m", "entry_ref_m", "exit_ref_m"):
                d = (zo[col] - zn[col]).abs()
                rows.append(dict(battle=b, item=f"zone {col} (m)", published="",
                                 m07="", max_abs_change=round(float(d.max()), 3),
                                 n_changed=int((d > 0.01).sum()),
                                 n_changed_material=int((d > 0.5).sum())))
        do = pd.read_csv(p / "descriptors_primary.csv")
        dn = pd.read_csv(new / b / "descriptors_all_methods.csv")
        dn = dn[dn.method == "D"].reset_index(drop=True)
        for col in ("min_speed_kmh", "min_speed_m", "brake_on_m", "decel_onset_m",
                    "full_throttle_m", "pickup_m", "exit_ref_speed_kmh", "entry_speed_max_kmh"):
            if len(do) != len(dn) or col not in do or col not in dn:
                continue
            a, c = do[col].to_numpy(float), dn[col].to_numpy(float)
            both = np.isfinite(a) & np.isfinite(c)
            rows.append(dict(battle=b, item=f"descriptor {col} (method D)",
                             published=int(np.isfinite(a).sum()), m07=int(np.isfinite(c).sum()),
                             max_abs_change=round(float(np.max(np.abs(a - c)[both]))
                                                  if both.any() else np.nan, 3),
                             n_changed=int((np.abs(a - c)[both] > 1e-6).sum()),
                             n_changed_material=int((np.abs(a - c)[both] > 0.5).sum())))
        zs_o = pd.read_csv(p / "zone_delta_summary.csv")
        zs_n = pd.read_csv(new / b / "zone_time_summary.csv")
        d = (zs_o.primary_delta_ms - zs_n.primary_delta_ms).abs()
        rows.append(dict(battle=b, item="zone time delta, method D (ms)", published="",
                         m07="", max_abs_change=round(float(d.max()), 3),
                         n_changed=int((d > 0.01).sum()), n_changed_material=int((d > 1).sum())))
        rows.append(dict(battle=b, item="zones 'indicative' (M04 heuristic)",
                         published=int((zs_o.status == "indicative").sum()),
                         m07=int((zs_n.status == "indicative").sum()), max_abs_change=""))
        so, sn = pd.read_csv(p / "official_sectors.csv"), pd.read_csv(new / b /
                                                                       "official_sectors.csv")
        rows.append(dict(battle=b, item="official sector deltas (ms)", published="",
                         m07="", max_abs_change=int((so.delta_ms - sn.delta_ms).abs().max())))
    df = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT / "baku_default_vs_m04.csv", index=False)
    with pd.option_context("display.width", 200):
        print(df.to_string(index=False))


PUBLISH = {(2026, "Azerbaijan Grand Prix"): "baku-2026", (2025, "Japanese Grand Prix"): "suzuka-2025",
           (2021, "Portuguese Grand Prix"): "portimao-2021",
           (2026, "Las Vegas Grand Prix"): "las-vegas-2026",
           (2024, "Canadian Grand Prix"): "montreal-2024",       # Q3 tie on identical times
           (2024, "Chinese Grand Prix"): "shanghai-2024"}        # red-flag context in Q2
PUBLISH_SESSION_FILES = ("session.json", "report.md", "battles.csv", "selected_laps.csv",
                         "fia_verification_summary.json")
PUBLISH_BATTLE_FILES = ("battle.json", "report.md", "official_sectors.csv", "checkpoints.csv",
                        "zones.csv", "corners.csv", "corner_summary.csv", "downstream.csv",
                        "downstream_profiles.csv", "zone_time_summary.csv", "lap_quality.csv",
                        "flag_exposure.csv", "consistency.csv", "calibration_laps.csv",
                        "registration_coverage.csv", "context_timeline.csv", "conditions.csv",
                        "flag_regions.csv")


def publish():
    """Copy the reviewed panel runs and verification tables into docs/research/m07/ (Codex
    cycle 3, finding 7): a selected snapshot of each run, its own SNAPSHOT.json hashing
    exactly the published files, and the runtime manifest kept as runtime_manifest.json (it
    describes the full scratch run, not the snapshot). Fails if a local path would leak."""
    import hashlib
    import shutil
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    docs = root / "docs" / "research" / "m07"
    for (year, event), name in PUBLISH.items():
        src = DEFAULT_OUTPUT / str(year) / slug(event)
        dst = docs / "runs" / name
        if dst.exists():
            shutil.rmtree(dst)
        dst.mkdir(parents=True)
        for f in PUBLISH_SESSION_FILES:
            shutil.copy2(src / f, dst / f)
        shutil.copy2(src / "manifest.json", dst / "runtime_manifest.json")
        for b in ("A", "B", "C"):
            if not (src / b).is_dir():
                continue
            (dst / b).mkdir()
            for f in PUBLISH_BATTLE_FILES:
                if (src / b / f).exists():
                    shutil.copy2(src / b / f, dst / b / f)
            if (src / b / "figures").is_dir():
                shutil.copytree(src / b / "figures", dst / b / "figures")
        files = sorted(p for p in dst.rglob("*") if p.is_file())
        home = str(Path.home())
        leaks = [p for p in files if p.suffix in (".json", ".md", ".csv")
                 and (home in p.read_text(encoding="utf-8")
                      or home.replace("\\", "\\\\") in p.read_text(encoding="utf-8"))]
        if leaks:
            raise SystemExit(f"local path found in {leaks}")
        snap = {"snapshot_of": str(src.relative_to(root)).replace("\\", "/"),
                "note": "selected files of the run; runtime_manifest.json lists the full run",
                "files": [{"path": str(p.relative_to(dst)).replace("\\", "/"),
                           "bytes": p.stat().st_size,
                           "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
                          for p in files]}
        (dst / "SNAPSHOT.json").write_text(json.dumps(snap, indent=2), encoding="utf-8")
        print(f"published {name}: {len(files)} files")
    res = docs / "results"
    res.mkdir(exist_ok=True)
    for f in ("verification_summary.csv", "parity.csv", "baku_default_vs_m04.csv",
              "evidence_matrix.csv", "acceptance_figures.json", "before_after.csv"):
        shutil.copy2(OUT / f, res / f)
    t = OUT / "timing_diagnostic" / "baku_2026_summary.json"
    if t.exists():
        shutil.copy2(t, res / "timing_diagnostic_baku_2026.json")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "summary"
    {"sweep": lambda: sweep(set(sys.argv[2:]) or None), "parity": parity,
     "summary": summary, "compare-m04": compare_m04, "publish": publish,
     "matrix": matrix}[cmd]()
