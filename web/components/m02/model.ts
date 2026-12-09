/**
 * M02 research chapter: types, the seven alignment methods and the values the
 * chapter quotes from the research record. No file access here, so client
 * components may import it; the build-time loader is facts.ts.
 *
 * Kinds of value, kept apart on the page and tagged where they appear:
 *   OFFICIAL      official timing;
 *   TELEMETRY     provider-reported samples (FastF1 car and position feeds);
 *   CALCULATED    arithmetic on recorded values, done by this page or by the
 *                 research scripts (held-out errors, distance estimates);
 *   SYNTHETIC     the known-answer simulator of M02b, never real telemetry;
 *   INTERPRETATION the chapter's reading, taken from the M02 research record.
 */

export const METHOD_CODES = ["A", "B", "C", "D", "E-time", "E-dist", "E-path"] as const;
export type Method = (typeof METHOD_CODES)[number];

/** docs/research/m02b/report.md section 2.6, the methods compared. */
export const METHODS: { code: Method; name: string; adds: string }[] = [
  { code: "A", name: "Speed-integrated distance", adds: "Each lap's own speed, integrated from lap start. No shared reference." },
  { code: "B", name: "Normalised progress", adds: "A, rescaled so every lap has the reference length." },
  { code: "C", name: "Projection, smoothed in time", adds: "Position samples projected onto a shared reference line. No timing lines." },
  { code: "D", name: "Projection with clock correction", adds: "C, plus a piecewise-linear clock correction through the official timing lines." },
  { code: "E-time", name: "Method E, smoothed in time", adds: "The M02a prototype: speed shape, position and timing lines fused; the correction is smoothed per second." },
  { code: "E-dist", name: "Method E, smoothed in distance", adds: "The correction smoothed per metre travelled instead of per second." },
  { code: "E-path", name: "Method E, full model", adds: "E-dist plus a path-length term for a driven line offset from the reference." },
];

export type Line = "S1" | "S2";

/** One withheld official timing-line crossing, predicted by all seven methods. */
export type HeldOutEvent = {
  drv: string;
  lap: number;
  line: Line;
  /** ms, predicted minus official crossing time: positive means the method places the crossing later. */
  err: Record<Method, number>;
  /** ms, E-path's model standard deviation at this line (no empirical term). */
  sdModel: number;
};

export type MethodSummary = {
  code: Method;
  n: number;
  mean: number;
  sd: number;
  /** Recorded driver-cluster bootstrap 95 % interval of the SD (report section 6.2). */
  sdLo: number;
  sdHi: number;
  biasS1: number;
  biasS2: number;
  p90: number;
  max: number;
};

export type SyntheticLap = { lap: number; rms: Record<Method, number> };

export type CoverageRow = {
  /** What predicted SD was used. */
  label: string;
  /** Empirical term added to the predicted SD, ms (null for the rows without one). */
  sigmaEps: number | null;
  n: number;
  within1: number;
  within2: number;
  errSd: number;
};

export type M02Data = {
  events: HeldOutEvent[];
  summary: MethodSummary[];
  synthetic: SyntheticLap[];
  syntheticMean: Record<Method, number>;
  coverage: { modelOnly: CoverageRow; withGap: CoverageRow; soft: CoverageRow[] };
  paired: { ePathCloser: number; corr: { DvE: number; EvC: number; DvC: number } };
  eligibility: { rows: number; eligible: number; drivers: number; teams: number; parts: Record<"Q1" | "Q2" | "Q3", number> };
};

/**
 * Values recorded in the M02 research record, restated with their source.
 * facts.ts recomputes every one that the saved result tables can reproduce
 * and fails the build if they disagree.
 */
