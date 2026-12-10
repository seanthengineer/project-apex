/**
 * M06 chapter facts: read at build time from the committed twelve-circuit
 * M06 result tables (docs/research/m06/results/cross_circuit/) and checked
 * against the values the M06 report states (sections 7.1, 7.3, 8.1 to 8.3,
 * 8.8, 15 and 16). Throws on any disagreement. Server only.
 *
 * Everything here is development evidence: one qualifying session per circuit,
 * scored on a withheld official sector duration. Validation was never run (R0
 * not resolved), so no value is an independent result. The superseded 12-circuit
 * run (results/cross_circuit/superseded/) is never read.
 */
import { check, mean, near, num, numOrNull, readCsv, readJson } from "@/components/lab/data";

const R = "research/m06/results/cross_circuit";
const CH = "M06";

export const METHODS = ["D", "K0", "K1b", "K1c", "E-path", "E-dist"] as const;
export type Method = (typeof METHODS)[number];

type ReportCircuit = {
  /** Circuit name in the result tables. */
  key: string;
  /** Name as the report prints it. */
  name: string;
  year: number;
  session: string;
  /** Laps scored. */
  n: number;
  /** Median timing-line speed at S1 and S2, km/h (report 7.1; not in a committed table). */
  v: readonly [number, number];
  rms: Readonly<Record<Method, number>>;
  dFail: number;
};

/** The report's twelve-circuit table (section 7.1), in its order. */
const TABLE: readonly ReportCircuit[] = [
  { key: "Suzuka", name: "Suzuka", year: 2025, session: "2025_Japanese_Grand_Prix_Q", n: 100, v: [290, 299], rms: { D: 42.8, K0: 34.9, K1b: 33.4, K1c: 49.0, "E-path": 32.7, "E-dist": 45.8 }, dFail: 0 },
  { key: "Sochi", name: "Sochi", year: 2020, session: "2020_Russian_Grand_Prix_Q", n: 80, v: [247, 317], rms: { D: 48.7, K0: 45.3, K1b: 46.4, K1c: 46.8, "E-path": 38.3, "E-dist": 39.5 }, dFail: 0 },
  { key: "Sakhir", name: "Sakhir", year: 2020, session: "2020_Sakhir_Grand_Prix_Q", n: 145, v: [292, 275], rms: { D: 44.8, K0: 45.0, K1b: 40.8, K1c: 49.8, "E-path": 41.0, "E-dist": 44.7 }, dFail: 0 },
  { key: "Jeddah", name: "Jeddah", year: 2025, session: "2025_Saudi_Arabian_Grand_Prix_Q", n: 86, v: [294, 322], rms: { D: 59.4, K0: 54.6, K1b: 56.4, K1c: 59.7, "E-path": 40.5, "E-dist": 46.6 }, dFail: 0 },
  { key: "Baku", name: "Baku", year: 2026, session: "2026_Azerbaijan_Grand_Prix_Q", n: 169, v: [159, 167], rms: { D: 64.2, K0: 55.1, K1b: 59.2, K1c: 61.0, "E-path": 62.8, "E-dist": 56.0 }, dFail: 0 },
  { key: "Marina Bay", name: "Marina Bay", year: 2026, session: "2026_Singapore_Grand_Prix_Q", n: 127, v: [305, 282], rms: { D: 71.7, K0: 76.6, K1b: 72.5, K1c: 75.9, "E-path": 66.7, "E-dist": 71.4 }, dFail: 0 },
  { key: "Portimão", name: "Portimão", year: 2021, session: "2021_Portuguese_Grand_Prix_Q", n: 180, v: [290, 193], rms: { D: 85.5, K0: 81.7, K1b: 84.5, K1c: 82.6, "E-path": 95.2, "E-dist": 110.8 }, dFail: 1 },
  { key: "Le Castellet", name: "Paul Ricard", year: 2022, session: "2022_French_Grand_Prix_Q", n: 84, v: [146, 287], rms: { D: 90.6, K0: 48.4, K1b: 84.0, K1c: 80.3, "E-path": 64.2, "E-dist": 54.5 }, dFail: 2 },
  { key: "Montréal", name: "Montréal", year: 2026, session: "2026_Canadian_Grand_Prix_Q", n: 263, v: [251, 265], rms: { D: 113.1, K0: 58.2, K1b: 93.1, K1c: 139.4, "E-path": 50.2, "E-dist": 52.9 }, dFail: 3 },
  { key: "Melbourne", name: "Albert Park", year: 2026, session: "2026_Australian_Grand_Prix_Q", n: 163, v: [254, 276], rms: { D: 121.1, K0: 69.3, K1b: 121.2, K1c: 122.6, "E-path": 54.9, "E-dist": 53.3 }, dFail: 8 },
  { key: "Mexico City", name: "Mexico City", year: 2026, session: "2026_Mexico_City_Grand_Prix_Q", n: 134, v: [273, 320], rms: { D: 154.3, K0: 85.8, K1b: 150.5, K1c: 150.0, "E-path": 73.1, "E-dist": 74.5 }, dFail: 1 },
  { key: "Las Vegas", name: "Las Vegas", year: 2026, session: "2026_Las_Vegas_Grand_Prix_Q", n: 215, v: [197, 238], rms: { D: 197.4, K0: 83.4, K1b: 194.5, K1c: 196.4, "E-path": 100.9, "E-dist": 99.0 }, dFail: 26 },
];

