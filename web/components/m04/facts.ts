/**
 * M04 chapter facts: read at build time from the committed M04 result tables
 * (docs/research/m04/results/) and checked against the values the M04 report
 * states. Throws on any disagreement, so the page cannot render a drifted
 * number. Server only.
 *
 * What is deliberately not read: zone_deltas.csv and zone_delta_summary.csv
 * (model-dependent zone time allocations, Unavailable under publication
 * policy v2.0), and any per-sample telemetry (none is committed; raw
 * telemetry, the reference geometry and the marker coordinates are not
 * redistributed).
 */
import { bool, check, near, num, numOrNull, readCsv, readJson } from "@/components/lab/data";

const R = "research/m04/results";
const CH = "M04";

export const EVENTS = ["lift", "brake_on", "decel_onset", "min_speed", "brake_off", "pickup", "full_throttle"] as const;
export type EventKey = (typeof EVENTS)[number];
export const EVENT_NAME: Record<EventKey, string> = {
  lift: "Final lift",
  brake_on: "Final brake on",
  decel_onset: "Deceleration onset",
  min_speed: "Minimum speed",
  brake_off: "Brake off",
  pickup: "Throttle pickup",
  full_throttle: "Full throttle",
};

export const RECORD = {
  question: "What differs at entry, minimum speed, exit and the following straight?",
  session: "2026 Azerbaijan Grand Prix qualifying",
  sessionKey: 11373,
  // Report 7.2: sampled minimum speeds, km/h, Z1 to Z10.
  minRus: [119, 104, 105, 92, 87, 71, 128, 98, 88, 125],
  minLec: [116, 101, 105, 87, 93, 72, 125, 97, 88, 116],
  // Report 7.1: sustained speed differences, RUS minus LEC, km/h (observed, interpolated between samples).
  sustained: [
    { section: "Lap start to T1 braking", from: 0, to: 170, rus: 299, lec: 312, dv: -13, lo: -15, hi: -11 },
    { section: "T14 to the T15 approach", from: 3350, to: 3600, rus: 277, lec: 266, dv: 11, lo: 10, hi: 12 },
    { section: "Final straight", from: 4300, to: 5960, rus: 313, lec: 309, dv: 4, lo: -2, hi: 6 },
  ],
  publishedLengthM: 6003,
  // Team identity colours: TEAM_COLOURS[2026] from src/apex/corners/style.py through
  // plot_variant(h, "#edebe5"), darkened at constant hue to 3:1 against the website paper.
  colour: { A: "#119780", B: "#ed1131" },
} as const;

export type Zone = {
  id: number;
  name: string;
  kinks: string;
  start: number;
  entry: number;
  apex: number;
  exit: number | null;
  end: number;
  vMinRef: number;
  prominence: number;
};
export type Bracket = { lo: number; hi: number } | null;
export type Desc = {
  driver: string;
  zone: number;
  minSpeed: number;
  gearAtMin: number;
  entryMax: number;
  peakDecel: number;
  exitAccel: number;
  ev: Record<EventKey, Bracket>;
};
export type Compare = { zone: number; event: EventKey; lo: number | null; hi: number | null; disjoint: boolean; n: number };
export type Method = { code: string; sd: number; lo: number; hi: number; bias: number; p90: number };

export type M04Data = {
  zones: Zone[];
  desc: Desc[];
  compare: Compare[];
  sectors: { seg: string; a: number; b: number; d: number; cum: number }[];
  laps: { role: "A" | "B"; driver: string; team: string; lap: number; ms: number; st: number; fl: number; tyreLife: number }[];
  methods: Method[];
  paired: { cmp: string; d: number; lo: number; hi: number; n: number }[];
  ref: { length: number; shortfall: number; pct: number; elevation: number; s1: number; s2: number };
  calib: { eligible: number; total: number; laps: number; drivers: number; excluded: string };
  sampling: { median: number; carA: number; carB: number; suspectA: number; suspectB: number };
  quality: { lapsWithSuspect: number; suspectTotal: number; laps: number };
  sigmaEpsMs: number;
};

