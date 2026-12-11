// Reference geometry and gap-aware series lookups.
//
// Nothing here bridges a gap: a continuous channel or a replay position is interpolated only
// between two adjacent samples that both lie inside one supported coverage interval, with no
// break_before for that key between them, and with no null on either side. Discrete channels
// hold the latest sample at or before the requested value, inside coverage.

import type { ChannelKey, LapSeries, RefPoint, SeriesPoint } from "./contract";

/** The contract's limit on the time between two samples that may be bridged. */
export const MAX_ADJACENCY_MS = 600;

// ------------------------------------------------------------------ reference line

export type LineSample = { x: number; y: number; heading: number };

/**
 * The reference point at a station, in the provider frame (y up). `heading` is the direction of
 * travel in radians, counter-clockwise from +x. The station wraps modulo the lap length, which
 * defaults to the last point's station. Null for an empty or degenerate line.
 */
export function stationToXY(line: RefPoint[], stationM: number, lengthM?: number): LineSample | null {
  const n = line.length;
  if (n < 2 || !Number.isFinite(stationM)) return null;
  const last = line[n - 1];
  const length = lengthM !== undefined && Number.isFinite(lengthM) && lengthM > 0 ? lengthM : last.station_m;
  if (!(length > 0)) return null;
  const s = ((stationM % length) + length) % length;

  // The last i with line[i].station_m <= s.
  let lo = 0;
  let hi = n - 1;
  while (lo < hi) {
    const mid = (lo + hi + 1) >> 1;
    if (line[mid].station_m <= s) lo = mid;
    else hi = mid - 1;
  }
  const a = line[lo];
  // Beyond the last point of an open line, close back to the first point.
  const b: RefPoint =
    lo + 1 < n ? line[lo + 1] : { station_m: length, x_m: line[0].x_m, y_m: line[0].y_m };
  const span = b.station_m - a.station_m;
  const f = span > 0 ? Math.min(Math.max((s - a.station_m) / span, 0), 1) : 0;
  const dx = b.x_m - a.x_m;
  const dy = b.y_m - a.y_m;
  return {
    x: a.x_m + f * dx,
    y: a.y_m + f * dy,
    heading: dx === 0 && dy === 0 ? 0 : Math.atan2(dy, dx),
  };
}

export type Projector = {
  /** Provider coordinates (metres, y up) to box coordinates (y down), rotated and fitted. */
  toScreen(x: number, y: number): [number, number];
  /** A provider-frame heading as a screen angle in radians (SVG convention, clockwise from +x). */
  screenHeading(heading: number): number;
  box: { w: number; h: number };
};

/**
 * Rotate counter-clockwise by `rotationDeg` about the line centroid, then fit the line into the
 * box with one uniform scale and `pad` on every side. North is up: the y axis is flipped.
 */
export function makeProjector(
  line: RefPoint[],
  rotationDeg: number,
  box: { w: number; h: number; pad: number },
): Projector {
  const rot = Number.isFinite(rotationDeg) ? (rotationDeg * Math.PI) / 180 : 0;
  const cos = Math.cos(rot);
  const sin = Math.sin(rot);
  const n = line.length;
  let cx = 0;
  let cy = 0;
  for (const p of line) {
    cx += p.x_m;
    cy += p.y_m;
  }
  if (n > 0) {
    cx /= n;
    cy /= n;
  }
  const rotate = (x: number, y: number): [number, number] => {
    const dx = x - cx;
    const dy = y - cy;
    return [dx * cos - dy * sin, dx * sin + dy * cos];
  };

  let minX = Infinity;
  let maxX = -Infinity;
  let minY = Infinity;
  let maxY = -Infinity;
  for (const p of line) {
    const [rx, ry] = rotate(p.x_m, p.y_m);
    if (rx < minX) minX = rx;
    if (rx > maxX) maxX = rx;
    if (ry < minY) minY = ry;
    if (ry > maxY) maxY = ry;
  }
  if (n === 0) {
    minX = maxX = minY = maxY = 0;
  }
  const spanX = maxX - minX;
  const spanY = maxY - minY;
  const availW = Math.max(box.w - 2 * box.pad, 1);
  const availH = Math.max(box.h - 2 * box.pad, 1);
  const scales = [spanX > 0 ? availW / spanX : Infinity, spanY > 0 ? availH / spanY : Infinity];
  const scale = Math.min(...scales);
  const k = Number.isFinite(scale) ? scale : 1;
  // Centre the fitted line inside the box.
  const offX = box.pad + (availW - spanX * k) / 2;
  const offY = box.pad + (availH - spanY * k) / 2;

  return {
    toScreen(x, y) {
      const [rx, ry] = rotate(x, y);
      return [offX + (rx - minX) * k, offY + (maxY - ry) * k];
    },
    screenHeading(heading) {
      return -(heading + rot);
    },
    box: { w: box.w, h: box.h },
  };
}

// ------------------------------------------------------------------ coverage

type Interval = [number, number];

/** The coverage interval of `key` that contains `at` (ends inclusive), or null. */
function intervalAt(s: LapSeries, key: ChannelKey | "position", at: number): Interval | null {
  const list = s.coverage[key];
  if (!list || !Number.isFinite(at)) return null;
  for (const iv of list) if (at >= iv[0] && at <= iv[1]) return iv;
  return null;
}

/** True where `key` has supported coverage at the axis value. */
export function covered(s: LapSeries, key: ChannelKey | "position", at: number): boolean {
  return intervalAt(s, key, at) !== null;
}

const inside = (iv: Interval, v: number) => v >= iv[0] && v <= iv[1];

// ------------------------------------------------------------------ axis helpers

export type Axis = "elapsed" | "distance";

