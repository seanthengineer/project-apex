/**
 * LAB PROTOTYPE (M10 Stage 2): procedural geometry for the rendering
 * feasibility test article. It is a generic cambered wing element (NACA
 * 4-digit section) with endplates: a stand-in for "a carbon racing part" so
 * that delivery options can be measured. It is NOT a car, NOT a car part
 * design and NOT derived from any regulation or team geometry.
 *
 * Units are arbitrary scene units (the span is 1.8). Axes: span along X,
 * thickness along Y, chord along Z (leading edge towards -Z).
 */
import * as THREE from "three";

export type Section = { m: number; p: number; t: number };

/** NACA 6412: 6 % camber at 40 % chord, 12 % thickness. */
export const SECTION: Section = { m: 0.06, p: 0.4, t: 0.12 };

export const WING = {
  span: 1.8,
  chord: 0.42,
  /** Tip sweep (chord-wise offset at the tips), scene units. */
  sweep: 0.1,
  /** Washout at the tips, radians. */
  tipTwist: (5 * Math.PI) / 180,
  /** Incidence of the whole element, radians (inverted: downforce). */
  incidence: (-7 * Math.PI) / 180,
} as const;

/**
 * Closed-trailing-edge NACA 4-digit profile, chord 0..1, as one ring: upper
 * surface from the trailing edge to the leading edge, then the lower surface
 * back to the trailing edge. Cosine spacing clusters points at both edges.
 * Inverted (camber below the chord line) because the element makes downforce.
 * Returns [x, y] pairs; the first and last points coincide at the TE.
 */
export function profileRing(n: number, s: Section = SECTION): [number, number][] {
  const xs = Array.from({ length: n }, (_, i) => 0.5 * (1 - Math.cos((Math.PI * i) / (n - 1))));
  const at = (x: number) => {
    const yt =
      5 * s.t * (0.2969 * Math.sqrt(x) - 0.126 * x - 0.3516 * x ** 2 + 0.2843 * x ** 3 - 0.1036 * x ** 4);
    const fore = x < s.p;
    const k = fore ? s.m / s.p ** 2 : s.m / (1 - s.p) ** 2;
    const yc = fore ? k * (2 * s.p * x - x * x) : k * (1 - 2 * s.p + 2 * s.p * x - x * x);
    const th = Math.atan(2 * k * (s.p - x));
    // Inverted section: negate camber line and slope.
    return {
      u: [x - yt * Math.sin(-th), -yc + yt * Math.cos(-th)] as [number, number],
      l: [x + yt * Math.sin(-th), -yc - yt * Math.cos(-th)] as [number, number],
    };
  };
  const upper = xs.map((x) => at(x).u).reverse(); // TE -> LE
  const lower = xs.slice(1).map((x) => at(x).l); // LE (exclusive) -> TE
  return [...upper, ...lower];
}

/** Place a chord-normalised profile point at span station s (0..1). */
function place([px, py]: [number, number], s: number, out: THREE.Vector3) {
  const e = 2 * s - 1; // -1 .. 1 across the span
  const c = WING.chord;
  const twist = WING.incidence + WING.tipTwist * e * e;
  const zc = (px - 0.25) * c; // quarter-chord origin
  const y = py * c;
  const cy = Math.cos(twist);
  const sy = Math.sin(twist);
  out.set(e * (WING.span / 2), y * cy - zc * sy + 0.03 * e * e, y * sy + zc * cy + WING.sweep * e * e);
  return out;
}

export type Resolution = { label: string; chordPoints: number; spanStations: number };

export const RESOLUTIONS: Resolution[] = [
  { label: "Low", chordPoints: 24, spanStations: 24 },
  { label: "Medium", chordPoints: 80, spanStations: 96 },
  { label: "High", chordPoints: 240, spanStations: 320 },
  { label: "Extreme", chordPoints: 500, spanStations: 1000 },
];

/**
 * The wing skin as an indexed mesh with arc-length UVs (u around the section,
 * v along the span) plus flat end caps. The ring seam sits at the trailing
 * edge, so the TE stays sharp.
 */