export const RECORD = {
  question: "How accurately do telemetry-derived passing times reproduce official timing-line intervals across circuits?",
  laps: 1746,
  // Report 7.1, circuit-weighted RMS (ms).
  weighted: { D: 91.1, K0: 61.5, K1b: 86.4, K1c: 92.8, "E-path": 60.1, "E-dist": 62.4 } as Record<Method, number>,
  // Report 7.1 and 7.3: K0 minus D, circuit-weighted, with its circuit-bootstrap interval; and on laps where both succeed.
  g2: { diff: -29.6, lo: -50.3, hi: -11.5, better: 10 },
  bothSucceed: { diff: -7.8, lo: -13.2, hi: -2.6, better: 9 },
  // Report 7.3: leave-one-out means of the 12-circuit difference.
  loo: { lo: -32.7, hi: -21.9 },
  // Report 8.1: nested leave-one-circuit-out bands.
  band: { cov: 0.948, covConst: 0.95, is: 356, isConst: 402, outside: 6, constOutside: 3, target: [0.9, 0.98] as const, sigmaM: [2.34, 2.5] as const },
  // Report 4 and 15: the B50 level, per-circuit duration RMS at which a two-lap difference has a 2σ error of 50 ms.
  b50: 17.68,
  // Report 8.3 and 16: line-only anchors raise D's error by up to +95 ms (Portimão).
  lineOnlyMax: 95,
  // Report 16: K0's 5 ms adoption margin over D does not survive an anchor-clock offset of −30 ms at Baku.
  bakuOffset: -30,
  adoptMarginMs: 5,
  // Report 8.4: a 1 m station error at a 72 km/h apex gives about 50 ms.
  scenario: { metres: 1, kmh: 72, ms: 50 },
  // Report 8.8: the label-counterfactual shift.
  lcShiftMs: 150,
  // Report 4 (H6): frozen-frame samples removed at Las Vegas, where D failed on 26 laps.
  lasVegasRemoved: 5476,
} as const;

export type Band = { cov: number; covConst: number; is: number; isConst: number; sigmaM: number };
export type Offset = { delta: number; rms: Partial<Record<Method, number>>; fail: Partial<Record<Method, number>> };
export type Circuit = {
  key: string;
  name: string;
  year: number;
  n: number;
  v: readonly [number, number];
  rms: Record<Method, number>;
  fail: Record<Method, number>;
  /** Laps where D and K0 both succeed, unpenalised (report 7.1). */
  both: { D: number; K0: number; dFail: number; k0Fail: number };
  band: Band;
  offsets: Offset[];
  /** D's duration RMS change with line-only anchors (P3), ms. */
  lineOnlyD: number;
};

export type M06Data = {
  circuits: Circuit[];
  weighted: Record<Method, number>;
  g2: { diff: number; lo: number; hi: number; better: number };
  both: { diff: number; better: number };
  band: { cov: number; covConst: number; is: number; isConst: number; outside: number; constOutside: number };
  lcSessions: number;
};

