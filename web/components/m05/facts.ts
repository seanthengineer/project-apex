/**
 * M05 chapter facts: read at build time from the committed, corrected M05
 * result tables (docs/research/m05/results/, as corrected 26 Nov 2026; the
 * 15 Nov archive is never read) and checked against the values the M05
 * report states. Throws on any disagreement. Server only.
 *
 * Deliberately not read: zone_time_summary.csv and zone_time_contrasts.csv
 * (model-dependent zone times; Unavailable under publication policy v2.0),
 * and the withdrawn "expected if exchangeable" count in analysis_meta.json.
 */
import { check, near, num, numOrNull, readCsv, readJson } from "@/components/lab/data";

const R = "research/m05/results";
const CH = "M05";

export const RECORD = {
  question:
    "How repeatable are corner-entry, braking, minimum-speed, throttle, exit and downstream-speed behaviours within a driver, and how do those variations compare with the differences between two drivers?",
  session: "2026 Azerbaijan Grand Prix qualifying",
  // Report 2: laps in the session per driver.
  inSession: { RUS: 26, LEC: 23 },
  // Report 3: unreliable car samples removed (frozen frames and the M04 rules), and those the M04 rules alone caught.
  removed: { RUS: 78, LEC: 24, rusByM04: 24, lecByM04: 0 },
  // Report 3: the bounded section-time screen.
  boundMs: 104,
  // Report 4: the relabelling reference (descriptive) and the run-level floor.
  runFloor: { unrestricted: "2/20", withinSegments: "2/8" },
  // Report 4.2: median per-lap spread of an event station across the four methods.
  eventSpreadM: 13.3,
  colour: { A: "#119780", B: "#ed1131" },
} as const;

export type Lap = { driver: "RUS" | "LEC"; lap: number; segment: string; ms: number; s: [number, number, number]; tyreLife: number };
export type Range = { n: number; med: number; min: number; max: number };
export type Contrast = {
  zone: number;
  zoneName: string;
  descriptor: string;
  a: Range | null;
  b: Range | null;
  delta: number;
  verdict: string;
  methodsSeparated: number;
  lo: number | null;
  hi: number | null;
  segments: string;
};
export type T16Lap = { group: string; driver: string; lap: number; minSpeed: number; gear: number; rpm: number };
export type Down = { zone: number; zoneName: string; d: number; a: Range | null; b: Range | null; verdict: string; delta: number | null; methodsSeparated: number };

export type M05Data = {
  laps: Lap[];
  contrasts: Contrast[];
  tested: number;
  exceeds: Contrast[];
  chance: { all: { n: number; mean: number }; seg: { n: number; mean: number } };
  t16: T16Lap[];
  down: Down[];
  sectors: { key: string; delta: number; sw: number; verdict: string }[];
  lineC: { line: string; driver: string; med: number; min: number; max: number }[];
};

const range = (r: Record<string, string>, s: "a" | "b"): Range => ({
  n: num(r, `n_${s}`),
  med: num(r, `median_${s}`),
  min: num(r, `min_${s}`),
  max: num(r, `max_${s}`),
});

