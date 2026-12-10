/**
 * M08 chapter facts, with the M08A supplement folded in: read at build time
 * from the committed M08 and M08A result tables (docs/research/m08/results/,
 * docs/research/m08a/results/) and checked against the values the M08 and
 * M08A chapters (research/m08/README.md, research/m08a/README.md) state.
 * Throws on any disagreement. Server only.
 *
 * Everything here is sector-level or position-level. No zone or corner time
 * is read; the two registry claims whose measurement is a zone time
 * allocation keep their identifier and verdict, and their statement is not
 * carried to the page (publication policy v2.0).
 */
import { check, near, num, readCsv, type Row } from "@/components/lab/data";
import { FAULTS, METHODS, SCREENS, type Eligibility, type Fault, type Method, type Panel, type Screen } from "./kinds";

export type { Eligibility, Fault, Method, Panel, Screen };

const R = "research/m08/results";
const RA = "research/m08a/results";
const CH = "M08";

export const RECORD = {
  question: "Can the circuit reference and the official timing labels be trusted?",
  limit: 0.05,
  maxErrorMs: 150,
  smallestEffectMs: 7.8,
  // M08 README, "The engineering problem": M07's reference against the published length.
  hockenheim: { m07RefM: 5069, publishedM: 4574 },
  // M08 README, "Hockenheim 2019, revisited": what two laps alone did, and what the screen removes.
  hockLeaveOut: { a: 485, b: 450, removedLo: 21, removedHi: 29, poolLo: 72, poolHi: 77 },
  m07Verdicts: { changed: 1, of: 864, brakeShiftM: 5.6 },
  // M08 README, T1 at Istanbul.
  istanbulK0Ms: 882,
  // M08 README, regression: the prospective runner against M06's published scores.
  regression: { rows: 160, maxDiff: "3 × 10⁻¹⁴ ms" },
  ci: { commit: "d1b39cf", tests: 581, skipped: 10 },
} as const;

/** Session file keys to the circuit names the M08 report uses. */
const NAMES: Record<string, string> = {
  "2018_United_States": "COTA 2018",
  "2019_German": "Hockenheim 2019",
  "2020_Russian": "Sochi 2020",
  "2020_Sakhir": "Sakhir 2020",
  "2020_Eifel": "Nürburgring 2020",
  "2021_Portuguese": "Portimão 2021",
  "2021_Russian": "Sochi 2021",
  "2021_Turkish": "Istanbul 2021",
  "2022_French": "Paul Ricard 2022",
  "2022_Emilia_Romagna": "Imola 2022",
  "2022_Miami": "Miami 2022",
  "2023_Austrian": "Spielberg 2023",
  "2023_Dutch": "Zandvoort 2023",
  "2024_Chinese": "Shanghai 2024",
  "2024_Canadian": "Montréal 2024",
  "2024_British": "Silverstone 2024",
  "2024_Abu_Dhabi": "Yas Island 2024",
  "2025_Japanese": "Suzuka 2025",
  "2025_Saudi_Arabian": "Jeddah 2025",
  "2025_Qatar": "Losail 2025",
  "2026_Australian": "Albert Park 2026",
  "2026_Azerbaijan": "Baku 2026",
  "2026_Canadian": "Montréal 2026",
  "2026_Singapore": "Marina Bay 2026",
  "2026_Mexico_City": "Mexico City 2026",
  "2026_Las_Vegas": "Las Vegas 2026",
};
export function sessionName(key: string): string {
  const k = key.replace(/_Grand_Prix(_Q)?$/, "");
  const n = NAMES[k];
  if (!n) throw new Error(`${CH}: no circuit name for session ${key}`);
  return n;
}


/** One planted-fault condition: 60 faults of one type and size, and how many each screen flagged. */
export type Cell = { fault: Fault; size: number; n: number; hits: Record<Screen, number> };


/** One session's fitted absorption slope, consistent label errors, full pipeline. */
export type Slope = { key: string; label: string; panel: Panel; beta: number; lo: number; hi: number; n: number; groups: number; maxDeltaMs: number };
export type Pooled = { beta: number; lo: number; hi: number; sessions: number };

export type Claim = {
  id: string;
  chapter: string;
  /** The registry's own statement; null for a zone time allocation, which is not restated. */
  statement: string | null;
  cls: string;
  software: string;
  measurement: string;
  inference: string;
  validation: string;
  eligibility: Eligibility;
  conditions: string;
};