export function loadM06(): M06Data {
  /* ---- primary result: penalised duration RMS per circuit and method (report 7.1) */
  const prim = readCsv(`${R}/primary_circuit.csv`);
  const at = (c: string, m: string) => {
    const r = prim.find((x) => x.circuit === c && x.method === m);
    if (!r) throw new Error(`${CH}: no primary row for ${c} ${m}`);
    return r;
  };
  check(CH, "12 circuits", new Set(prim.map((r) => r.circuit)).size === 12 && TABLE.length === 12);

  const both = readCsv(`${R}/unpenalised_both_success.csv`);
  const bands = readCsv(`${R}/g2_bands.csv`);
  const offs = readCsv(`${R}/followup_offsets_session.csv`);
  const lineOnly = readCsv(`${R}/followup_lineonly_session.csv`).filter((r) => r.variant === "line_only");
  check(CH, "laps scored", TABLE.reduce((p, c) => p + c.n, 0) === RECORD.laps);

  const circuits: Circuit[] = TABLE.map((t) => {
    const rms = {} as Record<Method, number>;
    const fail = {} as Record<Method, number>;
    for (const m of METHODS) {
      const r = at(t.key, m);
      rms[m] = num(r, "rms");
      fail[m] = num(r, "failures");
      near(CH, rms[m], t.rms[m], `${t.name} ${m} RMS`);
      check(CH, `${t.name} laps`, num(r, "n") === t.n);
    }
    check(CH, `${t.name} D failures`, fail.D === t.dFail);

    const b = both.find((x) => x.circuit === t.key);
    if (!b) throw new Error(`${CH}: no both-success row for ${t.key}`);
    const bd = { D: num(b, "D"), K0: num(b, "K0"), dFail: num(b, "D_fail"), k0Fail: num(b, "K0_fail") };
    check(CH, `${t.name} both-success failures`, bd.dFail === fail.D && bd.k0Fail === fail.K0);

    const g = bands.find((x) => x.outer === t.key);
    if (!g) throw new Error(`${CH}: no band row for ${t.key}`);
    check(CH, `${t.name} band session`, g.session === t.session && g.method === "K0" && num(g, "st_ms") === 0);
    const band: Band = { cov: num(g, "cov_speed"), covConst: num(g, "cov_const"), is: num(g, "is_speed"), isConst: num(g, "is_const"), sigmaM: num(g, "sm_m") };

    // Anchor-clock offsets: every 5 ms in ±65 for the anchor users and K0; E at seven offsets only.
    const deltas = [...new Set(offs.filter((x) => x.circuit === t.key).map((x) => num(x, "delta_ms")))].sort((p, q) => p - q);
    check(CH, `${t.name} offset grid`, deltas.length === 27 && deltas[0] === -65 && deltas[26] === 65);
    const offsets: Offset[] = deltas.map((delta) => {
      const o: Offset = { delta, rms: {}, fail: {} };
      for (const m of METHODS) {
        const r = offs.find((x) => x.circuit === t.key && x.method === m && num(x, "delta_ms") === delta);
        const v = r ? numOrNull(r, "rms") : null;
        if (r && v !== null) {
          o.rms[m] = v;
          o.fail[m] = num(r, "failures");
        }
      }
      return o;
    });
    const zero = offsets.find((o) => o.delta === 0)!;
    for (const m of METHODS) check(CH, `${t.name} ${m} offset 0 is the primary result`, Math.abs((zero.rms[m] ?? NaN) - rms[m]) < 1e-6);

    const lo = (m: Method) => num(lineOnly.find((x) => x.circuit === t.key && x.method === m)!, "rms") - rms[m];
    // K0 uses no target anchor: its own errors do not move (a change can only come from the R-fail penalty, tied to D).
    if (fail.K0 === 0) check(CH, `${t.name} K0 unchanged by line-only anchors`, Math.abs(lo("K0")) < 0.1);

    return { key: t.key, name: t.name, year: t.year, n: t.n, v: t.v, rms, fail, both: bd, band, offsets, lineOnlyD: lo("D") };
  });

  /* ---- circuit-weighted results */
  const weighted = {} as Record<Method, number>;
  const summary = readJson<{ primary_circuit_weighted_rms_ms: Record<string, number>; paired_vs_D: Record<string, { diff: number; lo: number; hi: number; k: number }> }>(
    `${R}/primary_summary.json`,
  );
  for (const m of METHODS) {
    weighted[m] = mean(circuits.map((c) => c.rms[m]));
    near(CH, weighted[m], RECORD.weighted[m], `circuit-weighted ${m}`);
    near(CH, summary.primary_circuit_weighted_rms_ms[m], RECORD.weighted[m], `summary ${m}`);
  }
  const p = summary.paired_vs_D.K0;
  const diffs = circuits.map((c) => c.rms.K0 - c.rms.D);
  near(CH, mean(diffs), RECORD.g2.diff, "K0 minus D");
  near(CH, p.diff, RECORD.g2.diff, "summary K0 minus D");
  near(CH, p.lo, RECORD.g2.lo, "K0 minus D, lower");
  near(CH, p.hi, RECORD.g2.hi, "K0 minus D, upper");
  check(CH, "K0 better on 10 of 12", p.k === 12 && diffs.filter((d) => d < 0).length === RECORD.g2.better);

  const g2 = readJson<{ folds: { outer: string; choice: string }[]; i_improvement_ms: number; i_ci: [number, number]; G2_status: string; iv: { cov_speed: number; cov_const: number; is_speed: number; is_const: number } }>(
    `${R}/g2.json`,
  );
  check(CH, "G2: K0 chosen in every fold, PASS", g2.folds.length === 12 && g2.folds.every((f) => f.choice === "K0") && g2.G2_status === "PASS");
  near(CH, -g2.i_improvement_ms, RECORD.g2.diff, "G2 improvement");

  const bothDiffs = circuits.map((c) => c.both.K0 - c.both.D);
  near(CH, mean(bothDiffs), RECORD.bothSucceed.diff, "both succeed, K0 minus D");
  check(CH, "both succeed: K0 better on 9 of 12", bothDiffs.filter((d) => d < 0).length === RECORD.bothSucceed.better);

  // Leave-one-circuit-out means of the difference.
  const loo = circuits.map((_, i) => mean(diffs.filter((__, j) => j !== i)));
  near(CH, Math.min(...loo), RECORD.loo.lo, "leave-one-out, lowest");
  near(CH, Math.max(...loo), RECORD.loo.hi, "leave-one-out, highest");

  /* ---- bands (report 8.1) */
  const [t0, t1] = RECORD.band.target;
  const out = (v: number) => v < t0 || v > t1 + 1e-9;
  const band = {
    cov: mean(circuits.map((c) => c.band.cov)),
    covConst: mean(circuits.map((c) => c.band.covConst)),
    is: mean(circuits.map((c) => c.band.is)),
    isConst: mean(circuits.map((c) => c.band.isConst)),
    outside: circuits.filter((c) => out(Number(c.band.cov.toFixed(3)))).length,
    constOutside: circuits.filter((c) => out(Number(c.band.covConst.toFixed(3)))).length,
  };
  near(CH, band.cov, RECORD.band.cov, "band coverage");
  near(CH, band.covConst, RECORD.band.covConst, "constant band coverage");
  near(CH, band.is, RECORD.band.is, "interval score");
  near(CH, band.isConst, RECORD.band.isConst, "constant interval score");
  near(CH, g2.iv.cov_speed, RECORD.band.cov, "G2 band coverage");
  check(CH, "band outside on 6 of 12, constant on 3", band.outside === RECORD.band.outside && band.constOutside === RECORD.band.constOutside);
  const sm = circuits.map((c) => c.band.sigmaM);
  near(CH, Math.min(...sm), RECORD.band.sigmaM[0], "σm, lowest");
  near(CH, Math.max(...sm), RECORD.band.sigmaM[1], "σm, highest");

  /* ---- B50, the offset and anchor-derivation sensitivity, the scenario arithmetic */
  near(CH, 50 / (2 * Math.SQRT2), RECORD.b50, "B50 level");
  near(CH, Math.max(...circuits.map((c) => c.lineOnlyD)), RECORD.lineOnlyMax, "line-only anchors, D, largest change");
  check(CH, "line-only largest at Portimão", circuits.reduce((a, b) => (b.lineOnlyD > a.lineOnlyD ? b : a)).key === "Portimão");
  const baku = circuits.find((c) => c.key === "Baku")!;
  const bo = baku.offsets.find((o) => o.delta === RECORD.bakuOffset)!;
  const margin = bo.rms.D! - bo.rms.K0!;
  check(CH, "Baku at −30 ms: K0's margin under 5 ms", margin > 0 && margin < RECORD.adoptMarginMs && baku.rms.D - baku.rms.K0 > RECORD.adoptMarginMs);
  near(CH, (RECORD.scenario.metres / (RECORD.scenario.kmh / 3.6)) * 1000, RECORD.scenario.ms, "1 m at 72 km/h");

  const lvm = readJson<{ quality_gates: { removed_samples_total: number } }>(`${R}/sessions/2026_Las_Vegas_Grand_Prix_Q/manifest.json`);
  check(CH, "Las Vegas removed samples", lvm.quality_gates.removed_samples_total === RECORD.lasVegasRemoved);

  /* ---- R0: the label-counterfactual test (report 8.8) */
  const lc = circuits.map((c) =>
    readJson<{ lc_pass_all: boolean; controls_ok: boolean; shifts: Record<string, { label_moved_frac: number; negative_control_detects: boolean }> }>(
      `${R}/lc/${TABLE.find((t) => t.key === c.key)!.session}.json`,
    ),
  );
  check(
    CH,
    "LC passes on all 12 sessions at ±150 ms, labels moved, leak detected",
    lc.every(
      (d) =>
        d.lc_pass_all &&
        d.controls_ok &&
        ["+0.150", "-0.150"].every((k) => d.shifts[k] && d.shifts[k].label_moved_frac === 1 && d.shifts[k].negative_control_detects),
    ),
  );

  return { circuits, weighted, g2: { diff: p.diff, lo: p.lo, hi: p.hi, better: RECORD.g2.better }, both: { diff: mean(bothDiffs), better: RECORD.bothSucceed.better }, band, lcSessions: lc.length };
}