export function loadM05(): M05Data {
  const audit = readCsv(`${R}/lap_audit.csv`);
  check(CH, "49 laps in session", audit.length === 49);
  check(CH, "26 and 23 laps", audit.filter((r) => r.driver === "RUS").length === 26 && audit.filter((r) => r.driver === "LEC").length === 23);
  const life = new Map(readCsv(`${R}/review/lap_context.csv`).map((r) => [`${r.driver}${r.lap_number}`, num(r, "tyre_life")]));
  const laps: Lap[] = audit
    .filter((r) => r.eligible === "True")
    .map((r) => ({
      driver: r.driver as "RUS" | "LEC",
      lap: num(r, "lap_number"),
      segment: r.segment,
      ms: num(r, "lap_time_ms"),
      s: [num(r, "sector1_ms"), num(r, "sector2_ms"), num(r, "sector3_ms")],
      tyreLife: life.get(`${r.driver}${r.lap_number}`)!,
    }));
  check(CH, "8 and 7 eligible laps", laps.filter((x) => x.driver === "RUS").length === 8 && laps.filter((x) => x.driver === "LEC").length === 7);
  check(CH, "sectors sum to the lap", laps.every((x) => x.s[0] + x.s[1] + x.s[2] === x.ms));
  check(CH, "pole lap RUS 25 1:42.526", laps.some((x) => x.driver === "RUS" && x.lap === 25 && x.ms === 102526));
  check(CH, "LEC 22 1:43.363", laps.some((x) => x.driver === "LEC" && x.lap === 22 && x.ms === 103363));
  check(CH, "tyre life known", laps.every((x) => Number.isFinite(x.tyreLife)));

  const verdicts = readCsv(`${R}/verdicts.csv`);
  const dRows = readCsv(`${R}/contrasts_all_methods.csv`).filter((r) => r.method === "D");
  const contrasts: Contrast[] = verdicts.map((v) => {
    const c = dRows.find((r) => r.zone_id === v.zone_id && r.descriptor === v.descriptor)!;
    check(CH, `D contrast for Z${v.zone_id} ${v.descriptor}`, !!c);
    return {
      zone: num(v, "zone_id"),
      zoneName: v.zone,
      descriptor: v.descriptor,
      // "too few laps" contrasts have no medians: their ranges are null, never zero.
      a: v.verdict === "too few laps" ? null : range(c, "a"),
      b: v.verdict === "too few laps" ? null : range(c, "b"),
      delta: v.verdict === "too few laps" ? NaN : num(c, "delta"),
      verdict: v.verdict,
      methodsSeparated: numOrNull(v, "methods_separated") ?? 0,
      lo: numOrNull(v, "delta_min_methods"),
      hi: numOrNull(v, "delta_max_methods"),
      segments: v.segment_deltas,
    };
  });
  const tested = contrasts.filter((c) => c.verdict !== "too few laps").length;
  check(CH, "156 contrasts tested", tested === 156);
  const exceeds = contrasts.filter((c) => c.verdict === "exceeds");
  check(CH, "11 exceed", exceeds.length === 11);
  check(
    CH,
    "the eleven",
    exceeds.map((c) => `${c.zone}:${c.descriptor}`).sort().join() ===
      [
        "1:approach_ref_speed_kmh",
        "1:end_speed_kmh",
        "1:entry_speed_max_kmh",
        "1:speed_drop_kmh",
        "2:approach_ref_speed_kmh",
        "2:entry_speed_max_kmh",
        "2:speed_drop_kmh",
        "8:end_speed_kmh",
        "9:entry_speed_max_kmh",
        "9:speed_drop_kmh",
        "10:gear_at_min",
      ].sort().join(),
  );
  check(CH, "all eleven under four methods", exceeds.every((c) => c.methodsSeparated === 4));
  const ex = (z: number, d: string) => exceeds.find((c) => c.zone === z && c.descriptor === d)!;
  near(CH, ex(1, "entry_speed_max_kmh").delta, -10, "T1 approach");
  near(CH, ex(1, "end_speed_kmh").delta, 9.9, "T1 zone end");
  near(CH, ex(8, "end_speed_kmh").delta, 7.7, "T11 zone end");
  near(CH, ex(9, "entry_speed_max_kmh").delta, 9, "T15 approach");
  near(CH, ex(10, "gear_at_min").delta, 1, "T16 gear");
  // Report 4.3: the minimum-speed table (D medians).
  const minMed = contrasts.filter((c) => c.descriptor === "min_speed_kmh").sort((p, q) => p.zone - q.zone);
  check(CH, "T16 minimum medians 121 and 116", minMed[9].a?.med === 121 && minMed[9].b?.med === 116);
  check(CH, "T5–T6 minimum medians 91 and 91", minMed[4].a?.med === 91 && minMed[4].b?.med === 91);
  check(CH, "no minimum speed separates", minMed.every((c) => c.verdict !== "exceeds"));

  const cc = readCsv(`${R}/review/chance_calibration.csv`);
  const chance = {
    all: { n: num(cc[0], "relabellings"), mean: num(cc[0], "mean_exceeds") },
    seg: { n: num(cc[1], "relabellings"), mean: num(cc[1], "mean_exceeds") },
  };
  check(CH, "6,435 and 1,200 relabellings", chance.all.n === 6435 && chance.seg.n === 1200);
  near(CH, chance.all.mean, 0.015, "mean exceeds, all laps");
  near(CH, chance.seg.mean, 0.025, "mean exceeds, within segments");
  check(CH, "observed 11 in both", cc.every((r) => num(r, "observed_exceeds") === 11 && num(r, "max_exceeds") === 11));

  const t16: T16Lap[] = readCsv(`${R}/review/t16_gear_rpm.csv`).map((r) => ({
    group: r.group,
    driver: r.driver,
    lap: num(r, "lap_number"),
    minSpeed: num(r, "min_speed_kmh"),
    gear: num(r, "gear_at_min"),
    rpm: num(r, "rpm_at_min"),
  }));
  const coh = (d: string) => t16.filter((x) => x.group === "M05 cohort" && x.driver === d);
  check(CH, "T16 RUS 3rd on 8", coh("RUS").length === 8 && coh("RUS").every((x) => x.gear === 3));
  check(CH, "T16 LEC 2nd on 7", coh("LEC").length === 7 && coh("LEC").every((x) => x.gear === 2));
  check(CH, "T16 rpm 8,918 and 10,352", Math.max(...coh("RUS").map((x) => x.rpm)) === 8918 && Math.min(...coh("LEC").map((x) => x.rpm)) === 10352);
  check(CH, "pole lap 125 is RUS's highest", Math.max(...coh("RUS").map((x) => x.minSpeed)) === 125);

  const dv = readCsv(`${R}/downstream_verdicts.csv`);
  const dc = readCsv(`${R}/downstream_contrasts_all_methods.csv`).filter((r) => r.method === "D");
  const down: Down[] = dv.map((v) => {
    const c = dc.find((r) => r.zone_id === v.zone_id && Number(r.dkey) === Number(v.d_m) && r.descriptor === "speed");
    const ok = c && c.status === "ok";
    return {
      zone: num(v, "zone_id"),
      zoneName: v.zone,
      d: num(v, "d_m"),
      a: ok ? range(c!, "a") : null,
      b: ok ? range(c!, "b") : null,
      verdict: v.verdict,
      delta: numOrNull(v, "delta"),
      methodsSeparated: numOrNull(v, "methods_separated") ?? 0,
    };
  });
  check(CH, "15 downstream stations", down.length === 15);
  const t400 = down.find((x) => x.zone === 10 && x.d === 400)!;
  check(CH, "T16 +400 m exceeds under four methods", t400.verdict === "exceeds" && t400.methodsSeparated === 4);
  near(CH, t400.delta!, 4.8, "T16 +400 m");
  near(CH, t400.a!.min, 293.0, "RUS +400 min");
  near(CH, t400.a!.max, 294.9, "RUS +400 max");
  near(CH, t400.b!.min, 288.0, "LEC +400 min");
  near(CH, t400.b!.max, 290.4, "LEC +400 max");
  const t200 = down.find((x) => x.zone === 8 && x.d === 200)!;
  check(CH, "T11–T12 +200 m not under all four", t200.verdict !== "exceeds" && t200.methodsSeparated === 3);
  check(CH, "only one downstream station exceeds", down.filter((x) => x.verdict === "exceeds").length === 1);

  const sectors = readCsv(`${R}/sector_verdicts.csv`).map((r) => ({ key: r.descriptor, delta: num(r, "delta"), sw: num(r, "s_w"), verdict: r.verdict }));
  const sec = (k: string) => sectors.find((x) => x.key === k)!;
  check(CH, "sector deltas", sec("sector1_ms").delta === 101 && sec("sector2_ms").delta === -251);
  near(CH, sec("sector3_ms").delta, -114, "S3");
  near(CH, sec("lap_time_ms").delta, -184, "lap");
  check(CH, "no sector separates", sectors.every((x) => x.verdict === "overlapping"));

  const lineC = readCsv(`${R}/line_offsets_summary.csv`)
    .filter((r) => r.method === "C")
    .map((r) => ({ line: r.line, driver: r.driver, med: num(r, "median_m"), min: num(r, "min_m"), max: num(r, "max_m") }));
  const s2 = (d: string) => lineC.find((x) => x.line === "S2" && x.driver === d)!;
  near(CH, s2("LEC").med, 3.4, "C at S2, LEC");
  near(CH, s2("RUS").med, 0.4, "C at S2, RUS");

  const un = readCsv(`${R}/unreliable_samples.csv`);
  check(CH, "removed samples 78 and 24", un.filter((r) => r.driver === "RUS").length === RECORD.removed.RUS && un.filter((r) => r.driver === "LEC").length === RECORD.removed.LEC);
  check(CH, "M04 rules caught 24 and 0", un.filter((r) => r.driver === "RUS" && r.m04_rule === "True").length === 24 && un.filter((r) => r.driver === "LEC" && r.m04_rule === "True").length === 0);

  const meta = readJson<{ sigma_eps_ms: number; feasibility: { outcome: string } }>(`${R}/analysis_meta.json`);
  check(CH, "feasibility A", meta.feasibility.outcome === "A");
  // The bounded section-time screen: 2·sqrt((π/2)·2σε²/8 + (π/2)·2σε²/7).
  const bound = 2 * Math.sqrt((Math.PI / 2) * 2 * meta.sigma_eps_ms ** 2 * (1 / 8 + 1 / 7));
  near(CH, bound, RECORD.boundMs, "104 ms bound");

  return { laps, contrasts, tested, exceeds, chance, t16, down, sectors, lineC };
}
