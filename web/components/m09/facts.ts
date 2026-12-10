/**
 * M09 facts, read on the server from the committed M09 result tables
 * (docs/research/m09/results/), unchanged. Every value the chapter prints is
 * either read here or kept in RECORD with a check against the tables, so the
 * build fails if a table stops reproducing what research/m09/README.md and
 * docs/research/m09/README.md state.
 *
 * Evidence levels follow scripts/m09_figures.py exactly (publication policy
 * v2.0): a deciding-lap comparison is Measured when all four registration
 * methods agree on a direction with a gate eligibility of at least
 * conditional, or agree that no difference exceeds the resolution;
 * Exploratory when the direction holds under some methods only; Unavailable
 * when the measurement failed its checks or no method gives a paired value.
 * A repeated-lap separation with a gated eligibility is Supported.
 */
import { fmt } from "@/components/m02/model";
import { check, near, num, numOrNull, readCsv, readJson, type Row } from "@/components/lab/data";
import { DESCRIPTORS, EVENTS, MEASURE, OUTCOMES, REG_METHODS, isEvent, type CohortVerdict, type Descriptor, type EventName, type Level, type Outcome, type RegMethod } from "./kinds";

export type { CohortVerdict, Descriptor, EventName, Level, Outcome, RegMethod };

const CH = "M09";
const R = "research/m09/results";

/** Values the chapter states that no single table carries, each checked below or by the record it cites. */
export const RECORD = {
  question: "What do braking, corner speed, throttle and gear say about decisive battles across sessions?",
  amendments: 4,
  amendmentsAfterResults: 3,
  bootstrap: 10000,
} as const;

/** The panel in its frozen acquisition order, with the ledger's era, novelty and character (dataset-ledger.md). */
const LEDGER: Record<string, { slot: string; label: string; era: string; novelty: string; character: string }> = {
  "2020_Tuscan_Grand_Prix": { slot: "P1", label: "Mugello 2020", era: "2018–2021", novelty: "new venue", character: "high-speed, permanent, elevation" },
  "2024_Bahrain_Grand_Prix": { slot: "P2", label: "Sakhir 2024", era: "2022–2025", novelty: "new configuration", character: "heavy braking, long straights" },
  "2026_Spanish_Grand_Prix": { slot: "P3", label: "Madrid 2026", era: "2026", novelty: "new venue", character: "street hybrid, low to medium speed" },
  "2024_Singapore_Grand_Prix": { slot: "P4", label: "Marina Bay 2024", era: "2022–2025", novelty: "studied in 2026", character: "low-speed street" },
  "2021_Saudi_Arabian_Grand_Prix": { slot: "P5", label: "Jeddah 2021", era: "2018–2021", novelty: "studied in 2025", character: "high-speed street" },
  "2021_Mexico_City_Grand_Prix": { slot: "P6", label: "Mexico City 2021", era: "2018–2021", novelty: "studied in 2026", character: "stadium section, altitude" },
};

const BATTLE_TEXT: Record<string, string> = { A: "pole", B: "Q3 cut", C: "Q2 cut" };
const GATED = ["supported", "conditional"];

export type Session = { key: string; slot: string; label: string; era: string; novelty: string; character: string; laps: number; timedLaps: number };
export type Battle = {
  key: string;
  session: string;
  sessionLabel: string;
  battle: "A" | "B" | "C";
  name: string;
  status: string;
  a: { driver: string; lap: number };
  b: { driver: string; lap: number };
  marginMs: number;
  outcomes: Record<Outcome, number>;
  notCompared: number;
  cohort: { status: string; nA: number; nB: number; judged: number; separating: number };
};
export type Entry = { quantity: Descriptor; short: string; label: string; level: Level; text: string; outcome: string };
export type Bracket = { event: EventName; role: "A" | "B"; method: RegMethod; lo: number; hi: number };
export type AnatomyZone = { zone: string; entries: Entry[]; brackets: Bracket[] };
export type CohortCell = { zone: number; descriptor: Descriptor; verdict: CohortVerdict; direction: number; delta: number | null; nA: number | null; nB: number | null; level: "Supported" | "Exploratory" | null };
export type CohortGrid = { key: string; zones: number[]; cells: CohortCell[] };
export type Hypothesis = { id: "H1" | "H2" | "H3"; verdict: string; estimate: number | null; lo: number | null; hi: number | null; clusters: number; n1: number; n0: number; p1: number; p0: number };

