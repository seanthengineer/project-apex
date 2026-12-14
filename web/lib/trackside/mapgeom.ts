// Map geometry for the circuit instrument: the projected reference line, zone segments, the
// nearest station to a pointer and the frame (position and normal) at a station. Pure and
// DOM-free so it can be tested without a browser.
//
// Everything is in the SVG user space of the map's viewBox (y down, rotation applied). Station
// metres come only from the registered reference line; nothing here is a timing quantity.

import type { RefPoint, Reference, Zone } from "./contract";
import { makeProjector, stationToXY } from "./geometry";
import type { Projector } from "./geometry";

/** The map's viewBox. Every overlay is positioned in these units. */
export const VIEW = { w: 1000, h: 720, pad: 72 } as const;

export type ScreenPoint = { x: number; y: number; station: number };

export type MapGeometry = {
  projector: Projector;
  lengthM: number;
  /** The line in screen space, with its station, closed back to the start when the line is open. */
  points: ScreenPoint[];
  /** The whole line as an SVG path. */
  d: string;
  /** Centroid of the projected line: labels that must stay clear of the loop point away from it. */
  centroid: { x: number; y: number };
  /** Screen units per reference metre. */
  unitsPerMetre: number;
};

const r1 = (v: number) => Math.round(v * 10) / 10;

/** Orient the wide workstation view for scale, using only rigid rotation. */
export function wideMapRotation(reference: Reference): number {
  const line = reference.line;
  const base = reference.rotation_deg;
  if (line.length < 2) return base;
  let best = base;
  let size = 0;
  // Choose once per reference, so resizing or opening fullscreen does not rotate the map.
  const well = { w: 1000, h: 380, pad: 45 };
  for (let step = 0; step < 12; step++) {
    const angle = base + 15 * step;
    const projector = makeProjector(line, angle, well);
    const [x, y] = projector.toScreen(0, 0);
    const [x2, y2] = projector.toScreen(1, 0);
    const scale = Math.hypot(x2 - x, y2 - y);
    if (scale <= size) continue;
    const [, startY] = projector.toScreen(line[0].x_m, line[0].y_m);
    best = startY < well.h / 2 ? angle + 180 : angle;
    size = scale;
  }
  return best;
}

function pathOf(points: ScreenPoint[]): string {
  let d = "";
  for (let i = 0; i < points.length; i++) {
    d += `${i === 0 ? "M" : "L"}${r1(points[i].x)} ${r1(points[i].y)}`;
  }
  return d;
}

/** Null when the reference has no usable line. */
export function buildMapGeometry(reference: Reference, viewport: { w: number; h: number; pad: number } = VIEW, rotation = reference.rotation_deg): MapGeometry | null {
  const line: RefPoint[] = reference.line;
  if (line.length < 2 || !(reference.length_m > 0)) return null;
  const projector = makeProjector(line, rotation, viewport);
  const points: ScreenPoint[] = line.map((p) => {
    const [x, y] = projector.toScreen(p.x_m, p.y_m);
    return { x, y, station: p.station_m };
  });
  // An open line closes back to its first point at the lap length (as stationToXY does).
  const last = points[points.length - 1];
  if (last.station < reference.length_m - 1e-6) {
    points.push({ x: points[0].x, y: points[0].y, station: reference.length_m });
  }
  let cx = 0;
  let cy = 0;
  for (const p of points) {
    cx += p.x;
    cy += p.y;
  }
  cx /= points.length;
  cy /= points.length;
  const [ox, oy] = projector.toScreen(0, 0);
  const [px, py] = projector.toScreen(1, 0);
  const unitsPerMetre = Math.hypot(px - ox, py - oy) || 1;
  return {
    projector,
    lengthM: reference.length_m,
    points,
    d: pathOf(points),
    centroid: { x: cx, y: cy },
    unitsPerMetre,
  };
}

// ------------------------------------------------------------------ station frames

export type StationFrame = {
  x: number;
  y: number;
  /** Unit direction of travel in screen space. */
  tx: number;
  ty: number;
  /** Unit normal to the left of travel on screen, (ty, -tx) with y down. */
  nx: number;
  ny: number;
};