export type M08Data = {
  survey: { key: string; label: string; laps: number; flagged: number }[];
  surveyLaps: number;
  hock: { unscreened: number; unscreenedLaps: number; screened: number; screenedLaps: number; trim: number; published: number };
  real: { sessions: number; maxLengthM: number; maxStationM: number };
  m07: { battles: number; changed: { battle: string; from: string; to: string }[]; screenedRefM: number };
  cells: Cell[];
  planted: number;
  repeated: number;
  impact: { cases: number; noneMin: number; noneMax: number; over5: number; screenMax: number; trimMax: number };
  slopes: Record<Method, Slope[]>;
  pooled: Record<Panel, Record<Method, Pooled>>;
  k0TargetMaxMs: number;
  dMaxMs: number;
  circuits: { key: string; label: string; k0: number; d: number; n: number; dFail: number }[];
  cota: { k0: number; d: number; n: number; flagged: number; foldsFailOriginal: number; folds: number; maxFoldExcluded: number };
  t1: { diff: number; lo: number; hi: number; better: number; of: number };
  t1c: { diff: number; lo: number; hi: number; better: number };
  t2: { k0MaxMs: number; dWorse: number };
  t3: { coverage: number; coverageSix: number; perCircuit: string[] };
  p4: { ok: number; of: number };
  claims: Claim[];
  target: { laps: number; displaced: number; caught: number; falseFlag: number; cotaDisplaced: number; cotaRmsDisplacedMs: number; cotaRmsOtherMs: number; cotaOther: number };
};

const bool = (v: string) => v === "True";