export type M09Data = {
  sessions: Session[];
  fallback: { failed: string; reason: string; used: string };
  battles: Battle[];
  totals: { rows: number; compared: number; robust: number; robustSpeeds: number; robustLocations: number; robustGears: number; notCompared: number; derived: number; absent: number; outcomes: Record<Outcome, number> };
  cohorts: { complete: number; limited: number; unsupported: number; judged: number; separating: number; tooFew: number; locationSeparations: number };
  grids: CohortGrid[];
  anatomy: { battle: Battle; aTime: string; bTime: string; zones: AnatomyZone[] };
  hyp: Hypothesis[];
  h1: { robustRepeats: number; gearRepeats: number; locationItems: number; locationRepeats: number; withinItems: number; sensitiveRate: number };
  h2: { lowNarrow: number; highNarrow: number; wideLow: number; wideHigh: number };
  claims: { n: number; conditional: number; exploratory: number };
};

const lapTime = (ms: number) => {
  const m = Math.floor(ms / 60000);
  const s = (ms - m * 60000) / 1000;
  return `${m}:${s.toFixed(3).padStart(6, "0")}`;
};

/** Port of scripts/m09_figures.py deciding_lap_level and deciding_lap_entry. */
function entry(r: Row): Entry {
  const q = r.quantity as Descriptor;
  const M = MEASURE[q];
  const paired = REG_METHODS.some((k) => numOrNull(r, `delta_${k}`) !== null);
  const comp = r.comparison;
  const level: Level =
    r.measurement_status === "disqualified" || !paired
      ? "Unavailable"
      : comp === "within_resolution" || (comp === "robust" && GATED.includes(r.eligibility))
        ? "Measured"
        : "Exploratory";
  const dec = M.unit === "gear" ? 0 : 1;
  const lo = numOrNull(r, "delta_low");
  const hi = numOrNull(r, "delta_high");
  const delta = numOrNull(r, "delta");
  const has = lo !== null && hi !== null;
  const rng = has ? `[${fmt.signed(lo, dec)}, ${fmt.signed(hi, dec)}]` : "";
  let text: string;
  if (level === "Unavailable") {
    text = paired || r.measurement_status === "disqualified" ? "withheld (measurement failed its checks)" : "withheld (no paired value under any method)";
  } else if (comp === "within_resolution") {
    text = has && lo <= 0 && 0 <= hi ? `no resolved difference ${rng} ${M.unit}` : `no difference beyond the ${M.resolution} ${M.unit} resolution`;
  } else if (comp === "robust" && level === "Measured") {
    text = delta !== null ? `${fmt.signed(delta, dec)} ${M.unit} ${rng}` : `${rng} ${M.unit}`;
  } else if (comp === "reversed") {
    text = `direction differs between methods ${rng} ${M.unit}`;
  } else {
    const why = comp === "alignment_sensitive" ? "resolved under some methods only" : comp === "unsupported" ? "a method has no value" : "gate: exploratory";
    text = `${rng} ${M.unit} (${why})`.trim();
  }
  return {
    quantity: q,
    short: q === "min_speed_kmh" ? "Minimum sampled speed" : M.short,
    label: q === "min_speed_kmh" ? `${M.label} (sampled minima)` : M.label,
    level,
    text,
    outcome: comp ? comp.replace(/_/g, " ") : "not compared",
  };
}