/** Position, direction and normal at a reference station. Null for a degenerate line. */
export function frameAt(geometry: MapGeometry, reference: Reference, stationM: number): StationFrame | null {
  const p = stationToXY(reference.line, stationM, reference.length_m);
  if (!p) return null;
  const [x, y] = geometry.projector.toScreen(p.x, p.y);
  const h = geometry.projector.screenHeading(p.heading);
  const tx = Math.cos(h);
  const ty = Math.sin(h);
  return { x, y, tx, ty, nx: ty, ny: -tx };
}

/** The normal of a frame, flipped when needed so it points away from the loop's centroid. */
export function outwardNormal(geometry: MapGeometry, f: StationFrame): { x: number; y: number } {
  const dot = f.nx * (f.x - geometry.centroid.x) + f.ny * (f.y - geometry.centroid.y);
  return dot >= 0 ? { x: f.nx, y: f.ny } : { x: -f.nx, y: -f.ny };
}

// ------------------------------------------------------------------ nearest station

/** The station on the line nearest to a point in screen space, and its distance. */
export function nearestStation(
  geometry: MapGeometry,
  x: number,
  y: number,
): { stationM: number; distance: number } | null {
  const pts = geometry.points;
  if (pts.length < 2) return null;
  let best = Infinity;
  let station = 0;
  for (let i = 0; i + 1 < pts.length; i++) {
    const a = pts[i];
    const b = pts[i + 1];
    const dx = b.x - a.x;
    const dy = b.y - a.y;
    const len2 = dx * dx + dy * dy;
    const t = len2 > 0 ? Math.min(Math.max(((x - a.x) * dx + (y - a.y) * dy) / len2, 0), 1) : 0;
    const qx = a.x + t * dx;
    const qy = a.y + t * dy;
    const d2 = (x - qx) * (x - qx) + (y - qy) * (y - qy);
    if (d2 < best) {
      best = d2;
      station = a.station + t * (b.station - a.station);
    }
  }
  return { stationM: station, distance: Math.sqrt(best) };
}

// ------------------------------------------------------------------ zones

/** True when a station lies in a zone's span, which may wrap through the start/finish line. */
export function inZone(zone: Zone, stationM: number, lengthM: number): boolean {
  if (!Number.isFinite(stationM) || !(lengthM > 0)) return false;
  const s = ((stationM % lengthM) + lengthM) % lengthM;
  const start = zone.start_m;
  const end = zone.end_m;
  if (end - start >= lengthM - 1e-6) return true; // the span covers the whole lap
  const a = ((start % lengthM) + lengthM) % lengthM;
  const b = ((end % lengthM) + lengthM) % lengthM;
  return a <= b ? s >= a && s < b : s >= a || s < b;
}

/** The first zone containing a station, or null. */
export function zoneAt(zones: Zone[], stationM: number, lengthM: number): Zone | null {
  for (const z of zones) if (inZone(z, stationM, lengthM)) return z;
  return null;
}

/** The station half way along a zone, wrapping through the start/finish line when it does. */
export function zoneMid(zone: Zone, lengthM: number): number {
  const span = zone.end_m >= zone.start_m ? zone.end_m - zone.start_m : zone.end_m + lengthM - zone.start_m;
  const mid = zone.start_m + Math.min(span, lengthM) / 2;
  return ((mid % lengthM) + lengthM) % lengthM;
}

/** The part of the line inside a zone as an SVG path (empty when nothing lies inside). */
export function zonePath(geometry: MapGeometry, reference: Reference, zone: Zone): string {
  const L = geometry.lengthM;
  const wraps = zone.end_m < zone.start_m;
  const spans: Array<[number, number]> = wraps
    ? [
        [zone.start_m, L],
        [0, zone.end_m],
      ]
    : [[zone.start_m, Math.min(zone.end_m, L)]];
  let d = "";
  for (const [from, to] of spans) {
    if (!(to > from)) continue;
    const run: ScreenPoint[] = [];
    const first = frameAt(geometry, reference, from);
    if (first) run.push({ x: first.x, y: first.y, station: from });
    for (const p of geometry.points) {
      if (p.station > from && p.station < to) run.push(p);
    }
    // A span that ends exactly at the lap length must close on the line's last position.
    const lastFrame = to >= L ? frameAt(geometry, reference, L - 1e-6) : frameAt(geometry, reference, to);
    if (lastFrame) run.push({ x: lastFrame.x, y: lastFrame.y, station: to });
    d += pathOf(run);
  }
  return d;
}