/** The axis a series is on: elapsed when its points carry elapsed_ms, otherwise distance. */
function axisOf(s: LapSeries, override?: Axis): Axis {
  if (override) return override;
  const first = s.points[0];
  return first && typeof first.elapsed_ms !== "number" ? "distance" : "elapsed";
}

function axisValue(p: SeriesPoint, axis: Axis): number {
  const v = axis === "elapsed" ? p.elapsed_ms : p.station_m;
  return v === null ? Infinity : v;
}

/**
 * Index of the last point whose axis value is at or before `at`, or -1.
 * Points are ordered by axis value (the contract's strictly increasing coordinates).
 */
function lastAtOrBefore(points: SeriesPoint[], axis: Axis, at: number): number {
  let lo = 0;
  let hi = points.length - 1;
  let found = -1;
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    if (axisValue(points[mid], axis) <= at) {
      found = mid;
      lo = mid + 1;
    } else {
      hi = mid - 1;
    }
  }
  return found;
}

// ------------------------------------------------------------------ replay position

/**
 * The reference station of a role at an elapsed time, for the replay marker.
 *
 * The station is non-null only when it can be supported: the time lies inside a `position`
 * coverage interval that also holds both bracketing samples, both have a station, the later
 * sample does not break `position`, the two are at most 600 ms apart and the station does not
 * decrease by more than half a lap between them (a start/finish wrap: never interpolated).
 * `finished` becomes true at or after the last position coverage and at or after the last
 * sample. The boundary is inclusive so a driver reads Finished from its own last sample
 * onwards, including when the elapsed time equals that sample exactly (boundary consistency:
 * a role is never both at its last sample and still running).
 */
export function roleStationAt(
  s: LapSeries,
  elapsedMs: number,
  lengthM?: number,
): { stationM: number | null; finished: boolean } {
  const points = s.points;
  const nothing = { stationM: null, finished: false };
  if (points.length === 0 || !Number.isFinite(elapsedMs)) return nothing;

  const lastPoint = points[points.length - 1];
  const lastElapsed = lastPoint.elapsed_ms;
  let coverageEnd = -Infinity;
  for (const iv of s.coverage.position ?? []) if (iv[1] > coverageEnd) coverageEnd = iv[1];
  const finished = lastElapsed !== null && elapsedMs >= coverageEnd && elapsedMs >= lastElapsed;
  if (finished) return { stationM: null, finished: true };

  const iv = intervalAt(s, "position", elapsedMs);
  if (!iv) return nothing;
  const i = lastAtOrBefore(points, "elapsed", elapsedMs);
  if (i < 0) return nothing;
  const prev = points[i];
  if (prev.elapsed_ms === null || prev.station_m === null || !inside(iv, prev.elapsed_ms)) return nothing;
  if (prev.elapsed_ms === elapsedMs) return { stationM: prev.station_m, finished: false };

  const next = points[i + 1];
  if (!next || next.elapsed_ms === null || next.station_m === null) return nothing;
  if (!inside(iv, next.elapsed_ms)) return nothing;
  if (next.break_before.includes("position")) return nothing;
  if (next.elapsed_ms - prev.elapsed_ms > MAX_ADJACENCY_MS) return nothing;

  let lap = lengthM;
  if (lap === undefined || !Number.isFinite(lap) || lap <= 0) {
    lap = 0;
    for (const p of points) if (p.station_m !== null && p.station_m > lap) lap = p.station_m;
  }
  if (prev.station_m - next.station_m > lap / 2) return nothing; // a wrap, never bridged

  const f = (elapsedMs - prev.elapsed_ms) / (next.elapsed_ms - prev.elapsed_ms);
  return { stationM: prev.station_m + f * (next.station_m - prev.station_m), finished: false };
}

// ------------------------------------------------------------------ channel reads

/**
 * A channel value at an axis value (elapsed ms or reference metres, taken from the series).
 *
 * Discrete channels (brake, gear) return the latest sample at or before the axis value, inside
 * that channel's coverage; a null sample reads null. Continuous channels interpolate linearly
 * between the bracketing samples only when both are non-null numbers, both lie in the coverage
 * interval that holds the axis value, the later sample has no break_before for this key and, on
 * the elapsed axis, the two are at most 600 ms apart. Anything else is null: gaps stay gaps.
 */
export function valueAt(
  s: LapSeries,
  at: number,
  key: ChannelKey,
  kind: "continuous" | "discrete",
  axisOverride?: Axis,
): number | boolean | null {
  const points = s.points;
  if (points.length === 0 || !Number.isFinite(at)) return null;
  const axis = axisOf(s, axisOverride);
  const iv = intervalAt(s, key, at);
  if (!iv) return null;
  const i = lastAtOrBefore(points, axis, at);
  if (i < 0) return null;
  const prev = points[i];
  const prevAt = axisValue(prev, axis);
  const prevValue = prev.values[key] ?? null;
  if (!inside(iv, prevAt)) return null;

  if (kind === "discrete") {
    // Hold the sample only up to the next one: a break for this key before it ends the hold.
    if (prevAt !== at && points[i + 1]?.break_before.includes(key)) return null;
    return prevValue;
  }

  if (typeof prevValue !== "number") return null;
  if (prevAt === at) return prevValue;
  const next = points[i + 1];
  if (!next) return null;
  const nextAt = axisValue(next, axis);
  const nextValue = next.values[key] ?? null;
  if (typeof nextValue !== "number" || !Number.isFinite(nextAt)) return null;
  if (!inside(iv, nextAt)) return null;
  if (next.break_before.includes(key)) return null;
  if (axis === "elapsed" && nextAt - prevAt > MAX_ADJACENCY_MS) return null;
  const f = (at - prevAt) / (nextAt - prevAt);
  return prevValue + f * (nextValue - prevValue);
}