export function loadM09(): M09Data {
  /* ---- the panel, in its frozen order; P6 fell back from 2019 to 2021 */
  const acq = readCsv(`${R}/acquisition.csv`);
  const acquired = acq.filter((r) => r.outcome === "acquired");
  check(CH, "six sessions acquired in the ledger's order", acquired.map((r) => r.session).join() === Object.keys(LEDGER).join());
  const sessions: Session[] = acquired.map((r) => ({ key: r.session, ...LEDGER[r.session], laps: num(r, "laps"), timedLaps: num(r, "timed_laps") }));
  const failed = acq.find((r) => r.outcome === "failed")!;
  const anchors = /clock anchors disagree by ([\d.]+) s/.exec(failed.detail);
  check(CH, "Mexico City 2019 failed on its session clock, the 2021 fallback used", failed.session === "2019_Mexican_Grand_Prix" && failed.slot === "P6" && anchors !== null);
  const fallback = { failed: "Mexico City 2019", reason: `its session clock anchors disagreed by ${anchors![1]} s`, used: "Mexico City 2021" };

  /* ---- battles: status, deciding laps, official margins, deciding-lap outcomes */
  const battles: Battle[] = [];
  const pairs: Row[] = [];
  const cohortRows: Row[] = [];
  const grids: CohortGrid[] = [];
  let anatomy: M09Data["anatomy"] | null = null;
  for (const s of sessions) {
    type Summary = {
      battles: Record<
        string,
        {
          title: string;
          status: string;
          keys: { A: [string, number]; B: [string, number] };
          pair: Record<string, number>;
          cohort: { status: string; eligible_laps: Record<string, number>; verdicts: Record<string, number> };
        }
      >;
    };
    type Manifest = { battles: { battle: string; deciding_laps: { A: { official_ms: number }; B: { official_ms: number } }; official: { margin_ms: number } }[] };
    const sum = readJson<Summary>(`${R}/sessions/${s.key}/summary.json`);
    const man = readJson<Manifest>(`${R}/sessions/${s.key}/manifest.json`);
    for (const id of ["A", "B", "C"] as const) {
      const b = sum.battles[id];
      const mb = man.battles.find((x) => x.battle === id)!;
      const pp = readCsv(`${R}/sessions/${s.key}/${id}/phase_pair.csv`);
      pairs.push(...pp.map((r) => ({ ...r, _key: `${s.key}-${id}` })));
      const outcomes = Object.fromEntries(OUTCOMES.map((o) => [o, pp.filter((r) => r.comparison === o).length])) as Record<Outcome, number>;
      const notCompared = pp.filter((r) => !r.comparison).length;
      check(CH, `${s.label} ${id}: outcomes match the session summary`, OUTCOMES.every((o) => (b.pair[o] ?? 0) === outcomes[o]) && (b.pair[""] ?? 0) === notCompared);
      const [da, la] = b.keys.A;
      const [db, lb] = b.keys.B;
      const nA = b.cohort.eligible_laps[da];
      const nB = b.cohort.eligible_laps[db];
      let judged = 0;
      let separating = 0;
      if (b.cohort.status !== "unsupported") {
        const cv = readCsv(`${R}/sessions/${s.key}/${id}/cohort_verdicts.csv`);
        cohortRows.push(...cv);
        check(CH, `${s.label} ${id}: every cohort descriptor is a known measure`, cv.every((r) => (DESCRIPTORS as readonly string[]).includes(r.descriptor)));
        const cells: CohortCell[] = cv.map((r) => {
          const verdict = r.verdict as CohortVerdict;
          return {
            zone: num(r, "zone_id"),
            descriptor: r.descriptor as Descriptor,
            verdict,
            // A contrast with too few laps is not judged and carries no direction.
            direction: verdict === "too few laps" ? 0 : num(r, "direction"),
            delta: verdict === "too few laps" ? null : numOrNull(r, "delta"),
            nA: numOrNull(r, "n_a"),
            nB: numOrNull(r, "n_b"),
            level: verdict === "exceeds" ? (GATED.includes(r.eligibility) ? "Supported" : "Exploratory") : null,
          };
        });
        judged = cells.filter((c) => c.verdict !== "too few laps").length;
        separating = cells.filter((c) => c.verdict === "exceeds").length;
        check(CH, `${s.label} ${id}: cohort verdicts match the session summary`, separating === (b.cohort.verdicts.exceeds ?? 0) && judged - separating === (b.cohort.verdicts.overlapping ?? 0));
        grids.push({ key: `${s.key}-${id}`, zones: [...new Set(cells.map((c) => c.zone))].sort((x, y) => x - y), cells });
      } else {
        check(CH, `${s.label} ${id}: an unsupported cohort has a driver below three eligible laps`, Math.min(nA, nB) < 3);
      }
      const battle: Battle = {
        key: `${s.key}-${id}`,
        session: s.key,
        sessionLabel: s.label,
        battle: id,
        name: BATTLE_TEXT[id],
        status: b.status,
        a: { driver: da, lap: la },
        b: { driver: db, lap: lb },
        marginMs: mb.official.margin_ms,
        outcomes,
        notCompared,
        cohort: { status: b.cohort.status, nA, nB, judged, separating },
      };
      battles.push(battle);

      /* ---- the showcase: Mugello 2020 pole battle, fixed by rule (A1.5) before any panel data existed */
      if (s.key === "2020_Tuscan_Grand_Prix" && id === "A") {
        const laps = readCsv(`${R}/sessions/${s.key}/${id}/phase_laps.csv`);
        const zoneNames = [...new Set(pp.map((r) => r.zone))];
        const zones: AnatomyZone[] = zoneNames.map((z) => {
          const entries = pp.filter((r) => r.zone === z && r.observation === "measured").map(entry);
          const brackets: Bracket[] = [];
          for (const r of laps.filter((x) => x.zone === z && isEvent(x.quantity))) {
            const role = r.driver === da && num(r, "lap") === la ? "A" : r.driver === db && num(r, "lap") === lb ? "B" : null;
            if (!role) continue;
            for (const m of REG_METHODS) {
              const lo = numOrNull(r, `low_${m}`);
              const hi = numOrNull(r, `high_${m}`);
              if (lo !== null && hi !== null) brackets.push({ event: r.quantity as EventName, role, method: m, lo, hi });
            }
          }
          return { zone: z, entries, brackets };
        });
        anatomy = { battle, aTime: lapTime(mb.deciding_laps.A.official_ms), bTime: lapTime(mb.deciding_laps.B.official_ms), zones };
      }
    }
  }
  check(CH, "18 battles, all limited", battles.length === 18 && battles.every((b) => b.status === "limited"));

  /* ---- deciding-lap totals (README: 559 of 2,250; 396 speeds, 107 locations, 56 gears; 367 not compared) */
  const compared = pairs.filter((r) => r.comparison);
  const robust = compared.filter((r) => r.comparison === "robust");
  const totals = {
    rows: pairs.length,
    compared: compared.length,
    robust: robust.length,
    robustSpeeds: robust.filter((r) => r.use === "speed_at_station" || r.use === "minimum_speed").length,
    robustLocations: robust.filter((r) => r.use === "event_location").length,
    robustGears: robust.filter((r) => r.use === "gear_at_station").length,
    notCompared: pairs.length - compared.length,
    derived: pairs.filter((r) => !r.comparison && !r.use).length,
    absent: pairs.filter((r) => !r.comparison && r.use).length,
    outcomes: Object.fromEntries(OUTCOMES.map((o) => [o, compared.filter((r) => r.comparison === o).length])) as Record<Outcome, number>,
  };
  check(CH, "559 of 2,250 deciding-lap comparisons robust", totals.rows === 2250 && totals.robust === 559);
  check(CH, "396 speeds, 107 locations, 56 gears", totals.robustSpeeds === 396 && totals.robustLocations === 107 && totals.robustGears === 56);
  check(CH, "367 not compared: 300 model-derived, 67 absent events", totals.notCompared === 367 && totals.derived === 300 && totals.absent === 67);

  /* ---- cohorts (README: 1 complete, 10 limited, 7 unsupported; 76 of 1,128 separate; no location separates) */
  const cs = (st: string) => battles.filter((b) => b.cohort.status === st).length;
  const cohorts = {
    complete: cs("complete"),
    limited: cs("limited"),
    unsupported: cs("unsupported"),
    judged: battles.reduce((p, b) => p + b.cohort.judged, 0),
    separating: battles.reduce((p, b) => p + b.cohort.separating, 0),
    tooFew: cohortRows.filter((r) => r.verdict === "too few laps").length,
    locationSeparations: cohortRows.filter((r) => r.verdict === "exceeds" && isEvent(r.descriptor)).length,
  };
  check(CH, "1 complete, 10 limited, 7 unsupported cohorts", cohorts.complete === 1 && cohorts.limited === 10 && cohorts.unsupported === 7);
  check(CH, "Madrid 2026 pole battle is the complete cohort", battles.find((b) => b.cohort.status === "complete")!.key === "2026_Spanish_Grand_Prix-A");
  check(CH, "76 of 1,128 judged cohort contrasts separate", cohorts.judged === 1128 && cohorts.separating === 76);
  check(CH, "no braking, lift, pickup, full-throttle or minimum-speed location separates", cohorts.locationSeparations === 0);
  check(CH, "every separation is conditional, so Supported", grids.every((g) => g.cells.every((c) => c.verdict !== "exceeds" || c.level === "Supported")));

  /* ---- the showcase zone, as Figure C and the README state it */
  if (!anatomy) throw new Error("M09: the Mugello pole battle was not read");
  const z1 = anatomy.zones.find((z) => z.zone === "Z1")!;
  check(CH, "Mugello: HAM lap 10 1:15.144 against BOT lap 8 1:15.203, 59 ms", anatomy.battle.a.driver === "HAM" && anatomy.battle.a.lap === 10 && anatomy.battle.b.driver === "BOT" && anatomy.battle.b.lap === 8 && anatomy.aTime === "1:15.144" && anatomy.bTime === "1:15.203" && anatomy.battle.marginMs === 59);
  check(CH, "Z1: 13 comparisons, 3 Measured differences, 9 within resolution, 1 Exploratory", z1.entries.length === 13 && z1.entries.filter((e) => e.outcome === "robust" && e.level === "Measured").length === 3 && z1.entries.filter((e) => e.outcome === "within resolution").length === 9 && z1.entries.filter((e) => e.level === "Exploratory").length === 1);
  const z1t = (q: Descriptor) => z1.entries.find((e) => e.quantity === q)!.text;
  check(CH, "Z1 minimum speed +7.0 km/h [+7.0, +7.6]", z1t("min_speed_kmh") === "+7.0 km/h [+7.0, +7.6]");
  check(CH, "Z1 full throttle +26.5 m [+12.4, +39.0]", z1t("full_throttle") === "+26.5 m [+12.4, +39.0]");
  check(CH, "Z1 exit speed −3.9 km/h [−3.9, −3.2]", z1t("exit_ref_speed_kmh") === "−3.9 km/h [−3.9, −3.2]");
  check(CH, "Z1 braking onset unresolved [−25.8, +15.0] m", z1t("brake_on") === "no resolved difference [−25.8, +15.0] m");
  check(CH, "every Z1 event has four brackets for each lap", EVENTS.every((e) => z1.brackets.filter((b) => b.event === e).length === 8));

  /* ---- hypotheses (README table) */
  type H = { verdict: string; estimate: number | null; low: number | null; high: number | null; n_clusters: number; n_class1: number; n_class0: number; p_class1: number; p_class0: number };
  const hj = readJson<{ results: Record<"H1" | "H2" | "H3", H> }>(`${R}/hypotheses.json`);
  const hyp: Hypothesis[] = (["H1", "H2", "H3"] as const).map((id) => {
    const h = hj.results[id];
    return { id, verdict: h.verdict, estimate: h.estimate, lo: h.low, hi: h.high, clusters: h.n_clusters, n1: h.n_class1, n0: h.n_class0, p1: h.p_class1, p0: h.p_class0 };
  });
  const [H1, H2, H3] = hyp;
  check(CH, "H1 PASS +0.208 [+0.132, +0.275], 338 against 708, 11 battles", H1.verdict === "PASS" && H1.n1 === 338 && H1.n0 === 708 && H1.clusters === 11);
  near(CH, H1.estimate!, 0.208, "H1 estimate");
  near(CH, H1.lo!, 0.132, "H1 low");
  near(CH, H1.hi!, 0.275, "H1 high");
  check(CH, "H2 PASS, 2,604 against 2,616, 6 sessions", H2.verdict === "PASS" && H2.n1 === 2604 && H2.n0 === 2616 && H2.clusters === 6);
  near(CH, H2.estimate!, 0.344, "H2 estimate");
  near(CH, H2.lo!, 0.231, "H2 low");
  near(CH, H2.hi!, 0.43, "H2 high");
  check(CH, "H3 NOT EVALUABLE, 3 against 47", H3.verdict === "NOT EVALUABLE" && H3.n1 === 3 && H3.n0 === 47 && H3.estimate === null);

  /* ---- H1 strata (README caveats: 30 of 74 robust repeats are gears; 2 of 462 location items repeat; 558 within resolution; 2.7 %) */
  const s1 = readCsv(`${R}/h1_strata.csv`).filter((r) => r.stratum === "quantity x alignment");
  const items = (f: (r: Row) => boolean) => s1.filter(f).reduce((p, r) => p + num(r, "items"), 0);
  const hits = (f: (r: Row) => boolean) => s1.filter(f).reduce((p, r) => p + num(r, "outcome"), 0);
  const isRobust = (r: Row) => r.comparison === "robust";
  const isSensitive = (r: Row) => r.comparison === "alignment_sensitive";
  const isGear = (r: Row) => r.quantity === "approach_ref_gear" || r.quantity === "gear_at_min";
  const isLoc = (r: Row) => isEvent(r.quantity);
  const h1 = {
    robustRepeats: hits(isRobust),
    gearRepeats: hits((r) => isRobust(r) && isGear(r)),
    locationItems: items(isLoc),
    locationRepeats: hits(isLoc),
    withinItems: items((r) => r.comparison === "within_resolution"),
    sensitiveRate: hits(isSensitive) / items(isSensitive),
  };
  check(CH, "the strata cover H1's items", items(isRobust) === H1.n1 && items(() => true) === H1.n1 + H1.n0);
  check(CH, "30 of 74 robust repeats are gears", h1.robustRepeats === 74 && h1.gearRepeats === 30);
  check(CH, "2 of 462 location items repeat", h1.locationItems === 462 && h1.locationRepeats === 2);
  check(CH, "558 of 708 not-robust items are within resolution", h1.withinItems === 558);
  near(CH, h1.sensitiveRate * 100, 2.7, "alignment-sensitive repeat rate, %");
  near(CH, H1.p1 * 100, 21.9, "robust repeat rate, %");

  /* ---- H2 strata (README: within each band up to 20 m low speed disagrees more; above 20 m neither) */
  const s2 = readCsv(`${R}/h2_strata.csv`).filter((r) => r.stratum === "bracket width x speed class");
  const rate = (w: string, low: boolean) => num(s2.find((r) => r.width_bin === w && r.speed_class.startsWith(low ? "low" : "high"))!, "rate");
  const h2 = { lowNarrow: rate("(-0.001, 10.0]", true), highNarrow: rate("(-0.001, 10.0]", false), wideLow: rate("(20.0, inf]", true), wideHigh: rate("(20.0, inf]", false) };
  check(CH, "low speed disagrees more in every band up to 20 m", ["(-0.001, 10.0]", "(10.0, 15.0]", "(15.0, 20.0]"].every((w) => rate(w, true) > rate(w, false)));
  check(CH, "no disagreement above 20 m in either class", h2.wideLow === 0 && h2.wideHigh === 0);

  /* ---- claims (README: 638 traceable claims, none above conditional) */
  const cj = readJson<{ claims: { eligibility: string }[] }>(`${R}/claims.json`).claims;
  const claims = { n: cj.length, conditional: cj.filter((c) => c.eligibility === "conditional").length, exploratory: cj.filter((c) => c.eligibility === "exploratory").length };
  check(CH, "638 claims, none above conditional", claims.n === 638 && claims.conditional + claims.exploratory === 638);

  return { sessions, fallback, battles, totals, cohorts, grids, anatomy, hyp, h1, h2, claims };
}
