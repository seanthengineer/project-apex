/**
 * M01 research chapter: the chapter's data and the
 * recorded values it is checked against.
 *
 * Every number the chapter prints comes from one of two places:
 *   - RECORDED: research/m01/README.md or assets/figures/README.md, restated
 *     in README below with its source;
 *   - EXTRACT: web/components/m01/data/m01-laps.json, written offline from the local
 *     FastF1 cache by web/scripts/m01_chapter_data.py with the notebook's own
 *     lap selection and processing.
 * loadM01() runs on the server at build time and throws if the extract does
 * not reproduce a recorded value, so the page cannot render a drifted number.
 */
import raw from "./data/m01-laps.json";

export type CarSamples = {
  /** Seconds from the lap's start (LapStartTime), millisecond resolution. */
  t: number[];
  /** Metres, this lap's own speed-integrated distance (FastF1 add_distance()). */
  distance: number[];
  /** km/h, provider-reported. */
  speed: number[];
  /** Percent, provider-reported pedal channel. */
  throttle: number[];
  /** On/off status, not pressure. */
  brake: boolean[];
  /** Integer gear, nGear. */
  gear: number[];
  /** rev/min, engine speed. */
  rpm: number[];
};

export type PosSamples = {
  t: number[];
  /** Raw FastF1 position units; scale not independently verified. */
  x: number[];
  y: number[];
  /** Figure 03's method: car speed linearly interpolated in time. An estimate, never a sample. */
  speedInterp: number[];
};

export type Checks = {
  carSamples: number;
  posSamples: number;
  medianIntervalS: number;
  minIntervalS: number;
  maxIntervalS: number;
  medianStepM: number;
  estimatedDistanceM: number;
  firstCarSampleAfterStartS: number;
  firstDistanceM: number;
  brakeOnSamples: number;
  speedMinKmh: number;
  speedMaxKmh: number;
  posOutsideCarTime: number;
  xyPathLengthRaw: number;
  statusCounts: Record<string, number>;
};

export type LapRecord = {
  driver: "VER" | "NOR";
  lap: number;
  lapTimeSeconds: number;
  compound: string;
  car: CarSamples;
  pos: PosSamples;
  checks: Checks;
};

export type M01Data = {
  source: string;
  session: string;
  officialGapSeconds: number;
  laps: [LapRecord, LapRecord];
};

/** Values recorded in the two M01 READMEs (assets/figures/README.md unless noted). */
export const README = {
  session: "2025 Japanese Grand Prix, Qualifying (Suzuka Circuit)",
  question:
    "Which differences in speed, throttle, brake state and gear selection can I describe from public telemetry, before attempting shared-location timing analysis?",
  source: "Public Formula 1 timing and telemetry, accessed through FastF1 3.9.2",
  VER: { lap: 16, time: "1:26.983", seconds: 86.983, compound: "SOFT", car: 323, pos: 329, distance: 5781.9, firstAt: 0.106, firstDistance: 8.3, brake: 36, xy: 57646 },
  NOR: { lap: 14, time: "1:26.995", seconds: 86.995, compound: "SOFT", car: 323, pos: 330, distance: 5775.6, firstAt: 0.43, firstDistance: 34.0, brake: 34, xy: 57662 },
  gapSeconds: 0.012,
  medianIntervalS: 0.24,
  medianStepM: 16.6,
  circuitKm: 5.807,
  speedRangeKmh: [74, 325] as const,
  fig03ScaleKmh: [70, 330] as const,
} as const;

/** Colours of every M01 figure (notebooks/03_figure_gallery.py). */
export const COLOUR = { VER: "#184f95", NOR: "#eb6834" } as const;

function check(label: string, ok: boolean) {
  if (!ok) throw new Error(`M01 chapter extract does not reproduce the recorded value: ${label}`);
}

export function loadM01(): M01Data {
  const d = raw as unknown as M01Data;
  const [ver, nor] = d.laps;
  check("driver order", ver.driver === "VER" && nor.driver === "NOR");
  check("official gap", Math.abs(d.officialGapSeconds - README.gapSeconds) < 1e-9);
  for (const lap of d.laps) {
    const r = README[lap.driver];
    const c = lap.checks;
    check(`${lap.driver} lap`, lap.lap === r.lap);
    check(`${lap.driver} lap time`, Math.abs(lap.lapTimeSeconds - r.seconds) < 1e-9);
    check(`${lap.driver} compound`, lap.compound === r.compound);
    check(`${lap.driver} car samples`, c.carSamples === r.car && lap.car.t.length === r.car);
    check(`${lap.driver} position samples`, c.posSamples === r.pos && lap.pos.t.length === r.pos);
    check(`${lap.driver} estimated distance`, c.estimatedDistanceM === r.distance);
    check(`${lap.driver} first sample`, c.firstCarSampleAfterStartS === r.firstAt);
    check(`${lap.driver} first distance`, c.firstDistanceM === r.firstDistance);
    check(`${lap.driver} brake samples`, c.brakeOnSamples === r.brake);
    check(`${lap.driver} median interval`, Math.abs(c.medianIntervalS - README.medianIntervalS) < 0.005);
    check(`${lap.driver} median step`, Math.abs(c.medianStepM - README.medianStepM) < 0.1);
    check(`${lap.driver} x/y path`, c.xyPathLengthRaw === r.xy);
    check(`${lap.driver} on track`, Object.keys(c.statusCounts).join() === "OnTrack");
    check(`${lap.driver} two position samples outside car time`, c.posOutsideCarTime === 2);
  }
  const lo = Math.min(ver.checks.speedMinKmh, nor.checks.speedMinKmh);
  const hi = Math.max(ver.checks.speedMaxKmh, nor.checks.speedMaxKmh);
  check("speed range", lo === README.speedRangeKmh[0] && hi === README.speedRangeKmh[1]);
  return d;
}

/** Index of the sample nearest to `v` in an ascending array (binary search). */
export function nearestIndex(xs: readonly number[], v: number): number {
  let lo = 0;
  let hi = xs.length - 1;
  if (v <= xs[lo]) return lo;
  if (v >= xs[hi]) return hi;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if (xs[mid] <= v) lo = mid;
    else hi = mid;
  }
  return v - xs[lo] <= xs[hi] - v ? lo : hi;
}

export const fmt = {
  int: (v: number) => Math.round(v).toLocaleString("en-GB"),
  m1: (v: number) => v.toLocaleString("en-GB", { minimumFractionDigits: 1, maximumFractionDigits: 1 }),
  s3: (v: number) => v.toFixed(3),
};
