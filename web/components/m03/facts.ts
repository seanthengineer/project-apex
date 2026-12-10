/**
 * M03 research chapter: the build-time loader.
 *
 * Every number the chapter prints comes from:
 *   - RESULT TABLES: the reviewed M03 outputs committed in
 *     docs/research/m03/results/ (battles.csv, selected_laps.csv,
 *     lap_match_summary.csv, race_control_deletions.csv,
 *     lap_validity_audit.csv, provenance.json, segment_conditions.csv),
 *     read here unchanged at build time;
 *   - RECORDED: values stated in the M03 report (docs/research/m03/report.md),
 *     restated in RECORD below with their section.
 * loadM03() recomputes each recorded value the tables can reproduce and throws
 * if one disagrees. M03 loaded no car or position telemetry; nothing here is
 * telemetry. Exact official times are carried for battle drivers only, as the
 * M03 figures do; other drivers appear as ranks and exact relative gaps.
 */
import { bool, check, mean, near, num, readCsv, readJson, type Row } from "@/components/lab/data";

const C = "M03";
const R = "research/m03/results/";

/** Values stated in the M03 report, with their section. */
export const RECORD = {
  question: "Which two drivers define each decisive qualifying boundary, and which counted laps established their order?",
  session: "2026 Azerbaijan Grand Prix qualifying",
  /** Report 7.3: the earlier brief's pair for battle C, from final classification positions. */
  brief: { pair: "ANT vs BOR", marginMs: 295 },
  /** Report 7.3: Antonelli's Q1 time (rank 15) and final position; a non-battle driver, shown only as a relative gap. */
  antQ1Ms: 105504,
  antFinal: 16,
  /** Report 3: advancement counts by classified field size. */
  formats: [
    { entrants: 20, q1: 15, q2: 10 },
    { entrants: 22, q1: 16, q2: 10 },
    { entrants: 24, q1: 17, q2: 10 },
  ],
  /** Report 7.4: lap end minus FIA time of day, all 47 official times. */
  setOffset: { min: 0.31, max: 1.3, mean: 0.85 },
  /** Report 2: six clock-anchor estimates agree to 0.045 s; the origin is +/-1 s evidence. */
  clockSpreadS: 0.045,
  /** Report 6: new tests. */
  tests: 90,
} as const;

export type Battle = {
  id: "A" | "B" | "C" | "S1";
  title: string;
  segment: "Q1" | "Q2" | "Q3";
  definition: string;
  a: string;
  b: string;
  teamA: string;
  teamB: string;
  rankA: number;
  rankB: number;
  posA: number;
  posB: number;
  timeA: number;
  timeB: number;
  marginMs: number;
  deltaMs: number;
  lapA: number;
  lapB: number;
  evidence: string;
  status: string;
};

export type BattleLap = {
  battle: Battle["id"];
  role: "A" | "B";
  driver: string;
  team: string;
  segment: string;
  lap: number;
  officialMs: number;
  offsetS: number;
  compound: string;
  tyreLife: number;
  trackStatus: string;
  flags: string;
  steward: string;
};

export type Offset = { segment: string; driver: string; offsetS: number };

export type M03Data = {
  battles: Battle[];
  laps: BattleLap[];
  offsets: Offset[];
  deletions: { driver: string; reason: string; rcLap: number; lap: number; pit: boolean }[];
  audit: { laps: number; bySegment: Record<string, number>; conflicts: number; conflictPit: number; deletedLaps: number };
  /** One entry per lap row, in the audit's order: 0 counted, 1 deleted by race control and flagged by the provider, 2 deleted by race control only. */
  auditMarks: { seg: string; del: 0 | 1 | 2 }[];
  provenance: { fieldsCompared: number; fieldsAgreeing: number; assigned: number; assignedAgree: number; drivers: number; laps: number; rcMessages: number; rcMatched: number; offsets: number[] };
  conditions: { segment: string; air: number; trackMin: number; trackMax: number; yellow: number; red: boolean; sc: boolean; rain: boolean }[];
  entrants: number;
};

const battleId = (s: string) => s.split(":").pop() as Battle["id"];

