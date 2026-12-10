/**
 * M07 chapter facts: read at build time from the committed M07 result tables
 * (docs/research/m07/results/ and the Montréal 2024 run) and checked against
 * the values the M07 chapter (research/m07/README.md) and the acceptance
 * protocol state. Throws on any disagreement. Server only.
 *
 * Both rule sets are read: the evidence matrix under amendment A1 (20
 * sessions, the decision figure) and the original frozen-rule matrix (13
 * sessions), which the record keeps unchanged as history. No zone time is
 * read: the backend reports every zone time difference as unresolved.
 */
import { check, near, num, readCsv, readJson, type Row } from "@/components/lab/data";

const R = "research/m07/results";
const CH = "M07";

export const RECORD = {
  question: "Can one backend combine official battles with full corner analysis across seasons?",
  target: 0.9,
  // README, Hockenheim 2019: rebuilt without the two spiked calibration laps, against the published length.
  hockenheim: { rebuiltM: 4573.1, publishedKm: 4.574, tolerance: 0.02, badLaps: "KUB lap 10 and HUL lap 5" },
  // README, verification table (values the committed tables do not carry).
  carNumbers: { values: 16461, files: 410, sourceForms: 272 },
  m04Tables: 8,
  tests: 539,
} as const;

export type Status = "complete" | "limited" | "rejected";

/** One battle, as the evidence matrix records it under one rule set. */
export type Battle = {
  session: string;
  battle: "A" | "B" | "C";
  segment: string;
  a: string;
  lapA: number;
  b: string;
  lapB: number;
  marginMs: number;
  status: Status;
  eligible: boolean;
  /** Ineligibility conditions that fail (E3 telemetry, E4 metadata), empty when eligible. */
  fails: string[];
  /** Reasons, as words (never the internal code). */
  reasons: string[];
  context: string[];
  fia: string;
  setTime: [number, number];
  /** Longest retained-sample gap per lap; null only for a battle rejected before it was measured. */
  gap: [number, number] | null;
};

export type Session = { key: string; label: string; prospective: boolean; a1: Battle[]; original: Battle[] | null };

export type M07Data = {
  sessions: Session[];
  a1: { all: Rate; original13: Rate; prospective: Rate };
  original: Rate;
  counts: { complete: number; limited: number; rejected: number; analysed: number; eligible: number; e3: number; e4: number };
  fia: { sessions: number; fields: number; agree: number; melbourneDrivers: number; driverFields: number; boundaryDisagree: number };
  setTimeMax: number;
  laps: number;
  parity: number;
  hockenheim: { battle: string; refM: number; calM: number }[];
  regression: number[];
  tie: { code: string; team: string; lap: number; ms: number; set: string; s: [number, number, number] }[];
  canadaFields: number;
};

type Rate = { complete: number; eligible: number; rate: number };

/** Reason and context codes, written out. An unknown code fails the build rather than reach the page. */
const WORDS: Record<string, string> = {
  telemetry_gaps: "Telemetry gap",
  partial_coverage: "Partial coverage",
  reference_profile_filled: "Reference profile filled",
  markers_unavailable: "No circuit markers",
  deletion_evidence_conflict: "Unmatched deletion",
  reference_divergent: "Reference length check failed",
  segment_interrupted: "Red flag in the segment",
  wet_tyres: "Wet-weather tyres",
  yellow_flag_exposure: "Yellow flag on the lap",
  red_flag_context: "Red flag in the session",
  wet_conditions: "Wet conditions",
  yellow_flag_regions: "Yellow flag zones marked",
};
const word = (code: string) => {
  const w = WORDS[code];
  if (!w) throw new Error(`${CH}: unknown reason code ${code}`);
  return w;
};

