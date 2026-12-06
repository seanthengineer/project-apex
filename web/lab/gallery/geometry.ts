/**
 * Geometry of the Research Lab card arc (M10 Research Lab Prototype 01).
 *
 * The milestone cards ride on one circle: the corner arc of the APEX mark
 * (lab/mark/geometry.ts), scaled up until it spans the screen. Each card has
 * a station s along the arc (s = 0 for M01, 1 for M02, ...; a supplement such
 * as M08A sits closer to its parent). A station is drawn at angle s * step
 * clockwise from the top of the circle, and the whole sequence turns about the
 * circle's centre so that the active station is always at the crest, the apex.
 *
 * Units: px for lengths, radians for angles. Everything here is layout; no
 * value is a measurement of a car, a lap or a circuit.
 */

export type ArcPreset = {
  /** Circle radius, px. */
  R: number;
  /** Angle between neighbouring stations, rad (arc pitch = R * step). */
  step: number;
};

/**
 * Wide screens: a 1500 px circle with 360 px between stations, so the
 * neighbours either side of the apex lean 13.8 degrees and drop 43 px.
 * Narrow screens: a tighter 760 px circle (19.6 degrees between stations),
 * so the neighbours peek in at the screen edges, lower and leaning harder.
 * The values must match the --R and --step custom properties in
 * gallery.module.css.
 */
export const WIDE: ArcPreset = { R: 1500, step: 0.24 };
export const NARROW: ArcPreset = { R: 760, step: 0.342 };

/** Spacing between a chapter and its supplement, in stations. */
export const SUPPLEMENT_SPACING = 0.8;

/** Station of every item, in order. Supplements follow their parent more closely. */
export function stationsOf(items: readonly { supplements?: string }[]): number[] {
  const out: number[] = [];
  let s = 0;
  items.forEach((item, i) => {
    if (i > 0) s += item.supplements || items[i - 1].supplements ? SUPPLEMENT_SPACING : 1;
    out.push(s);
  });
  return out;
}

/**
 * Scroll stops are evenly spaced (one per card); stations are not. Map a
 * fractional stop index k to a station, linearly between neighbouring stops.
 */
export function stationAt(stations: readonly number[], k: number): number {
  const n = stations.length;
  if (n === 1) return stations[0];
  if (k <= 0) return stations[0] + k * (stations[1] - stations[0]);
  if (k >= n - 1) return stations[n - 1] + (k - (n - 1)) * (stations[n - 1] - stations[n - 2]);
  const i = Math.floor(k);
  return stations[i] + (k - i) * (stations[i + 1] - stations[i]);
}

/** Point on the circle (centre at the origin, y down) at angle a from the top, clockwise. */
function at(R: number, a: number): [number, number] {
  return [R * Math.sin(a), -R * Math.cos(a)];
}

const fmt = (v: number) => (Math.round(v * 10) / 10).toString();

/**
 * Thickness along the blade, u in [0, 1]: a hairline at the first chapter
 * growing towards the latest, the same taper law as the APEX mark's arc
 * (arcThickness in lab/mark/geometry.ts), scaled to this size.
 */
export function bladeThickness(u: number): number {
  return 0.5 + 4.5 * Math.pow(Math.max(0, Math.min(1, u)), 1.15);
}

/**
 * The tapered blade between stations s0 and s1, as filled outlines.
 * Returned in pieces so that each can carry its own colour along the arc.
 */
export function bladePieces(
  { R, step }: ArcPreset,
  s0: number,
  s1: number,
  pieces = 48,
  samplesPerPiece = 4,
): { d: string; u: number }[] {
  const out: { d: string; u: number }[] = [];
  for (let p = 0; p < pieces; p++) {
    const outer: string[] = [];
    const inner: string[] = [];
    for (let j = 0; j <= samplesPerPiece; j++) {
      const u = (p + j / samplesPerPiece) / pieces;
      const a = (s0 + (s1 - s0) * u) * step;
      const half = bladeThickness(u) / 2;
      const [ox, oy] = at(R + half, a);
      const [ix, iy] = at(R - half, a);
      outer.push(`${fmt(ox)} ${fmt(oy)}`);
      inner.unshift(`${fmt(ix)} ${fmt(iy)}`);
    }
    out.push({ d: `M${outer.join("L")}L${inner.join("L")}Z`, u: (p + 0.5) / pieces });
  }
  return out;
}

/** A short radial tick across the arc at station s (len px, centred offset px inside the line). */
export function tickPath({ R, step }: ArcPreset, s: number, len: number, offset = 0): string {
  const a = s * step;
  const [x0, y0] = at(R - offset - len / 2, a);
  const [x1, y1] = at(R - offset + len / 2, a);
  return `M${fmt(x0)} ${fmt(y0)}L${fmt(x1)} ${fmt(y1)}`;
}

/** An arc of radius r between stations s0 and s1 (the supplement bracket). */
export function arcPath({ step }: ArcPreset, r: number, s0: number, s1: number): string {
  const [x0, y0] = at(r, s0 * step);
  const [x1, y1] = at(r, s1 * step);
  const large = Math.abs(s1 - s0) * step > Math.PI ? 1 : 0;
  return `M${fmt(x0)} ${fmt(y0)}A${fmt(r)} ${fmt(r)} 0 ${large} 1 ${fmt(x1)} ${fmt(y1)}`;
}

/**
 * The amber terminal beyond the latest station: the APEX mark's terminal
 * (TERMINAL in lab/mark/geometry.ts), a small quadrilateral that continues
 * the blade, placed along the tangent at station s.
 */
export function terminalPath({ R, step }: ArcPreset, s: number): string {
  const a = s * step;
  // Local frame: t along the tangent (clockwise), n outward along the radius.
  const tx = Math.cos(a);
  const ty = Math.sin(a);
  const nx = Math.sin(a);
  const ny = -Math.cos(a);
  const [cx, cy] = at(R, a);
  // The mark's terminal, re-expressed in (t, n) and scaled 1.4x.
  const local: [number, number][] = [
    [8, 6],
    [22, 2.5],
    [11, -4.5],
    [-5, -4.5],
  ];
  const pts = local.map(([t, n]) => [cx + 1.4 * (t * tx + n * nx), cy + 1.4 * (t * ty + n * ny)]);
  return `M${pts.map(([x, y]) => `${fmt(x)} ${fmt(y)}`).join("L")}Z`;
}

/**
 * The blade's colour at u: graphite silver along most of its length, warming
 * to the Research Lab amber over the last fifth (the APEX mark's silver-to-
 * amber arc). Returns a CSS colour.
 */
export function bladeColour(u: number): string {
  const silver = [118, 132, 148];
  const bright = [206, 216, 224];
  const amber = [222, 165, 76];
  const mix = (a: number[], b: number[], t: number) => a.map((v, i) => Math.round(v + (b[i] - v) * t));
  const c = u < 0.8 ? mix(silver, bright, u / 0.8) : mix(bright, amber, (u - 0.8) / 0.2);
  return `rgb(${c[0]} ${c[1]} ${c[2]})`;
}
