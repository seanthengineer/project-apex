"""M05: corner dynamics, repeatability and downstream performance (Baku 2026 Q).

Run from the repository root (offline; the Baku cache and the M04 battle-A bundle are
required, i.e. run scripts/m04_corner_atlas.py first):
    python scripts/m05_repeatability.py --stage audit     # Phase A: eligibility + gate
    python scripts/m05_repeatability.py --stage analyse   # Phases B-E (only if gate passes)

Rules and thresholds are fixed in docs/research/m05/protocol.md. Outputs go to
outputs/generated/m05/ (scratch); reviewed summary tables are published by m05_figures.py.
"""

from __future__ import annotations

import argparse
import json
import logging
import pickle
import time
from pathlib import Path

import numpy as np
import pandas as pd

from apex.alignment.quality import alignment_eligibility
from apex.corners import fastf1_adapter as fa
from apex.corners.circuit import marshal_sector_spans
from apex.corners.flags import exposure_table, sector_flag_intervals
from apex.corners.registration import DEFAULT_CONFIG, register
from apex.corners.telemetry import sampling_summary
from apex.qualifying import fastf1_adapter as qfa
from apex.qualifying.laps import (
    assign_segments,
    incidents_during,
    match_deletions,
    parse_deletion_messages,
    parse_incident_messages,
)
from apex.repeatability.eligibility import audit_laps, classify_feasibility, cohort_counts

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "cache"
OUT = ROOT / "outputs" / "generated" / "m05"
M04_BUNDLE = ROOT / "outputs" / "generated" / "m04" / "A" / "bundle.pkl"
YEAR, EVENT, SESSION = 2026, "Azerbaijan Grand Prix", "Q"
DRIVERS = ("RUS", "LEC")          # role A, role B (the M04 pole pair)
SEGMENTS = ("Q1", "Q2", "Q3")


def load_context():
    logging.getLogger("fastf1").setLevel(logging.WARNING)
    session = fa.load_session(YEAR, EVENT, SESSION, cache_dir=CACHE, offline=True)
    m04 = pickle.loads(M04_BUNDLE.read_bytes())
    return session, m04


def lap_facts(session, circuit) -> tuple[pd.DataFrame, dict]:
    """One row per lap of DRIVERS with every fact the eligibility rules need."""
    laps = qfa.laps_from_session(session)
    laps["segment"] = assign_segments(laps, qfa.segment_starts(session, SEGMENTS))
    gmt = qfa.gmt_offset(session)
    rcm = qfa.race_control_frame(session)
    dele = match_deletions(parse_deletion_messages(rcm, gmt), laps)
    deleted_rc = {(r.driver, int(r.lap_number)) for r in dele.itertuples()
                  if getattr(r, "action", "") == "deleted" and pd.notna(r.lap_number)}
    incidents = parse_incident_messages(rcm, gmt)
    rc_s = fa.race_control_frame(session)
    intervals = sector_flag_intervals(rc_s)
    spans = marshal_sector_spans(circuit.marshal_sectors, circuit.length, widen=True)
    _, tels = fa.all_lap_telemetry(session)
    rows, keep = [], {}
    for lp in laps[laps["driver"].isin(DRIVERS)].itertuples(index=False):
        key = (lp.driver, int(lp.lap_number))
        tel = tels.get(key)
        rec = dict(driver=lp.driver, lap_number=int(lp.lap_number), segment=lp.segment,
                   lap_time_ms=lp.lap_time_ms, sector1_ms=lp.sector1_ms,
                   sector2_ms=lp.sector2_ms, sector3_ms=lp.sector3_ms,
                   deleted=bool(lp.provider_deleted) or key in deleted_rc,
                   deleted_source=("provider" if lp.provider_deleted else "")
                   + (" race control" if key in deleted_rc else ""),
                   is_accurate=bool(lp.is_accurate), pit_in=bool(lp.pit_in),
                   pit_out=bool(lp.pit_out), track_status=str(lp.track_status),
                   compound=lp.compound, tyre_life=lp.tyre_life, fresh_tyre=lp.fresh_tyre,
                   start_utc=lp.start_utc, end_utc=lp.end_utc,
                   incident=len(incidents_during(incidents, lp.driver, lp.start_utc,
                                                 lp.end_utc)) > 0)
        if tel is None:
            rec.update(timing_issues="no telemetry", max_car_gap_s=np.nan, flag_exposed=None,
                       suspect_samples=np.nan, lap_start_s=np.nan)
            rows.append(rec)
            continue
        flags = {k: tel.meta.get(k) for k in ("is_accurate", "deleted", "track_status",
                                                 "pit_in", "pit_out")}
        flags.update(is_accurate=True, deleted=False, pit_in=False, pit_out=False,
                     track_status="1")          # R2/R3/R5 are judged separately
        _, why = alignment_eligibility(flags, tel.raw)
        samp = sampling_summary(tel)
        a = tel.raw.anchors
        exposed = None
        if "2" in str(lp.track_status) and not why:
            near = intervals[(intervals.off_s >= a.t_start - 5) & (intervals.on_s <= a.t_end + 5)]
            if len(near) == 0:
                exposed = False
            else:
                track = register(tel, circuit.ref, circuit.lines, "D", DEFAULT_CONFIG)
                ex = exposure_table(track, spans, near, circuit.length,
                                    driver=f"{lp.driver} lap {int(lp.lap_number)}")
                exposed = bool(ex["exposed"].fillna(False).astype(bool).any()) \
                    if "exposed" in ex else False
                rec["flag_detail"] = "; ".join(
                    f"MS{int(r.sector)} {r.flag} {'EXPOSED' if r.exposed else 'clear'}"
                    + (f" ({r.clearance_s:.1f} s)" if not r.exposed else "")
                    for r in ex.dropna(subset=["exposed"]).itertuples())
        rec.update(timing_issues="; ".join(why), max_car_gap_s=samp["car_max_gap_s"],
                   flag_exposed=exposed, suspect_samples=samp["suspect_repeated_samples"],
                   car_samples=samp["car_samples"], lap_start_s=a.t_start, lap_end_s=a.t_end)
        rows.append(rec)
        keep[key] = tel
    return pd.DataFrame(rows), keep