/** "code: detail || code: detail" to readable sentences, codes replaced by words. */
function reasons(explanation: string): string[] {
  if (!explanation.trim()) return [];
  return explanation.split(" || ").map((part) => {
    const k = part.indexOf(": ");
    const code = k > 0 ? part.slice(0, k) : part;
    const rest = k > 0 ? part.slice(k + 2) : "";
    const text = rest ? `${word(code)}: ${rest}` : word(code);
    check(CH, `no file name in a reason: ${text}`, !/\.(csv|py|png|json)\b/.test(text) && !text.includes("—"));
    return text;
  });
}

const label = (r: Row) => `${r.location} ${r.year}`;

function battle(r: Row): Battle {
  const fails = (["E3", "E4"] as const).filter((e) => r[e] !== "True");
  check(CH, `${label(r)} ${r.battle} E1, E2`, r.E1 === "True" && r.E2 === "True");
  check(CH, `${label(r)} ${r.battle} eligibility`, (r.eligible === "True") === (fails.length === 0));
  check(CH, `${label(r)} ${r.battle} unexplained`, !r.unexplained);
  const status = r.status as Status;
  check(CH, `${label(r)} ${r.battle} status`, ["complete", "limited", "rejected"].includes(status));
  const noGap = !r.max_gap_a_s.trim() && !r.max_gap_b_s.trim();
  check(CH, `${label(r)} ${r.battle} gap missing only when rejected at the reference check`, !noGap || (status === "rejected" && r.explanation.startsWith("reference_divergent")));
  const fia =
    r.fia_session === "agree"
      ? `agrees, ${r.fia_fields_compared} fields`
      : `differs on ${r.fia_session_disagreements} drivers with no time; the FIA document is used`;
  return {
    session: label(r),
    battle: r.battle as Battle["battle"],
    segment: r.segment,
    a: r.driver_a,
    lapA: num(r, "lap_a"),
    b: r.driver_b,
    lapB: num(r, "lap_b"),
    marginMs: num(r, "margin_ms"),
    status,
    eligible: r.eligible === "True",
    fails,
    reasons: reasons(r.explanation),
    context: r.environmental ? r.environmental.split(" | ").map(word) : [],
    fia,
    setTime: [num(r, "set_time_offset_a_s"), num(r, "set_time_offset_b_s")],
    gap: noGap ? null : [num(r, "max_gap_a_s"), num(r, "max_gap_b_s")],
  };
}

function rate(rows: Battle[]): Rate {
  const el = rows.filter((b) => b.eligible);
  const c = el.filter((b) => b.status === "complete").length;
  return { complete: c, eligible: el.length, rate: c / el.length };
}