export function loadM03(): M03Data {
  const rel = `${R}battles.csv`;
  const battles: Battle[] = readCsv(rel).map((r: Row) => ({
    id: battleId(r.battle_id),
    title: r.title,
    segment: r.segment as Battle["segment"],
    definition: r.definition,
    a: r.driver_a,
    b: r.driver_b,
    teamA: r.team_a,
    teamB: r.team_b,
    rankA: num(r, "rank_a", rel),
    rankB: num(r, "rank_b", rel),
    posA: num(r, "official_position_a", rel),
    posB: num(r, "official_position_b", rel),
    timeA: num(r, "time_a_ms", rel),
    timeB: num(r, "time_b_ms", rel),
    marginMs: num(r, "margin_ms", rel),
    deltaMs: num(r, "delta_t_ms", rel),
    lapA: num(r, "lap_number_a", rel),
    lapB: num(r, "lap_number_b", rel),
    evidence: r.lap_evidence,
    status: r.status,
  }));
  const by = Object.fromEntries(battles.map((b) => [b.id, b])) as Record<Battle["id"], Battle>;
  check(C, "battles A, B, C and S1", ["A", "B", "C", "S1"].every((k) => k in by) && battles.length === 4);
  for (const b of battles) {
    check(C, `${b.id} margin = T_B - T_A`, b.marginMs === b.timeB - b.timeA && b.deltaMs === b.timeA - b.timeB && b.marginMs >= 0);
    check(C, `${b.id} confirmed with exact lap time and set time`, b.status === "confirmed" && b.evidence === "exact lap time + official set time");
  }
  // Report 7.2.
  check(C, "A RUS-LEC 837 ms", by.A.a === "RUS" && by.A.b === "LEC" && by.A.marginMs === 837 && by.A.segment === "Q3");
  check(C, "B COL-BEA 92 ms", by.B.a === "COL" && by.B.b === "BEA" && by.B.marginMs === 92 && by.B.rankA === 10 && by.B.rankB === 11);
  check(C, "C LAW-BOR 264 ms", by.C.a === "LAW" && by.C.b === "BOR" && by.C.marginMs === 264 && by.C.rankA === 16 && by.C.rankB === 17);
  check(C, "S1 LEC-PIA 1 ms", by.S1.a === "LEC" && by.S1.b === "PIA" && by.S1.marginMs === 1);
  // Report 7.3: the brief's pair and the 31 ms gap between ANT (Q1 15) and LAW (Q1 16).
  check(C, "brief ANT-BOR 295 ms", by.C.timeB - RECORD.antQ1Ms === RECORD.brief.marginMs);
  check(C, "ANT ahead of LAW in Q1", RECORD.antQ1Ms < by.C.timeA);

  const lrel = `${R}selected_laps.csv`;
  const lapRows = readCsv(lrel);
  const laps: BattleLap[] = lapRows.map((r) => ({
    battle: battleId(r.battle_id),
    role: r.role as "A" | "B",
    driver: r.driver,
    team: r.team,
    segment: r.segment,
    lap: num(r, "provider_lap_number", lrel),
    officialMs: num(r, "official_ms", lrel),
    offsetS: num(r, "set_time_offset_s", lrel),
    compound: r.compound,
    tyreLife: num(r, "tyre_life_laps", lrel),
    trackStatus: r.track_status_decoded,
    flags: r.rc_flags_during_lap,
    steward: r.steward_incidents_during_lap,
  }));
  laps.forEach((lap, i) => {
    const b = by[lap.battle];
    const row = lapRows[i];
    check(C, `${lap.battle}${lap.role} lap time equals the official time`, num(row, "lap_time_ms") === lap.officialMs);
    check(C, `${lap.battle}${lap.role} matches the battle`, lap.officialMs === (lap.role === "A" ? b.timeA : b.timeB) && lap.lap === (lap.role === "A" ? b.lapA : b.lapB));
    check(C, `${lap.battle}${lap.role} counted`, row.selection_status === "matched" && !bool(row.rc_deleted) && !bool(row.provider_deleted));
  });
  check(C, "all selected laps on soft tyres", laps.every((x) => x.compound === "SOFT"));

  const offsets: Offset[] = readCsv(`${R}lap_match_summary.csv`).map((r) => {
    check(C, `${r.segment} ${r.driver} matched and confirmed`, r.status === "matched" && r.set_time_check === "confirmed");
    return { segment: r.segment, driver: r.driver, offsetS: num(r, "set_time_offset_s") };
  });
  const offs = offsets.map((o) => o.offsetS);
  check(C, "47 official times", offsets.length === 47);
  near(C, Math.min(...offs), RECORD.setOffset.min, "smallest set-time offset");
  near(C, Math.max(...offs), RECORD.setOffset.max, "largest set-time offset");
  near(C, mean(offs), RECORD.setOffset.mean, "mean set-time offset");
  const entrants = offsets.filter((o) => o.segment === "Q1").length;
  check(
    C,
    "22 entrants, 15 Q2 times, 10 Q3 times",
    entrants === 22 && offsets.filter((o) => o.segment === "Q2").length === 15 && offsets.filter((o) => o.segment === "Q3").length === 10,
  );

  const deletions = readCsv(`${R}race_control_deletions.csv`).map((r) => ({
    driver: r.driver,
    reason: r.reason,
    rcLap: num(r, "rc_lap"),
    lap: num(r, "lap_number"),
    pit: bool(r.pit),
  }));
  check(C, "22 deletions, race-control lap number = provider + 1", deletions.length === 22 && deletions.every((d) => d.rcLap - d.lap === 1));

  const audit = readCsv(`${R}lap_validity_audit.csv`);
  const bySegment: Record<string, number> = {};
  for (const r of audit) bySegment[r.segment] = (bySegment[r.segment] ?? 0) + 1;
  const conflicts = audit.filter((r) => bool(r.validity_conflict));
  const conflictPit = conflicts.filter((r) => bool(r.pit_in)).length;
  // Report 7.4: 13 laps deleted by race control carry no provider flag; 11 are (PIT) in-laps.
  check(C, "373 laps, 13 conflicts, 11 in-laps", audit.length === 373 && conflicts.length === 13 && conflictPit === 11);
  check(C, "conflicts are race-control deletions without the provider flag", conflicts.every((r) => bool(r.rc_deleted) && !bool(r.provider_deleted)));
  check(C, "no lap flagged by the provider alone", audit.every((r) => !bool(r.provider_deleted) || bool(r.rc_deleted)));
  const auditMarks = audit.map((r) => ({ seg: r.segment, del: (bool(r.rc_deleted) ? (bool(r.provider_deleted) ? 1 : 2) : 0) as 0 | 1 | 2 }));

  type Prov = {
    classification_fields_compared: number;
    classification_fields_agreeing: number;
    segment_assignment_compared: number;
    segment_assignment_agrees_with_fastf1_split: number;
    n_drivers: number;
    n_laps: number;
    rc_deletion_messages: number;
    rc_deletions_matched: number;
    rc_lap_offsets_observed: number[];
    telemetry_loaded: boolean;
    session_clock_anchor_spread_s: number;
  };
  const p = readJson<Prov>(`${R}provenance.json`);
  check(C, "88/88 classification fields", p.classification_fields_compared === 88 && p.classification_fields_agreeing === 88);
  check(C, "373/373 segment assignments", p.segment_assignment_compared === 373 && p.segment_assignment_agrees_with_fastf1_split === 373);
  check(C, "no telemetry loaded", p.telemetry_loaded === false);
  check(C, "22/22 deletions matched", p.rc_deletion_messages === 22 && p.rc_deletions_matched === 22);
  near(C, p.session_clock_anchor_spread_s, RECORD.clockSpreadS, "clock anchor spread");

  const conditions = readCsv(`${R}segment_conditions.csv`).map((r) => ({
    segment: r.segment,
    air: num(r, "air_temp_c_mean"),
    trackMin: num(r, "track_temp_c_min"),
    trackMax: num(r, "track_temp_c_max"),
    yellow: num(r, "track_status_yellow_events"),
    red: bool(r.red_flag),
    sc: bool(r.safety_car_or_vsc),
    rain: bool(r.rainfall_any),
  }));
  check(C, "no rain, red flag, SC or VSC", conditions.every((c) => !c.red && !c.sc && !c.rain));

  return {
    battles,
    laps,
    offsets,
    deletions,
    audit: { laps: audit.length, bySegment, conflicts: conflicts.length, conflictPit, deletedLaps: audit.filter((r) => bool(r.rc_deleted)).length },
    auditMarks,
    provenance: {
      fieldsCompared: p.classification_fields_compared,
      fieldsAgreeing: p.classification_fields_agreeing,
      assigned: p.segment_assignment_compared,
      assignedAgree: p.segment_assignment_agrees_with_fastf1_split,
      drivers: p.n_drivers,
      laps: p.n_laps,
      rcMessages: p.rc_deletion_messages,
      rcMatched: p.rc_deletions_matched,
      offsets: p.rc_lap_offsets_observed,
    },
    conditions,
    entrants,
  };
}