def stage_audit(session, m04):
    OUT.mkdir(parents=True, exist_ok=True)
    facts, tels = lap_facts(session, m04["circuit"])
    audit = audit_laps(facts)
    gate = classify_feasibility(audit, DRIVERS)
    sens = []
    for pr in (1.02, 1.03, 1.05):
        g = classify_feasibility(audit_laps(facts, pace_ratio=pr), DRIVERS)
        sens.append(dict(pace_ratio=pr, outcome=g["outcome"], **{f"n_{d}": g["n"][d]
                                                                 for d in DRIVERS},
                         common_segments=" ".join(g["common_segments"])))
    audit.to_csv(OUT / "lap_audit.csv", index=False)
    cohort_counts(audit, DRIVERS).to_csv(OUT / "cohort_counts.csv")
    pd.DataFrame(sens).to_csv(OUT / "feasibility_sensitivity.csv", index=False)
    meta = dict(outcome=gate["outcome"], reason=gate["reason"], n=gate["n"],
                common_segments=gate["common_segments"], criteria=vars(gate["criteria"]),
                drivers=list(DRIVERS))
    (OUT / "feasibility.json").write_text(json.dumps(meta, indent=2))
    (OUT / "audit_bundle.pkl").write_bytes(pickle.dumps(dict(audit=audit, tels=tels)))
    cols = ["driver", "lap_number", "segment", "lap_time_ms", "pace_ratio", "compound",
            "tyre_life", "track_status", "flag_exposed", "max_car_gap_s", "suspect_samples",
            "eligible", "reasons"]
    with pd.option_context("display.width", 250, "display.max_colwidth", 70):
        print(audit[cols].to_string(index=False))
    print("\ncohort:\n", cohort_counts(audit, DRIVERS))
    print("\nFEASIBILITY:", gate["outcome"], "-", gate["reason"])
    print(pd.DataFrame(sens).to_string(index=False))
    return gate


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=("audit", "analyse"), default="audit")
    args = ap.parse_args()
    t0 = time.time()
    session, m04 = load_context()
    if args.stage == "audit":
        stage_audit(session, m04)
    else:
        from m05_analysis import stage_analyse  # noqa: PLC0415 - analysis lives beside this
        stage_analyse(session, m04, OUT)
    print(f"runtime {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