export function loadM08(): M08Data {
  /* ---- the position survey (README: 2,948 laps; Hockenheim 33 of 97; 2026 12 of 1,071; others none) */
  const sv = readCsv(`${R}/position/survey_by_session.csv`);
  const survey = sv.map((r) => ({ key: r.session, label: sessionName(r.session), laps: num(r, "eligible_laps"), flagged: num(r, "combined_flagged") }));
  const surveyLaps = survey.reduce((p, x) => p + x.laps, 0);
  check(CH, "20 sessions, 2,948 laps", survey.length === 20 && surveyLaps === 2948);
  const hk = survey.find((x) => x.key.startsWith("2019_German"))!;
  check(CH, "Hockenheim: 33 of 97 flagged", hk.flagged === 33 && hk.laps === 97);
  const y26 = survey.filter((x) => x.key.startsWith("2026"));
  check(CH, "2026: 12 of 1,071 flagged", y26.reduce((p, x) => p + x.flagged, 0) === 12 && y26.reduce((p, x) => p + x.laps, 0) === 1071);
  const rest = survey.filter((x) => !x.key.startsWith("2026") && x !== hk);
  check(CH, "2019 to 2025 otherwise: none of 1,780", rest.every((x) => x.flagged === 0) && rest.reduce((p, x) => p + x.laps, 0) === 1780);
  check(CH, "no lap fails the off-circuit test", sv.every((r) => num(r, "consensus_flagged") === 0));

  /* ---- Hockenheim references and the other 19 sessions (README) */
  const rr = readCsv(`${R}/position/real_references.csv`);
  const h = (s: string) => rr.find((r) => r.session.startsWith("2019_German") && r.screen === s)!;
  const hock = {
    unscreened: num(h("none"), "length_m"),
    unscreenedLaps: num(h("none"), "laps_used"),
    screened: num(h("combined"), "length_m"),
    screenedLaps: num(h("combined"), "laps_used"),
    trim: num(h("trim"), "length_m"),
    published: num(h("none"), "published_m"),
  };
  near(CH, hock.screened, 4570.6, "Hockenheim screened reference");
  check(CH, "Hockenheim published 4,574 m", hock.published === RECORD.hockenheim.publishedM);
  const others = rr.filter((r) => !r.session.startsWith("2019_German"));
  const none = new Map(others.filter((r) => r.screen === "none").map((r) => [r.session, num(r, "length_m")]));
  const comb = others.filter((r) => r.screen === "combined");
  const real = {
    sessions: none.size,
    maxLengthM: Math.max(...comb.map((r) => Math.abs(num(r, "length_m") - none.get(r.session)!))),
    maxStationM: Math.max(...comb.map((r) => Math.max(Math.abs(num(r, "d_s1_vs_none_m")), Math.abs(num(r, "d_s2_vs_none_m"))))),
  };
  check(CH, "19 other sessions", real.sessions === 19 && comb.length === 19);
  near(CH, real.maxLengthM, 0.01, "largest length change elsewhere");
  near(CH, real.maxStationM, 0.69, "largest station change elsewhere");

  /* ---- M07 battles re-run (README: 21 reproduce; only Hockenheim changes) */
  const w = readCsv(`${R}/position/m07_with_and_without_screen.csv`);
  check(CH, "21 M07 battles reproduce unscreened", w.length === 21 && w.every((r) => bool(r.reproduces_published) && r.unscreened === r.published));
  const changed = w.filter((r) => r.unscreened !== r.screened).map((r) => ({ battle: r.battle, from: r.unscreened, to: r.screened }));
  check(CH, "only Hockenheim changes: A and B limited, C complete", changed.length === 3 && w.filter((r) => r.unscreened !== r.screened).every((r) => r.event === "german-grand-prix") && changed.map((c) => c.to).join() === "limited,limited,complete");
  const screenedRefM = num(w.find((r) => r.event === "german-grand-prix" && r.battle === "A")!, "reference_screened_m");
  near(CH, screenedRefM, 4570.6, "screened M07 reference");

  /* ---- planted faults (README: 1,440; every fault of 100 m or more; 0 of 41,760) */
  const sd = readCsv(`${R}/position/synthetic_detection.csv`);
  check(CH, "1,440 planted faults on 6 circuits", sd.length === 1440 && new Set(sd.map((r) => r.session)).size === 6);
  const sizes = [...new Set(sd.map((r) => num(r, "size_m")))].sort((a, b) => a - b);
  check(CH, "sizes 10 to 400 m", sizes.join() === "10,25,50,100,200,400");
  const cells: Cell[] = FAULTS.flatMap((fault) =>
    sizes.map((size) => {
      const rows = sd.filter((r) => r.fault === fault && num(r, "size_m") === size);
      const hits = Object.fromEntries(SCREENS.map((s) => [s, rows.filter((r) => bool(r[s])).length])) as Record<Screen, number>;
      return { fault, size, n: rows.length, hits };
    }),
  );
  check(CH, "60 faults per condition", cells.every((c) => c.n === 60));
  check(CH, "combined flags every fault of 100 m or more", cells.filter((c) => c.size >= 100).every((c) => c.hits.combined === c.n));
  const repeated = sd.reduce((p, r) => p + num(r, "clean_laps"), 0);
  check(CH, "0 of 41,760 repeated screenings flagged", repeated === 41760 && sd.every((r) => num(r, "false_flags") === 0));

  const im = readCsv(`${R}/position/synthetic_impact.csv`).filter((r) => r.fault !== "none");
  const dl = (s: string) => im.filter((r) => r.screen === s).map((r) => Math.abs(num(r, "d_length_m")));
  const n0 = dl("none");
  const impact = { cases: n0.length, noneMin: Math.min(...n0), noneMax: Math.max(...n0), over5: n0.filter((v) => v > 5).length, screenMax: Math.max(...dl("combined")), trimMax: Math.max(...dl("trim")) };
  check(CH, "24 impact cases, 23 over 5 m", impact.cases === 24 && impact.over5 === 23 && dl("combined").length === 24 && dl("trim").length === 24);
  near(CH, impact.noneMin, 3.5, "smallest original miss");
  near(CH, impact.noneMax / 1000, 2.9, "largest original miss, km");
  check(CH, "screen and trim within 0.3 m", impact.screenMax < 0.3 && impact.trimMax < 0.3);

  /* ---- absorption (README table; consistent errors, full pipeline) */
  const ab = readCsv(`${R}/r0/absorption_by_session.csv`).filter((r) => r.mode === "consistent" && r.cond === "full");
  const slope = (r: Row): Slope => ({
    key: r.session,
    label: sessionName(r.session),
    panel: r.panel as Panel,
    beta: num(r, "beta"),
    lo: num(r, "lo"),
    hi: num(r, "hi"),
    n: num(r, "n"),
    groups: num(r, "groups"),
    maxDeltaMs: num(r, "max_abs_delta_ms"),
  });
  const slopes = Object.fromEntries(
    METHODS.map((m) => {
      const s = ab.filter((r) => r.method === m).map(slope);
      s.sort((a, b) => (a.panel === b.panel ? a.label.localeCompare(b.label) : a.panel === "development" ? -1 : 1));
      return [m, s];
    }),
  ) as Record<Method, Slope[]>;
  check(CH, "12 development and 5 prospective sessions per method", METHODS.every((m) => slopes[m].filter((x) => x.panel === "development").length === 12 && slopes[m].filter((x) => x.panel === "prospective").length === 5));
  check(CH, "K0 inside the limit on every circuit", slopes.K0.every((x) => Math.abs(x.beta) <= RECORD.limit));
  // Report 6.x: D's estimate lies outside ±0.05 at Portimão, Paul Ricard and (full pipeline) Sochi 2020.
  // Only Portimão's interval clears the band; Paul Ricard's [-0.283, -0.038] excludes zero, not the band.
  const dOut = slopes.D.filter((x) => Math.abs(x.beta) > RECORD.limit).map((x) => x.label).sort();
  check(CH, "D's estimate outside ±0.05 at Paul Ricard, Portimão and Sochi 2020", dOut.join() === "Paul Ricard 2022,Portimão 2021,Sochi 2020");
  check(CH, "only Portimão's interval clears the band", slopes.D.filter((x) => x.lo > RECORD.limit || x.hi < -RECORD.limit).map((x) => x.label).join() === "Portimão 2021");
  near(CH, slopes.D.find((x) => x.label === "Portimão 2021")!.beta, 0.17, "D at Portimão, full pipeline");
  near(CH, slopes.D.find((x) => x.label === "Paul Ricard 2022")!.beta, -0.17, "D at Paul Ricard, full pipeline");

  const po = readCsv(`${R}/r0/absorption_pooled.csv`).filter((r) => r.mode === "consistent" && r.cond === "full");
  const pooled = Object.fromEntries(
    (["development", "prospective"] as const).map((p) => [
      p,
      Object.fromEntries(
        METHODS.map((m) => {
          const r = po.find((x) => x.panel === p && x.method === m)!;
          return [m, { beta: num(r, "beta"), lo: num(r, "lo"), hi: num(r, "hi"), sessions: num(r, "sessions") }];
        }),
      ),
    ]),
  ) as Record<Panel, Record<Method, Pooled>>;
  const ex = (p: Panel, m: Method, b: number, lo: number, hi: number) => {
    near(CH, pooled[p][m].beta, b, `${p} ${m} pooled`);
    near(CH, pooled[p][m].lo, lo, `${p} ${m} pooled lower`);
    near(CH, pooled[p][m].hi, hi, `${p} ${m} pooled upper`);
  };
  ex("development", "K0", -0.008, -0.014, -0.003);
  ex("prospective", "K0", -0.002, -0.015, 0.007);
  ex("development", "D", -0.013, -0.047, 0.032);
  ex("prospective", "D", -0.011, -0.037, 0.006);
  ex("development", "D-leak", 0.42, 0.24, 0.62);
  ex("prospective", "D-leak", 0.39, 0.25, 0.55);
  check(CH, "every tested method's pooled CI inside ±0.05", (["development", "prospective"] as const).every((p) => (["K0", "D", "K0-LO", "D-LO"] as const).every((m) => pooled[p][m].lo >= -RECORD.limit && pooled[p][m].hi <= RECORD.limit)));
  const all = readCsv(`${R}/r0/absorption_by_session.csv`).filter((r) => r.mode === "consistent");
  const k0TargetMaxMs = Math.max(...all.filter((r) => r.method === "K0" && r.cond === "target").map((r) => num(r, "max_abs_delta_ms")));
  const dMaxMs = Math.max(...all.filter((r) => r.method === "D").map((r) => num(r, "max_abs_delta_ms")));
  near(CH, k0TargetMaxMs, 0.21, "K0's largest move, target pathway");
  near(CH, dMaxMs, 432, "D's largest move");
  const verdicts = readCsv(`${R}/r0/verdicts.csv`);
  // The table holds the computational conditions; the source audit and the review, which also keep R0 open, are in the report.
  const pv = verdicts.filter((r) => r.panel === "prospective");
  check(CH, "R0's prospective condition unmet for all four methods: COTA 2018 absent", verdicts.length === 8 && pv.length === 4 && pv.every((r) => r.conditions_b_or_c_met === "False" && r.missing_evidence.includes("2018_United_States")));

  /* ---- the frozen methods on six unopened circuits (README gate table) */
  const ct = readCsv(`${R}/prospective/circuit_table.csv`);
  const rms = (c: string, m: string) => ct.find((r) => r.circuit === c && r.method === m);
  const keys = [...new Set(ct.map((r) => r.circuit))].filter((c) => !c.startsWith("2018"));
  const circuits = keys.map((key) => ({ key, label: sessionName(key), k0: num(rms(key, "K0")!, "rms"), d: num(rms(key, "D")!, "rms"), n: num(rms(key, "K0")!, "n"), dFail: num(rms(key, "D")!, "failures") }));
  circuits.sort((a, b) => a.label.localeCompare(b.label));
  check(CH, "five evaluable circuits, K0 lower on four, Istanbul reversed", circuits.length === 5 && circuits.filter((c) => c.k0 < c.d).length === 4 && circuits.find((c) => c.k0 > c.d)!.label === "Istanbul 2021");
  const ck = "2018_United_States_Grand_Prix_Q";
  const ret = readCsv(`${R}/prospective/retention.csv`);
  const cr = ret.find((r) => r[""] === ck)!;
  const gates = readCsv(`${R}/prospective/gates.csv`);
  const g = (cand: string) => gates.find((r) => r.cand === cand)!;
  const folds = JSON.parse(g("fold failures (screened <= original)").per_circuit)[ck] as { original: number; screened: number };
  const cota = {
    k0: num(rms(ck, "K0-scr")!, "rms"),
    d: num(rms(ck, "D-scr")!, "rms"),
    n: num(rms(ck, "K0-scr")!, "n"),
    flagged: num(cr, "session_flagged"),
    foldsFailOriginal: folds.original,
    folds: num(cr, "folds"),
    maxFoldExcluded: num(cr, "max_fold_excluded_frac"),
  };
  near(CH, cota.k0 / 1000, 1.535, "COTA K0 screened RMS, s");
  near(CH, cota.d / 1000, 1.68, "COTA D screened RMS, s");
  check(CH, "COTA: 43 of 97 flagged; 8 of 10 folds fail, none screened", cota.flagged === 43 && cota.n === 97 && cota.foldsFailOriginal === 8 && folds.screened === 0 && cota.folds === 10);
  near(CH, cota.maxFoldExcluded * 100, 47.6, "COTA's worst fold exclusion");

  const r1 = g("K0");
  const t1 = { diff: num(r1, "mean_diff_ms"), lo: num(r1, "ci_lo_ms"), hi: num(r1, "ci_hi_ms"), better: num(r1, "cand_better"), of: num(r1, "circuits") };
  near(CH, t1.diff, -1.2, "T1");
  near(CH, t1.lo, -10.7, "T1 lower");
  near(CH, t1.hi, 13.2, "T1 upper");
  check(CH, "T1 inconclusive, 4 of 5", r1.verdict === "INCONCLUSIVE" && t1.better === 4 && t1.of === 5);
  const rc = g("K0 (common success)");
  const t1c = { diff: num(rc, "mean_diff_ms"), lo: num(rc, "ci_lo_ms"), hi: num(rc, "ci_hi_ms"), better: num(rc, "cand_better") };
  near(CH, t1c.diff, -6.2, "T1c");
  near(CH, t1c.hi, -1.6, "T1c upper");
  check(CH, "T1c inconclusive", rc.verdict === "INCONCLUSIVE");
  const t2 = { k0MaxMs: num(g("K0-LO"), "max_abs_diff_ms"), dWorse: num(g("D-LO"), "cand_worse") };
  near(CH, t2.k0MaxMs, 0.009, "T2, K0");
  check(CH, "T2 pass; D-LO worse on 5 of 5", g("K0-LO").verdict === "PASS" && t2.dWorse === 5);
  const band = g("K0 band (F2)");
  const t3 = { coverage: num(band, "coverage"), coverageSix: num(band, "coverage_all_sessions_failed_uncovered"), perCircuit: Object.values(JSON.parse(band.per_circuit) as Record<string, string>) };
  near(CH, t3.coverage, 0.955, "T3 coverage");
  near(CH, t3.coverageSix, 0.796, "T3 over six");
  check(CH, "T3 not evaluable on the full panel", band.verdict.startsWith("NOT EVALUABLE"));
  const p4 = { ok: num(g("screen retention"), "sessions_ok"), of: num(g("screen retention"), "circuits") };
  check(CH, "P4 pass, 5 of 6", g("screen retention").verdict === "PASS" && p4.ok === 5 && p4.of === 6);
  check(CH, "P5 identical and uninformative", g("K0-scr").verdict === "identical (uninformative)" && g("D-scr").verdict === "identical (uninformative)");
  check(CH, "P6 pass", g("fold failures (screened <= original)").verdict === "PASS");

  /* ---- M08A: the claim registry and the target-lap diagnostics (M08A README) */
  const cl = readCsv(`${RA}/claims/claims.csv`);
  check(CH, "41 registered claims", cl.length === 41);
  const claims: Claim[] = cl.map((r) => {
    const zone = r.measurement_use === "zone_time_allocation";
    return {
      id: r.claim,
      chapter: r.chapter,
      // A parenthetical file reference ("(corner_summary.csv)") is provenance, not part of the claim.
      statement: zone ? null : r.statement.replace(/\s*\([^)]*\.(?:csv|json|md|py|png)\)/g, ""),
      cls: r.claim_class.replace(/_/g, " "),
      software: r.software.replace(/_/g, " "),
      measurement: r.measurement.replace(/_/g, " "),
      inference: r.inference,
      validation: r.validation.replace(/_/g, " "),
      eligibility: r.eligibility as Claim["eligibility"],
      // Registry conditions carry internal codes; written out as words.
      conditions: r.conditions
        .replace(/^measurement (\S+) for use '([^']+)'$/, "measurement $1, for use as $2")
        .replace(/heldout/g, "held-out")
        .replace(/_/g, " "),
    };
  });
  check(CH, "zone time allocations are prohibited and not restated", cl.filter((r) => r.measurement_use === "zone_time_allocation").every((r) => r.eligibility === "prohibited") && claims.filter((c) => c.statement === null).length === 2);
  check(CH, "no statement printed carries a zone time or a file name", claims.every((c) => c.statement === null || (!/\bgained \d/.test(c.statement) && !c.statement.includes("—") && !/\.(csv|json|md|py|png)\b/.test(c.statement))));
  check(CH, "no code left in a condition", claims.every((c) => !/[_']|\.(csv|json|md|py|png)\b|—/.test(c.conditions)));
  const count = (e: string) => claims.filter((c) => c.eligibility === e).length;
  check(CH, "9 supported, 13 conditional, 5 exploratory, 14 prohibited", count("supported") === 9 && count("conditional") === 13 && count("exploratory") === 5 && count("prohibited") === 14);

  const cf = readCsv(`${RA}/target_laps/confusion.csv`).find((r) => r.diagnostic === "flagged" && r.population === "development")!;
  const tl = readCsv(`${RA}/target_laps/cota_laps.csv`);
  const rmsOf = (rows: Row[]) => Math.sqrt(rows.reduce((p, r) => p + num(r, "K0-scr_e_dur") ** 2, 0) / rows.length);
  const disp = tl.filter((r) => r.truth_displaced === "True");
  const clean = tl.filter((r) => r.truth_displaced === "False");
  const target = {
    laps: num(cf, "laps"),
    displaced: num(cf, "true_pos") + num(cf, "false_neg"),
    caught: num(cf, "true_pos"),
    falseFlag: num(cf, "false_flag_rate"),
    cotaDisplaced: disp.length,
    cotaRmsDisplacedMs: rmsOf(disp),
    cotaRmsOtherMs: rmsOf(clean),
    cotaOther: clean.length,
  };
  check(CH, "M08A: 16 of 17 displaced laps caught on 2,948", target.laps === 2948 && target.caught === 16 && target.displaced === 17);
  near(CH, target.falseFlag * 100, 1.6, "M08A false-flag rate");
  check(CH, "COTA: 13 displaced laps, 84 others", target.cotaDisplaced === 13 && target.cotaOther === 84);
  near(CH, target.cotaRmsDisplacedMs / 1000, 4.2, "COTA K0 RMS on displaced laps, s");
  near(CH, target.cotaRmsOtherMs, 74, "COTA K0 RMS on the other laps");

  return { survey, surveyLaps, hock, real, m07: { battles: w.length, changed, screenedRefM }, cells, planted: sd.length, repeated, impact, slopes, pooled, k0TargetMaxMs, dMaxMs, circuits, cota, t1, t1c, t2, t3, p4, claims, target };
}