export function loadM07(): M07Data {
  const m = readCsv(`${R}/evidence_matrix.csv`);
  const o = readCsv(`${R}/evidence_matrix_original.csv`);
  check(CH, "60 battles, 39 under the original rules", m.length === 60 && o.length === 39);

  const all = m.map(battle);
  const orig = o.map(battle);

  // Sessions in the record's order: the original 13, then the 7 opened later.
  const keys = [...new Set(m.map(label))];
  check(CH, "20 sessions", keys.length === 20);
  const sessions: Session[] = keys.map((key) => {
    const rows = m.filter((r) => label(r) === key);
    const prospective = rows[0].role.startsWith("prospective");
    const a1 = all.filter((b) => b.session === key);
    const og = orig.filter((b) => b.session === key);
    check(CH, `${key}: three battles`, a1.length === 3 && (prospective ? og.length === 0 : og.length === 3));
    // The same battles, laps and margins under both rule sets.
    og.forEach((b, i) => check(CH, `${key} ${b.battle} same battle`, b.battle === a1[i].battle && b.a === a1[i].a && b.lapB === a1[i].lapB && b.marginMs === a1[i].marginMs));
    return { key, label: key, prospective, a1, original: prospective ? null : og };
  });
  check(CH, "13 original, then 7 prospective", sessions.slice(0, 13).every((x) => !x.prospective) && sessions.slice(13).every((x) => x.prospective));

  /* ---- acceptance figures (README, acceptance protocol section 4 and A1) */
  type Fig = { complete: number; limited: number; rejected: number; battles_analysed: number; eligible_E1_to_E4: number; complete_among_eligible: number; primary_rate: number; unexplained_failures: number; ineligible_by_condition: Record<string, number> };
  const af = readJson<{ all_sessions: Fig; original_13_under_A1: Fig; prospective: Fig }>(`${R}/acceptance_figures.json`);
  const ao = readJson<Fig>(`${R}/acceptance_figures_original.json`);
  const a1All = rate(all);
  const a1Orig = rate(sessions.filter((x) => !x.prospective).flatMap((x) => x.a1));
  const a1Pro = rate(sessions.filter((x) => x.prospective).flatMap((x) => x.a1));
  const original = rate(orig);
  check(CH, "A1, all: 36 of 41", a1All.complete === 36 && a1All.eligible === 41 && af.all_sessions.complete_among_eligible === 36 && af.all_sessions.eligible_E1_to_E4 === 41);
  check(CH, "A1, original 13: 21 of 22", a1Orig.complete === 21 && a1Orig.eligible === 22 && af.original_13_under_A1.complete_among_eligible === 21);
  check(CH, "A1, prospective: 15 of 19", a1Pro.complete === 15 && a1Pro.eligible === 19 && af.prospective.complete_among_eligible === 15);
  check(CH, "original rules: 16 of 22", original.complete === 16 && original.eligible === 22 && ao.complete_among_eligible === 16);
  near(CH, a1All.rate * 100, 87.8, "decision figure");
  near(CH, a1Orig.rate * 100, 95.5, "retrospective figure");
  near(CH, a1Pro.rate * 100, 78.9, "prospective figure");
  near(CH, original.rate * 100, 72.7, "original figure");
  near(CH, (a1All.rate - original.rate) * 100, 15.1, "the 15.1-point difference");
  // The README's 22.8 points is 95.5 - 72.7, a difference of rounded rates; unrounded it is 22.7
  // (5 of 22). The page prints neither; this checks the README's arithmetic.
  near(CH, Math.round(a1Orig.rate * 1000) / 10 - Math.round(original.rate * 1000) / 10, 22.8, "the 22.8-point retrospective difference");
  check(CH, "no unexplained failure", [af.all_sessions, af.original_13_under_A1, af.prospective, ao].every((f) => f.unexplained_failures === 0));

  const count = (s: Status) => all.filter((b) => b.status === s).length;
  const counts = {
    complete: count("complete"),
    limited: count("limited"),
    rejected: count("rejected"),
    analysed: count("complete") + count("limited"),
    eligible: all.filter((b) => b.eligible).length,
    e3: all.filter((b) => b.fails.includes("E3")).length,
    e4: all.filter((b) => b.fails.includes("E4")).length,
  };
  check(CH, "36 complete, 21 limited, 3 rejected, 57 analysed", counts.complete === 36 && counts.limited === 21 && counts.rejected === 3 && af.all_sessions.battles_analysed === 57);
  check(CH, "ineligible: 16 telemetry, 3 metadata", counts.e3 === af.all_sessions.ineligible_by_condition.E3 && counts.e4 === af.all_sessions.ineligible_by_condition.E4 && counts.e3 === 16 && counts.e4 === 3);

  /* ---- the five eligible battles that are not complete (README) */
  const short = all.filter((b) => b.eligible && b.status !== "complete");
  check(CH, "five eligible battles not complete", short.length === 5);
  const hock = m
    .filter((r) => r.location === "Hockenheim")
    .map((r) => {
      const x = /reference length ([\d.]+) m vs median calibration path ([\d.]+) m/.exec(r.explanation);
      if (!x) throw new Error(`${CH}: Hockenheim ${r.battle} reason not parsed`);
      return { battle: r.battle, refM: Number(x[1]), calM: Number(x[2]) };
    });
  check(CH, "Hockenheim: three references, 5,068.8 / 5,175.7 / 5,005.5 m", hock.map((h) => h.refM).join() === "5068.8,5175.7,5005.5");
  check(CH, "Hockenheim ratios 1.10 to 1.14", hock.every((h) => h.refM / h.calM > 1.1 && h.refM / h.calM < 1.15));
  near(CH, RECORD.hockenheim.rebuiltM / hock[0].calM, 1.009, "rebuilt reference ratio");

  /* ---- verification (README) */
  const bySession = new Map(m.map((r) => [label(r), r]));
  const fia = {
    sessions: bySession.size,
    fields: [...bySession.values()].reduce((p, r) => p + num(r, "fia_fields_compared"), 0),
    agree: [...bySession.values()].filter((r) => r.fia_session === "agree").length,
    melbourneDrivers: num(bySession.get("Melbourne 2026")!, "fia_session_disagreements"),
    driverFields: m.reduce((p, r) => p + num(r, "fia_battle_driver_fields"), 0),
    boundaryDisagree: m.reduce((p, r) => p + num(r, "fia_boundary_disagreements") + num(r, "fia_battle_driver_disagreements"), 0),
  };
  check(CH, "FIA: 20 sessions, 2,457 fields, 19 agree, Melbourne 3", fia.fields === 2457 && fia.agree === 19 && fia.melbourneDrivers === 3 && fia.boundaryDisagree === 0);
  const offs = m.flatMap((r) => [num(r, "set_time_offset_a_s"), num(r, "set_time_offset_b_s")]);
  check(CH, "120 deciding laps confirmed", offs.length === 120 && m.every((r) => r.set_time_check_a === "confirmed" && r.set_time_check_b === "confirmed"));
  const setTimeMax = Math.max(...offs.map(Math.abs));
  near(CH, setTimeMax, 1.3, "largest set-time difference");
  const par = readCsv(`${R}/parity.csv`);
  check(
    CH,
    "parity: each battle alone reproduces the all-battle run",
    par.length > 0 && par.every((r) => r.status_all === r.status_alone && r.reasons_equal === "True" && Object.entries(r).every(([k, v]) => ["session", "battle", "status_all", "status_alone", "reasons_equal"].includes(k) || v === "identical")),
  );
  const regression = all.filter((b) => b.session === "Baku 2026").map((b) => b.marginMs);
  check(CH, "M03 regression: 837, 92, 264 ms", regression.join() === "837,92,264");

  /* ---- the Canada 2024 tie (README) */
  const sel = readCsv("research/m07/runs/montreal-2024/selected_laps.csv").filter((r) => r.category === "A");
  const tie = sel.map((r) => ({
    code: r.driver,
    team: r.team,
    lap: num(r, "provider_lap_number"),
    ms: num(r, "official_ms"),
    set: r.official_set_utc.slice(11, 19),
    s: [num(r, "sector1_ms"), num(r, "sector2_ms"), num(r, "sector3_ms")] as [number, number, number],
  }));
  check(CH, "Canada 2024: RUS lap 22 and VER lap 26, both 72,000 ms", tie.length === 2 && tie[0].code === "RUS" && tie[0].lap === 22 && tie[1].code === "VER" && tie[1].lap === 26 && tie.every((t) => t.ms === 72000));
  check(CH, "Canada 2024: set 20:53:17 and 21:00:25", tie[0].set === "20:53:17" && tie[1].set === "21:00:25");
  check(CH, "Canada 2024: sectors sum to the lap", tie.every((t) => t.s[0] + t.s[1] + t.s[2] === t.ms));
  check(CH, "Canada 2024: VER 136 ms faster in S1, RUS 189 in S2", tie[0].s[0] - tie[1].s[0] === 136 && tie[1].s[1] - tie[0].s[1] === 189);
  const canadaFields = num(bySession.get("Montréal 2024")!, "fia_fields_compared");
  check(CH, "Canada 2024: 120 fields", canadaFields === 120);

  return {
    sessions,
    a1: { all: a1All, original13: a1Orig, prospective: a1Pro },
    original,
    counts,
    fia,
    setTimeMax,
    laps: offs.length,
    parity: par.length,
    hockenheim: hock,
    regression,
    tie,
    canadaFields,
  };
}
