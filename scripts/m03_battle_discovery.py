"""M03 | Decisive qualifying battle discovery on one session (default: 2026 Azerbaijan GP Q).

Loads qualifying metadata only (no car/position telemetry), verifies the FastF1
classification against a transcribed FIA final classification, audits lap validity from
race-control messages and provider flags, identifies battles A/B/C plus explicitly approved
supplemental comparisons, and writes structured outputs to outputs/generated/m03/.

Run from the repository root:
    python scripts/m03_battle_discovery.py            (uses the local FastF1 cache if present)
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from apex.qualifying import (
    ComparisonRequest,
    analyse_qualifying,
    assign_segments,
    compare_classifications,
    knockout_format,
    match_deletions,
    normalize_classification,
    parse_deletion_messages,
    validity_audit,
)
from apex.qualifying import fastf1_adapter as fa
from apex.qualifying.battles import (
    analysis_json,
    battles_frame,
    segments_frame,
    selections_frame,
)
from apex.qualifying.classification import classification_from_fia_transcription, format_ms
from apex.qualifying.laps import decode_track_status, incidents_during, parse_incident_messages

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs" / "generated" / "m03"
SEGMENTS = ("Q1", "Q2", "Q3")

# Explicitly approved supplemental comparisons, per session (M03 assignment, owner-approved).
SUPPLEMENTAL = {
    (2026, "Azerbaijan Grand Prix"): [ComparisonRequest(
        segment="Q3", driver_a="LEC", driver_b="PIA", label="Supplemental: P2 vs P3 (Q3)",
        rationale="official Q3 margin of 1 ms between adjacent ranks",
        approved_by="project owner, M03 assignment (12 Nov 2026)")],
}
# Optional local transcriptions of official FIA classifications. They live in a git-ignored
# folder because reuse rights for the full official sheet are not established; without one,
# the FIA cross-check and set-time confirmation are skipped and reported as unavailable.
FIA_REFERENCE = {
    (2026, "Azerbaijan Grand Prix"): (
        ROOT / "data/reference/fia/local/2026_azerbaijan_q_final_classification_doc51.csv",
        "2026-09-25", "FIA Doc 51, Final Qualifying Classification, 25 Sep 2026 19:55"),
}
FIA_SOURCE = {
    (2026, "Azerbaijan Grand Prix"): (
        "https://www.fia.com/system/files/decision-document/"
        "2026_azerbaijan_grand_prix_-_final_qualifying_classification.pdf",
        "48d1249cf27670429c9d71ff31b31f189f436ed04507dadb9940efbc6496b2a8"),
}
# Reference expectations quoted in the original M03 assignment brief (C was later corrected
# by the owner to LAW vs BOR, 264 ms). Used ONLY for the reproduction check written to
# reference_check.csv; the engine never reads them.
BRIEF_EXPECTATIONS = {
    (2026, "Azerbaijan Grand Prix"): {
        "A": ("RUS", "LEC", 837), "S1": ("LEC", "PIA", 1), "B": ("COL", "BEA", 92),
        "C": ("ANT", "BOR", 295)},
}


def parse_args():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--year", type=int, default=2026)
    p.add_argument("--event", default="Azerbaijan Grand Prix")
    p.add_argument("--offline", action="store_true", help="use the FastF1 cache only")
    return p.parse_args()


def segment_conditions(windows, weather, track, rcm) -> pd.DataFrame:
    rows = []
    for seg, (a, b) in windows.items():
        w = weather[(weather.time_utc >= a) & (weather.time_utc < b)]
        t = track[(track.time_utc >= a) & (track.time_utc < b)]
        r = rcm[(rcm.time_utc >= a) & (rcm.time_utc < b)]
        rows.append({
            "segment": seg, "start_utc": a.isoformat(), "end_utc": b.isoformat(),
            "air_temp_c_mean": round(float(w.AirTemp.mean()), 1),
            "track_temp_c_min": float(w.TrackTemp.min()),
            "track_temp_c_max": float(w.TrackTemp.max()),
            "rainfall_any": bool(w.Rainfall.astype(bool).any()) if "Rainfall" in w else None,
            "wind_speed_ms_max": float(w.WindSpeed.max()),
            "track_status_yellow_events": int((t.status == "2").sum()),
            # structured fields only: "CHEQUERED FLAG" contains the substring "RED FLAG"
            "red_flag": bool((t.status == "5").any() | (r.flag == "RED").any()),
            "safety_car_or_vsc": bool(t.status.isin(["4", "6", "7"]).any()),
            "rc_double_yellow_messages": int(r.message.str.contains("DOUBLE YELLOW IN").sum()),
            "rc_yellow_messages": int(r.message.str.match(r"^YELLOW IN").sum()),
            "weather_samples": int(len(w)),
        })
    return pd.DataFrame(rows)


def flags_during(rcm: pd.DataFrame, start, end) -> str:
    """Race-control flag messages published while the lap was being driven."""
    r = rcm[(rcm.category == "Flag") & (rcm.time_utc >= start) & (rcm.time_utc <= end)]
    r = r[~r.message.str.startswith("CLEAR")]
    return "; ".join(r.message.tolist())


def write_publishable(pub: Path, bf, analysis, battle_laps, sel_df, audit, deletions, crosscheck,
                      conditions, steward, checks, prov):
    """Minimal outputs intended for the tracked research record.

    Battle-level values and derived evidence only: no complete segment classification, no
    full set of official times, set times or lap times (reuse rights of the official sheet
    are not established). The complete tables stay in the git-ignored outputs/generated/m03.
    """
    pub.mkdir(parents=True, exist_ok=True)
    bf.to_csv(pub / "battles.csv", index=False)
    (pub / "battles.json").write_text(json.dumps(analysis_json(analysis), indent=2,
                                                 default=str), encoding="utf-8")
    battle_laps.to_csv(pub / "selected_laps.csv", index=False)
    sel_df[["segment", "driver", "driver_number", "status", "set_time_check",
            "set_time_offset_s", "notes"]].to_csv(pub / "lap_match_summary.csv", index=False)
    audit[["driver", "segment", "lap_number", "valid", "rc_deleted", "provider_deleted",
           "validity_conflict", "validity_note", "track_status_decoded", "pit_in",
           "pit_out"]].sort_values(["driver", "lap_number"]).to_csv(
        pub / "lap_validity_audit.csv", index=False)
    deletions[["driver", "action", "reason", "rc_lap", "lap_number", "match_method",
               "stated_time_agrees", "rc_lap_offset", "pit"]].to_csv(
        pub / "race_control_deletions.csv", index=False)
    if len(crosscheck):
        cc = crosscheck.assign(field_type=crosscheck.field.str.replace(r"Q\d_ms", "segment time",
                                                                       regex=True))
        cc.groupby("field_type").agree.agg(compared="size", agreeing="sum").reset_index().to_csv(
            pub / "classification_crosscheck_summary.csv", index=False)
    conditions.to_csv(pub / "segment_conditions.csv", index=False)
    steward.to_csv(pub / "steward_notes.csv", index=False)
    checks.to_csv(pub / "reference_check.csv", index=False)
    (pub / "provenance.json").write_text(json.dumps(prov, indent=2, default=str),
                                         encoding="utf-8")


def main():
    args = parse_args()
    key = (args.year, args.event)
    OUT.mkdir(parents=True, exist_ok=True)
    session = fa.load_session(args.year, args.event, "Q", cache_dir=ROOT / "data" / "cache",
                              offline=args.offline)
    prov = fa.provenance(session)
    gmt = fa.gmt_offset(session)
    fmt = knockout_format(len(session.results), season=args.year,
                          round_number=int(session.event["RoundNumber"]))

    # 1. Official classification: FastF1 (parsed) verified against the FIA document.
    provider_cls = normalize_classification(fa.classification_from_session(session), SEGMENTS)
    cls = provider_cls.copy()
    crosscheck = pd.DataFrame()
    fia_note = "no local FIA reference transcription available: cross-check skipped"
    if key in FIA_REFERENCE and FIA_REFERENCE[key][0].exists():
        path, local_date, fia_note = FIA_REFERENCE[key]
        fia = classification_from_fia_transcription(
            pd.read_csv(path, dtype={"driver_number": str}), local_date=local_date,
            gmt_offset=gmt, segments=SEGMENTS)
        crosscheck = compare_classifications(provider_cls, fia, SEGMENTS)
        if not crosscheck.agree.all():
            # Documented resolution rule: the FIA classification is authoritative.
            cls = fia.copy()
        set_cols = ["driver_number"] + [f"{s}_set_utc" for s in SEGMENTS]
        cls = cls.drop(columns=[c for c in set_cols[1:] if c in cls.columns]).merge(
            fia[set_cols], on="driver_number", how="left")
        cls = cls[[c for c in fia.columns if c in cls.columns]]

    # 2. Laps, segments and validity evidence.
    laps = fa.laps_from_session(session)
    starts = fa.segment_starts(session, SEGMENTS)
    laps["segment"] = assign_segments(laps, starts)
    status = fa.session_status_utc(session)
    ends = list(starts.values())[1:] + [status.time_utc.max()]
    windows = {s: (starts[s], e) for s, e in zip(SEGMENTS, ends)}
    rcm = fa.race_control_frame(session)
    deletions = match_deletions(parse_deletion_messages(rcm, gmt), laps)
    audit = validity_audit(laps, deletions)
    audit["track_status_decoded"] = audit.track_status.map(decode_track_status)
    incidents = parse_incident_messages(rcm, gmt)

    # 3. Battles.
    analysis = analyse_qualifying(cls, fmt, session_label=f"{args.year}-{args.event}-Q",
                                  audit=audit, supplemental=SUPPLEMENTAL.get(key, ()))

    # 4. Outputs.
    bf = battles_frame(analysis)
    seg_df = segments_frame(analysis)
    sel_df = selections_frame(analysis)
    battle_laps = []
    for b in analysis.battles:
        for side in ("a", "b"):
            lap = getattr(b, f"lap_{side}")
            if lap is None or lap.lap_number is None:
                continue
            rec = {"battle_id": b.battle_id, "category": b.category, "role": side.upper(),
                   "driver": lap.driver, "driver_number": lap.driver_number,
                   "team": getattr(b, f"team_{side}"), "segment": lap.segment,
                   "segment_rank": getattr(b, f"rank_{side}"),
                   "official_time": format_ms(lap.official_ms), "official_ms": lap.official_ms,
                   "official_set_utc": None if lap.official_set_utc is None
                   else lap.official_set_utc.isoformat(),
                   "provider_lap_number": lap.lap_number, "lap_time_ms": lap.lap_time_ms,
                   "lap_start_utc": lap.lap_start_utc.isoformat(),
                   "lap_end_utc": lap.lap_end_utc.isoformat(),
                   "set_time_offset_s": round(lap.set_time_offset_s, 3)
                   if lap.set_time_offset_s is not None else None,
                   "set_time_check": lap.set_time_check, "selection_status": lap.status,
                   "rc_deleted": lap.rc_deleted, "provider_deleted": lap.provider_deleted,
                   "is_accurate": lap.is_accurate, "track_status": lap.track_status,
                   "track_status_decoded": decode_track_status(lap.track_status),
                   "rc_flags_during_lap": flags_during(rcm, lap.lap_start_utc, lap.lap_end_utc),
                   "steward_incidents_during_lap": " || ".join(incidents_during(
                       incidents, lap.driver, lap.lap_start_utc, lap.lap_end_utc).message),
                   "compound": lap.compound, "tyre_life_laps": lap.tyre_life,
                   "notes": " | ".join(lap.notes)}
            row = audit[(audit.driver_number == lap.driver_number)
                        & (audit.lap_number == lap.lap_number)].iloc[0]
            for s in ("sector1_ms", "sector2_ms", "sector3_ms"):
                rec[s] = None if pd.isna(row[s]) else int(row[s])
            battle_laps.append(rec)
    battle_laps = pd.DataFrame(battle_laps)

    conditions = segment_conditions(windows, fa.weather_utc(session), fa.track_status_utc(session),
                                    rcm)
    battle_drivers = set(bf.driver_a.dropna()) | set(bf.driver_b.dropna())
    steward = incidents.assign(involves_battle_driver=incidents.drivers.str.split(",").map(
        lambda xs: bool(set(xs) & battle_drivers)))

    seg_agree = laps.dropna(subset=["segment"])
    seg_agree = seg_agree[seg_agree.provider_segment.notna()]
    prov.update({
        "fia_reference": fia_note,
        "format": fmt.name, "tie_rule": fmt.tie_rule,
        "segment_starts_utc": {k: v.isoformat() for k, v in starts.items()},
        "segment_assignment_agrees_with_fastf1_split": int(
            (seg_agree.segment == seg_agree.provider_segment).sum()),
        "segment_assignment_compared": int(len(seg_agree)),
        "classification_fields_compared": int(len(crosscheck)),
        "classification_fields_agreeing": int(crosscheck.agree.sum()) if len(crosscheck) else 0,
        "classification_used": ("FastF1 results (not cross-checked: no local FIA transcription)"
                                if not len(crosscheck) else
                                "FastF1 results (verified against FIA)"
                                if crosscheck.agree.all() else "FIA reference (authoritative)"),
        "fia_document_url": FIA_SOURCE.get(key, (None, None))[0],
        "fia_document_sha256": FIA_SOURCE.get(key, (None, None))[1],
        "regulations": "FIA 2026 F1 Regulations, Section B (Sporting), Issue 08 (05 Aug 2026), "
                       "Art. B2.4.3" if args.year == 2026 else "not checked for this season",
        "session_notes": analysis.notes,
        "rc_deletion_messages": int(len(deletions)),
        "rc_deletions_matched": int(deletions.lap_number.notna().sum()),
        "rc_lap_offsets_observed": sorted({int(x) for x in deletions.rc_lap_offset.dropna()}),
        "laps_with_validity_conflict": int(audit.validity_conflict.sum()),
        "session_issues": analysis.issues,
    })

    checks = []
    for cat, (da, db, ms) in BRIEF_EXPECTATIONS.get(key, {}).items():
        b = next(x for x in analysis.battles if x.battle_id.endswith(f":{cat}"))
        checks.append({"battle": cat, "brief_pair": f"{da} vs {db}", "brief_margin_ms": ms,
                       "computed_pair": f"{b.driver_a} vs {b.driver_b}",
                       "computed_margin_ms": b.margin_ms,
                       "reproduced": (b.driver_a, b.driver_b, b.margin_ms) == (da, db, ms)})
    checks = pd.DataFrame(checks)

    bf.to_csv(OUT / "battles.csv", index=False)
    (OUT / "battles.json").write_text(json.dumps(analysis_json(analysis), indent=2,
                                                 default=str), encoding="utf-8")
    seg_df.to_csv(OUT / "segment_classification.csv", index=False)
    sel_df.to_csv(OUT / "segment_lap_selection.csv", index=False)
    battle_laps.to_csv(OUT / "selected_laps.csv", index=False)
    audit_cols = ["driver", "driver_number", "segment", "lap_number", "lap_time_ms",
                  "start_utc", "end_utc", "valid", "rc_deleted", "rc_reason",
                  "provider_deleted", "provider_deleted_reason", "validity_conflict",
                  "validity_note", "is_accurate", "track_status", "track_status_decoded",
                  "pit_in", "pit_out", "compound", "tyre_life", "provider_segment"]
    audit.sort_values(["driver_number", "lap_number"], key=lambda s: s.astype(str).str.zfill(3)
                      if s.name == "driver_number" else s)[audit_cols].to_csv(
        OUT / "lap_validity_audit.csv", index=False)
    deletions.to_csv(OUT / "race_control_deletions.csv", index=False)
    crosscheck.to_csv(OUT / "classification_crosscheck.csv", index=False)
    conditions.to_csv(OUT / "segment_conditions.csv", index=False)
    steward.to_csv(
        OUT / "steward_notes.csv", index=False)
    checks.to_csv(OUT / "reference_check.csv", index=False)
    (OUT / "provenance.json").write_text(json.dumps(prov, indent=2, default=str),
                                         encoding="utf-8")

    write_publishable(OUT / "publish", bf, analysis, battle_laps, sel_df, audit, deletions,
                      crosscheck, conditions, steward, checks, prov)

    print(f"M03 | {prov['official_event_name']} | {prov['session']} | FastF1 "
          f"{prov['fastf1_version']} | {fmt.name}")
    print(f"Classification cross-check: {prov['classification_fields_agreeing']}/"
          f"{prov['classification_fields_compared']} fields agree with {fia_note}")
    print(f"Race-control deletions: {prov['rc_deletions_matched']}/"
          f"{prov['rc_deletion_messages']} matched; RC lap - FastF1 lap offsets "
          f"{prov['rc_lap_offsets_observed']}; laps with validity conflict "
          f"{prov['laps_with_validity_conflict']}")
    for b in analysis.battles:
        print(f"  [{b.battle_id}] {b.title}: {b.driver_a} vs {b.driver_b} | "
              f"{format_ms(b.time_a_ms)} vs {format_ms(b.time_b_ms)} | margin {b.margin_ms} ms | "
              f"laps {b.lap_a.lap_number if b.lap_a else '-'} / "
              f"{b.lap_b.lap_number if b.lap_b else '-'} | {b.status}")
        for i in b.issues:
            print(f"      issue: {i}")
    for i in analysis.issues:
        print("  session issue:", i)
    print(checks.to_string(index=False))
    print("outputs:", OUT)


if __name__ == "__main__":
    main()