export function loadM04(): M04Data {
  const zones: Zone[] = readCsv(`${R}/zones.csv`).map((r) => ({
    id: num(r, "zone_id"),
    name: r.name,
    kinks: r.kinks,
    start: num(r, "start_m"),
    entry: num(r, "entry_ref_m"),
    apex: num(r, "apex_ref_m"),
    exit: numOrNull(r, "exit_ref_m"),
    end: num(r, "end_m"),
    vMinRef: num(r, "v_min_ref_kmh"),
    prominence: num(r, "prominence_kmh"),
  }));
  check(CH, "ten zones", zones.length === 10 && zones.every((z, i) => z.id === i + 1));
  check(CH, "zones tile the lap", zones.every((z, i) => i === 0 || z.start === zones[i - 1].end));
  check(CH, "zone names", zones.map((z) => z.name).join("|") === "T1|T2|T3|T4|T5–T6|T7|T8–T10|T11–T12|T15|T16");

  const desc: Desc[] = readCsv(`${R}/descriptors_primary.csv`).map((r) => {
    check(CH, "primary method D", r.method === "D" && r.status === "ok");
    const br = (k: string): Bracket => {
      const lo = numOrNull(r, `${k}_lo_m`);
      const hi = numOrNull(r, `${k}_hi_m`);
      return lo === null || hi === null ? null : { lo, hi };
    };
    return {
      driver: r.driver,
      zone: num(r, "zone_id"),
      minSpeed: num(r, "min_speed_kmh"),
      gearAtMin: num(r, "gear_at_min"),
      entryMax: num(r, "entry_speed_max_kmh"),
      peakDecel: num(r, "peak_decel_ms2"),
      exitAccel: num(r, "exit_accel_ms2"),
      ev: Object.fromEntries(EVENTS.map((e) => [e, br(e)])) as Record<EventKey, Bracket>,
    };
  });
  check(CH, "20 descriptor rows", desc.length === 20);
  desc.forEach((d) => {
    const want = (d.driver === "RUS" ? RECORD.minRus : RECORD.minLec)[d.zone - 1];
    check(CH, `${d.driver} Z${d.zone} minimum ${d.minSpeed} km/h`, d.minSpeed === want);
  });

  const compare: Compare[] = readCsv(`${R}/event_comparison.csv`).map((r) => ({
    zone: num(r, "zone_id"),
    event: r.event as EventKey,
    lo: numOrNull(r, "diff_m_min"),
    hi: numOrNull(r, "diff_m_max"),
    disjoint: bool(r.all_methods_disjoint),
    n: num(r, "n_methods"),
  }));
  check(CH, "70 comparisons", compare.length === 70 && compare.every((c) => EVENTS.includes(c.event)));
  check(CH, "67 compared by all four methods", compare.filter((c) => c.n === 4).length === 67);
  const res = compare.filter((c) => c.disjoint);
  check(CH, "7 resolved", res.length === 7);
  check(
    CH,
    "resolved events",
    res.map((c) => `${c.zone}${c.event}`).sort().join() ===
      ["2lift", "6brake_off", "8decel_onset", "8brake_on", "8min_speed", "8pickup", "8full_throttle"].sort().join(),
  );
  check(CH, "resolved keep direction", res.every((c) => c.lo !== null && c.hi !== null && Math.sign(c.lo) === Math.sign(c.hi)));
  const rng = (z: number, e: EventKey) => res.find((c) => c.zone === z && c.event === e)!;
  near(CH, -rng(2, "lift").hi!, 16, "T2 lift near");
  near(CH, -rng(2, "lift").lo!, 20, "T2 lift far");
  near(CH, rng(6, "brake_off").lo!, 6, "T7 brake off near");
  near(CH, rng(6, "brake_off").hi!, 14, "T7 brake off far");
  near(CH, -rng(8, "brake_on").hi!, 34, "T11 brake on near");
  near(CH, -rng(8, "brake_on").lo!, 41, "T11 brake on far");
  near(CH, rng(8, "min_speed").lo!, 7, "T11 min near");
  near(CH, rng(8, "min_speed").hi!, 16, "T11 min far");
  near(CH, rng(8, "pickup").lo!, 11, "T11 pickup near");
  near(CH, rng(8, "pickup").hi!, 17, "T11 pickup far");
  near(CH, rng(8, "full_throttle").lo!, 20, "T11 full throttle near");
  near(CH, rng(8, "full_throttle").hi!, 25, "T11 full throttle far");

  const sectors = readCsv(`${R}/official_sectors.csv`).map((r) => ({
    seg: r.segment,
    a: num(r, "time_a_ms"),
    b: num(r, "time_b_ms"),
    d: num(r, "delta_ms"),
    cum: num(r, "cumulative_delta_ms"),
  }));
  check(CH, "sector deltas", sectors.map((x) => x.d).join() === "-70,-414,-353,-837");
  check(CH, "sector arithmetic", sectors.every((x) => x.d === x.a - x.b) && sectors[0].a + sectors[1].a + sectors[2].a === sectors[3].a);

  const laps = readCsv(`${R}/selected_laps.csv`).map((r) => ({
    role: r.role as "A" | "B",
    driver: r.driver,
    team: r.team,
    lap: num(r, "provider_lap_number"),
    ms: num(r, "official_ms"),
    st: num(r, "official_SpeedST"),
    fl: num(r, "official_SpeedFL"),
    tyreLife: num(r, "tyre_life_laps"),
  }));
  check(CH, "laps RUS 25 and LEC 22", laps.map((x) => `${x.role}${x.driver}${x.lap}${x.ms}`).join() === "ARUS25102526,BLEC22103363");
  check(CH, "speed traps", laps.map((x) => `${x.st}/${x.fl}`).join() === "328/314,325/310");

  const methods: Method[] = readCsv(`${R}/baku_heldout_summary.csv`).map((r) => ({
    code: r.method,
    sd: num(r, "sd_ms"),
    lo: num(r, "sd_lo"),
    hi: num(r, "sd_hi"),
    bias: num(r, "mean_ms"),
    p90: num(r, "p90_abs_ms"),
  }));
  const recSd: Record<string, [number, number, number]> = {
    B: [119.3, 105.2, 140.5],
    C: [50.2, 43.6, 57.5],
    D: [56.9, 49.7, 63.6],
    "E-path": [50.2, 37.5, 68.5],
  };
  check(CH, "four methods", methods.map((x) => x.code).join() === "B,C,D,E-path");
  methods.forEach((x) => {
    near(CH, x.sd, recSd[x.code][0], `${x.code} SD`);
    near(CH, x.lo, recSd[x.code][1], `${x.code} SD lo`);
    near(CH, x.hi, recSd[x.code][2], `${x.code} SD hi`);
  });
  near(CH, methods.find((x) => x.code === "D")!.bias, 21, "D bias");
  check(CH, "338 held-out events", readCsv(`${R}/baku_heldout_summary.csv`).every((r) => num(r, "n") === 338));

  const paired = readCsv(`${R}/baku_heldout_paired.csv`).map((r) => ({
    cmp: r.comparison,
    d: num(r, "sd_difference_ms"),
    lo: num(r, "ci_lo"),
    hi: num(r, "ci_hi"),
    n: num(r, "n_events"),
  }));
  const pr = (c: string) => paired.find((x) => x.cmp === c)!;
  near(CH, pr("B - D").d, 62.4, "B-D");
  near(CH, pr("C - D").d, -6.6, "C-D");
  near(CH, pr("C - D").lo, -14.1, "C-D lo");
  near(CH, pr("C - D").hi, 1.7, "C-D hi");
  near(CH, pr("E-path - D").d, -6.7, "E-D");
  near(CH, pr("E-path - D").lo, -21.2, "E-D lo");
  near(CH, pr("E-path - D").hi, 14.7, "E-D hi");

  const lc = Object.fromEntries(
    readCsv(`${R}/reference_length_check.csv`)
      .filter((r) => r.circuit === "Baku")
      .map((r) => [r.quantity, num(r, "value")]),
  );
  const ref = {
    length: lc.reference_length,
    shortfall: lc.shortfall,
    pct: (100 * lc.shortfall) / lc.published_centreline_length,
    elevation: lc.elevation_3d_increment,
    s1: 0,
    s2: 0,
  };
  near(CH, ref.length, 5960.5, "reference length");
  check(CH, "published length", lc.published_centreline_length === RECORD.publishedLengthM);
  near(CH, ref.pct, 0.71, "shortfall %");
  near(CH, ref.elevation, 2.0, "elevation increment");

  const cal = readCsv(`${R}/calibration_summary.csv`)[0];
  ref.s1 = num(cal, "s1_station_m");
  ref.s2 = num(cal, "s2_station_m");
  const calib = {
    eligible: num(cal, "alignment_eligible"),
    total: num(cal, "laps_total"),
    laps: num(cal, "geometry_laps"),
    drivers: num(cal, "geometry_drivers"),
    excluded: cal.excluded_teams,
  };
  check(CH, "calibration 130 laps, 18 drivers, 169 of 373", calib.laps === 130 && calib.drivers === 18 && calib.eligible === 169 && calib.total === 373);
  check(CH, "battle teams excluded", calib.excluded === "Ferrari; Mercedes");

  const smp = readCsv(`${R}/sampling.csv`);
  const sampling = {
    median: num(smp[0], "car_median_dt_s"),
    carA: num(smp[0], "car_samples"),
    carB: num(smp[1], "car_samples"),
    suspectA: num(smp[0], "suspect_repeated_samples"),
    suspectB: num(smp[1], "suspect_repeated_samples"),
  };
  near(CH, sampling.median, 0.24, "median car interval");
  check(CH, "car samples 388 and 392", sampling.carA === 388 && sampling.carB === 392 && sampling.suspectA === 3 && sampling.suspectB === 0);

  const dq = readCsv(`${R}/data_quality_summary.csv`)[0];
  const quality = { lapsWithSuspect: num(dq, "laps_with_suspect_samples"), suspectTotal: num(dq, "suspect_samples_total"), laps: num(dq, "laps_with_telemetry") };
  check(CH, "131 laps, 822 samples", quality.lapsWithSuspect === 131 && quality.suspectTotal === 822 && quality.laps === 373);

  const prov = readJson<{ fastf1_version: string; session_key: number; primary_method: string; sigma_eps_s: number }>(`${R}/provenance.json`);
  check(CH, "provenance", prov.fastf1_version === "3.9.2" && prov.session_key === RECORD.sessionKey && prov.primary_method === "D");
  const sigmaEpsMs = prov.sigma_eps_s * 1000;
  near(CH, sigmaEpsMs, 56.9, "sigma eps");

  return { zones, desc, compare, sectors, laps, methods, paired, ref, calib, sampling, quality, sigmaEpsMs };
}
