/**
 * Illustrative corner for the APEX logo reveal: LAB PROTOTYPE.
 *
 * A plan view of one right-hand corner: entry straight, constant-radius arc
 * and exit straight, with track edges, kerbs and a racing line running outside,
 * inside at a late apex, then outside again. The geometry is illustrative
 * artwork in the reference image's pixel frame (see geometry.ts). It is not a
 * real circuit and carries no data.
 *
 * Coordinates are SVG (y down). A heading h points along (cos h, sin h). For a
 * right-hand (clockwise on screen) turn, the centre of curvature lies on the
 * right of travel; the left normal is (sin h, -cos h).
 */
import { arcCentreline, type Point } from "./geometry";

const DEG = Math.PI / 180;

export const CORNER = {
  centre: [310, 170] as Point,
  radius: 100,
  headingIn: -38 * DEG,
  headingOut: 62 * DEG,
  entryLength: 190,
  exitLength: 110,
  halfWidth: 20,
} as const;

/** Lateral offsets of the racing line, as fractions of the half-width. */
const OUTSIDE = 0.82;
const INSIDE = -0.86;

/** Number of points used for the line and for the morph into the logo arc. */
export const LINE_SAMPLES = 180;

interface CentreSample {
  p: Point;
  h: number;
  s: number;
}

function centreline(step = 1): { samples: CentreSample[]; sArcStart: number; sArcEnd: number } {
  const { centre, radius, headingIn, headingOut, entryLength, exitLength } = CORNER;
  const [cx, cy] = centre;
  const arcPoint = (h: number): Point => [cx + radius * Math.sin(h), cy - radius * Math.cos(h)];
  const p0 = arcPoint(headingIn);
  const p1 = arcPoint(headingOut);
  const start: Point = [
    p0[0] - entryLength * Math.cos(headingIn),
    p0[1] - entryLength * Math.sin(headingIn),
  ];
  const arcLength = radius * (headingOut - headingIn);
  const total = entryLength + arcLength + exitLength;
  const samples: CentreSample[] = [];
  for (let s = 0; s <= total + 1e-9; s += step) {
    if (s <= entryLength) {
      samples.push({
        p: [start[0] + s * Math.cos(headingIn), start[1] + s * Math.sin(headingIn)],
        h: headingIn,
        s,
      });
    } else if (s <= entryLength + arcLength) {
      const h = headingIn + (s - entryLength) / radius;
      samples.push({ p: arcPoint(h), h, s });
    } else {
      const d = s - entryLength - arcLength;
      samples.push({
        p: [p1[0] + d * Math.cos(headingOut), p1[1] + d * Math.sin(headingOut)],
        h: headingOut,
        s,
      });
    }
  }
  return { samples, sArcStart: entryLength, sArcEnd: entryLength + arcLength };
}

function offset(sample: CentreSample, o: number): Point {
  const [x, y] = sample.p;
  return [x + o * Math.sin(sample.h), y - o * Math.cos(sample.h)];
}

/** Smooth step between two offsets (cosine ease). */
function blend(a: number, b: number, t: number): number {
  const k = (1 - Math.cos(Math.PI * Math.min(1, Math.max(0, t)))) / 2;
  return a + (b - a) * k;
}

export interface CornerGeometry {
  outerEdge: Point[];
  innerEdge: Point[];
  kerbApex: Point[];
  kerbExit: Point[];
  /** Racing line resampled to LINE_SAMPLES points, evenly spaced by length. */
  racingLine: Point[];
  /** Position of the apex along the racing line, 0 to 1 by length. */
  apexU: number;
}

export function buildCorner(): CornerGeometry {
  const { halfWidth: w } = CORNER;
  const { samples, sArcStart, sArcEnd } = centreline(1);
  const arcLen = sArcEnd - sArcStart;
  const sTurnIn = sArcStart - 46;
  const sApex = sArcStart + 0.6 * arcLen; // late apex
  const sTrackOut = sArcEnd + 52;

  const lateral = (s: number): number => {
    if (s <= sTurnIn) return OUTSIDE * w;
    if (s <= sApex) return blend(OUTSIDE * w, INSIDE * w, (s - sTurnIn) / (sApex - sTurnIn));
    if (s <= sTrackOut) return blend(INSIDE * w, OUTSIDE * w, (s - sApex) / (sTrackOut - sApex));
    return OUTSIDE * w;
  };

  const raw = samples.map((c) => offset(c, lateral(c.s)));
  const apexIndex = samples.reduce(
    (best, c, i) => (lateral(c.s) < lateral(samples[best].s) ? i : best),
    0,
  );
  const lengths = cumulative(raw);
  const apexU = lengths[apexIndex] / lengths[lengths.length - 1];

  const inArc = (lo: number, hi: number) => samples.filter((c) => c.s >= lo && c.s <= hi);
  return {
    outerEdge: samples.map((c) => offset(c, w)),
    innerEdge: samples.map((c) => offset(c, -w)),
    kerbApex: inArc(sArcStart + 0.22 * arcLen, sArcEnd - 0.08 * arcLen).map((c) =>
      offset(c, -(w - 2.2)),
    ),
    kerbExit: inArc(sArcEnd - 6, sArcEnd + 64).map((c) => offset(c, w - 2.2)),
    racingLine: resample(raw, LINE_SAMPLES),
    apexU,
  };
}

/** The logo arc centreline with the same number of points as the racing line. */
export function logoArcLine(): Point[] {
  return arcCentreline(LINE_SAMPLES);
}

function cumulative(points: readonly Point[]): number[] {
  const out = [0];
  for (let i = 1; i < points.length; i++) {
    const [x0, y0] = points[i - 1];
    const [x1, y1] = points[i];
    out.push(out[i - 1] + Math.hypot(x1 - x0, y1 - y0));
  }
  return out;
}

/** Resample a polyline to n points evenly spaced by length. */
export function resample(points: readonly Point[], n: number): Point[] {
  const lengths = cumulative(points);
  const total = lengths[lengths.length - 1];
  const out: Point[] = [];
  let j = 1;
  for (let i = 0; i < n; i++) {
    const target = (total * i) / (n - 1);
    while (j < lengths.length - 1 && lengths[j] < target) j++;
    const span = lengths[j] - lengths[j - 1] || 1;
    const t = (target - lengths[j - 1]) / span;
    const [x0, y0] = points[j - 1];
    const [x1, y1] = points[j];
    out.push([x0 + (x1 - x0) * t, y0 + (y1 - y0) * t]);
  }
  return out;
}

/** Point-by-point interpolation between two polylines of equal length. */
export function lerpPolyline(a: readonly Point[], b: readonly Point[], t: number): Point[] {
  return a.map(([ax, ay], i) => {
    const [bx, by] = b[i];
    return [ax + (bx - ax) * t, ay + (by - ay) * t];
  });
}

/** The point at fraction u (0 to 1) of a polyline's samples. */
export function pointAlong(points: readonly Point[], u: number): Point {
  const f = Math.min(1, Math.max(0, u)) * (points.length - 1);
  const i = Math.min(points.length - 2, Math.floor(f));
  const t = f - i;
  const [x0, y0] = points[i];
  const [x1, y1] = points[i + 1];
  return [x0 + (x1 - x0) * t, y0 + (y1 - y0) * t];
}

export function pointsPath(points: readonly Point[]): string {
  return points
    .map(([x, y], i) => `${i === 0 ? "M" : "L"}${x.toFixed(2)} ${y.toFixed(2)}`)
    .join(" ");
}