export const RECORD = {
  question:
    "How much registration error remains when telemetry traces are placed on a shared circuit reference, and when does that error prevent a valid corner-time estimate?",
  session: "2025 Japanese Grand Prix, Qualifying (Suzuka Circuit)",
  source: "Public Formula 1 timing and telemetry, accessed through FastF1 3.9.2",
  /** report section 6.2: SD and its driver-cluster 95 % interval, ms. */
  heldOutSd: {
    A: [95.4, 84.6, 106.6],
    B: [71.6, 65.2, 78.5],
    C: [42.8, 35.9, 49.8],
    D: [33.5, 28.6, 38.2],
    "E-time": [42.9, 36.8, 47.8],
    "E-dist": [40.5, 33.8, 46.0],
    "E-path": [39.7, 32.9, 45.3],
  } as Record<Method, readonly [number, number, number]>,
  /** report section 6.2: mean, S1 bias, S2 bias, p90 |e|, max |e|, ms. */
  heldOutRow: {
    A: [-17, 54, -88, 161, 316],
    B: [7, 70, -55, 93, 302],
    C: [-21, -19, -22, 75, 176],
    D: [-2, -0.5, -3.4, 57, 107],
    "E-time": [47, 68, 27, 102, 187],
    "E-dist": [-11, 2, -23, 65, 155],
    "E-path": [-13, -3, -23, 66, 157],
  } as Record<Method, readonly [number, number, number, number, number]>,
  /** report section 6.2: paired E-path minus D, driver-cluster bootstrap, 4,000 resamples. */
  paired: {
    sd: [6.1, 1.2, 10.1],
    rms: [8.0, 3.6, 12.2],
    meanAbs: [8.6, 3.9, 13.0],
    ePathCloser: 79,
    events: 200,
  },
  corr: { DvE: 0.18, EvC: 0.9, DvC: 0.39 },
  /** report section 6.3. */
  coverage: { modelOnly: [0.14, 0.3], withGap: [0.18, 0.34], medianModelSd: 9.4 },
  soft: [
    { sigmaEps: 1, sd: 42.3, within1: 0.2, within2: 0.36 },
    { sigmaEps: 20, sd: 42.2, within1: 0.43, within2: 0.69 },
    { sigmaEps: 35, sd: 42.1, within1: 0.6, within2: 0.92 },
    { sigmaEps: 50, sd: 42.1, within1: 0.78, within2: 0.98 },
  ],
  /** report section 5: E-path on synthetic laps, held-out |z| within 1 and 2 predicted SD (n = 48). */
  syntheticCoverage: { within1: 0.71, within2: 0.98, n: 48 },
  /** report section 5: synthetic per-lap RMS, ms (mean over 24 laps). */
  syntheticRms: { A: 205, B: 38, C: 16, D: 22, "E-time": 15, "E-dist": 10, "E-path": 7.7 } as Record<Method, number>,
  /** report section 6.1. */
  eligibility: { rows: 292, eligible: 100, drivers: 20, teams: 10, Q1: 52, Q2: 28, Q3: 20 },
  /** report section 7.2: E-path S2 bias and its driver-cluster interval, ms. */
  ePathS2Bias: [-22.6, -30.1, -14.6],
  /** M02a, docs/research/m02-history/m02a_spatial_geometry_report.md section 1.3, metres. */
  distanceEstimates: [
    { label: "FastF1 add_distance()", how: "the M01 figures: rectangle rule, stops at the last sample", VER: 5781.9, NOR: 5775.6 },
    { label: "Trapezoid, car samples", how: "between the first and the last sample only", VER: 5769.3, NOR: 5743.3 },
    { label: "Trapezoid, lap boundaries", how: "extended to the exact official start and finish", VER: 5789.6, NOR: 5777.2 },
    { label: "Position polyline, X/Y", how: "chord length through the position samples", VER: 5778.0, NOR: 5773.6 },
    { label: "Position polyline, X/Y/Z", how: "the same, with height", VER: 5782.3, NOR: 5776.5 },
    { label: "Cubic spline through X/Y", how: "a smooth curve in time through the positions", VER: 5792.4, NOR: 5781.6 },
  ],
  referenceLineM: 5769.4,
  publishedM: 5807,
  /** M02a sections 1 and 3: Method A over the full lap. */
  methodAEndS: 0.174,
  officialGapS: 0.012,
  /** M02a: median distance of every driver's fastest lap from VER's raw path, m; along-track jitter. */
  lateralMedianM: [0.07, 0.09],
  jitterM: 2.3,
  jitterMs: 33,
  /** M04 (Baku), later evidence: held-out SD, ms, unresolved; engineering/measurement-uncertainty.md and docs/project-state.md (M04). */
  baku: { D: 56.9, EPath: 50.2 },
} as const;

/** Index of the value nearest to `v` in an ascending array (binary search). */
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

const abs = (v: number, d: number) =>
  Math.abs(v).toLocaleString("en-GB", { minimumFractionDigits: d, maximumFractionDigits: d });

/** Formatting with a true minus sign; zero is never signed. */
export const fmt = {
  n: (v: number, d = 0) => {
    const s = abs(v, d);
    return v < 0 && Number(s.replace(/,/g, "")) !== 0 ? `−${s}` : s;
  },
  signed: (v: number, d = 0) => {
    const s = abs(v, d);
    if (Number(s.replace(/,/g, "")) === 0) return s;
    return v < 0 ? `−${s}` : `+${s}`;
  },
  pct: (v: number) => `${Math.round(v * 100)} %`,
};