export function wingGeometry(res: Resolution): THREE.BufferGeometry {
  const ring = profileRing(res.chordPoints);
  const r = ring.length; // first and last coincide: r - 1 segments
  const m = res.spanStations;
  const arc = [0];
  for (let i = 1; i < r; i++) {
    arc.push(arc[i - 1] + Math.hypot(ring[i][0] - ring[i - 1][0], ring[i][1] - ring[i - 1][1]));
  }
  const perimeter = arc[r - 1];

  const capVerts = 2 * (r + 1);
  const pos = new Float32Array((r * m + capVerts) * 3);
  const uv = new Float32Array((r * m + capVerts) * 2);
  const v = new THREE.Vector3();
  for (let j = 0; j < m; j++) {
    const s = j / (m - 1);
    for (let i = 0; i < r; i++) {
      const k = j * r + i;
      place(ring[i], s, v);
      pos.set([v.x, v.y, v.z], k * 3);
      uv.set([arc[i] / perimeter, s], k * 2);
    }
  }
  const sideTris = 2 * (r - 1) * (m - 1);
  const capTris = 2 * (r - 1);
  const Index = r * m + capVerts > 65535 ? Uint32Array : Uint16Array;
  const index = new Index((sideTris + capTris) * 3);
  let w = 0;
  for (let j = 0; j < m - 1; j++) {
    for (let i = 0; i < r - 1; i++) {
      const a = j * r + i;
      const b = a + 1;
      const c = a + r;
      const d = c + 1;
      index.set([a, c, b, b, c, d], w);
      w += 6;
    }
  }
  // End caps: own vertices (flat normals), fan from the section centroid.
  let base = r * m;
  for (const s of [0, 1]) {
    const centre = place([0.42, 0], s, new THREE.Vector3());
    pos.set([centre.x, centre.y, centre.z], base * 3);
    for (let i = 0; i < r; i++) {
      place(ring[i], s, v);
      pos.set([v.x, v.y, v.z], (base + 1 + i) * 3);
      uv.set([ring[i][0], ring[i][1]], (base + 1 + i) * 2);
    }
    for (let i = 0; i < r - 1; i++) {
      const tri = s === 0 ? [base, base + 1 + i, base + 2 + i] : [base, base + 2 + i, base + 1 + i];
      index.set(tri, w);
      w += 3;
    }
    base += r + 1;
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  g.setAttribute("uv", new THREE.BufferAttribute(uv, 2));
  g.setIndex(new THREE.BufferAttribute(index, 1));
  g.computeVertexNormals();
  g.computeBoundingSphere();
  return g;
}

/** Endplate placement at each tip: a thin slab, oriented with the tip section. */
export function endplates(): { position: THREE.Vector3; size: [number, number, number] }[] {
  return [-1, 1].map((e) => ({
    position: new THREE.Vector3(e * (WING.span / 2 + 0.006), 0.035, WING.sweep + 0.04),
    size: [0.012, 0.3, 0.6],
  }));
}

/**
 * Drafting lines: section outlines at nine stations plus the leading and
 * trailing edges along the span, as line-segment pairs.
 */
export function draftLines(): Float32Array {
  const ring = profileRing(40);
  const out: number[] = [];
  const a = new THREE.Vector3();
  const b = new THREE.Vector3();
  for (let k = 0; k <= 8; k++) {
    const s = k / 8;
    for (let i = 0; i < ring.length - 1; i++) {
      place(ring[i], s, a);
      place(ring[i + 1], s, b);
      out.push(a.x, a.y, a.z, b.x, b.y, b.z);
    }
  }
  const le = ring[(ring.length - 1) / 2];
  for (const pt of [ring[0], le]) {
    for (let j = 0; j < 64; j++) {
      place(pt, j / 64, a);
      place(pt, (j + 1) / 64, b);
      out.push(a.x, a.y, a.z, b.x, b.y, b.z);
    }
  }
  return new Float32Array(out);
}
