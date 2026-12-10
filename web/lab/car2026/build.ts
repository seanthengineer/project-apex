/**
 * LAB PROTOTYPE (M10 Stage 2): procedural geometry for an ORIGINAL, UNBRANDED
 * 2026-generation Formula 1 car, built inside the FIA Section C Issue 21
 * reference volumes recorded in ./spec. No external model, texture or asset.
 *
 * Coordinates: shapes are designed in FIA millimetres (X rearwards from the
 * front axle, Y to the right, Z up) and converted to scene metres with
 * scene = (X, Z, -Y) / 1000, a proper rotation. The nose points along -x.
 *
 * After building, every regulated component's vertices are tested against its
 * envelope (checks below). The checks cover the volumes modelled here, not
 * the whole regulation: legality is not claimed.
 */
import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { profileRing, type Section } from "@/lab/car/aerofoil";
import {
  AXLE_Z,
  BODY_FRONT,
  ENGINE_COVER,
  FLOOR_BOARD,
  FW,
  GROUND_Z,
  HALF_WIDTH,
  PLANES,
  RW,
  RWEP,
  SIDEPOD,
  TAIL,
  WHEELS,
  noseTopLimit,
  type AeroMode,
} from "./spec";

export type V3 = [number, number, number];
type V2 = [number, number];

const S = 0.001;
export const toScene = ([X, Y, Z]: V3) => new THREE.Vector3(X * S, Z * S, -Y * S);
const fromScene = (x: number, y: number, z: number): V3 => [x / S, -z / S, y / S];
const clamp01 = (t: number) => Math.min(1, Math.max(0, t));

/* -------------------------------------------------------- interpolation --- */

/** Monotone piecewise cubic (Fritsch-Carlson PCHIP): no overshoot between keys. */
export function pchip(xs: readonly number[], ys: readonly number[], x: number): number {
  const n = xs.length;
  if (x <= xs[0]) return ys[0];
  if (x >= xs[n - 1]) return ys[n - 1];
  let i = 0;
  while (x > xs[i + 1]) i++;
  const h = (k: number) => xs[k + 1] - xs[k];
  const d = (k: number) => (ys[k + 1] - ys[k]) / h(k);
  const slope = (k: number) => {
    if (k === 0) return d(0);
    if (k === n - 1) return d(n - 2);
    const d0 = d(k - 1);
    const d1 = d(k);
    if (d0 * d1 <= 0) return 0;
    const w1 = 2 * h(k) + h(k - 1);
    const w2 = h(k) + 2 * h(k - 1);
    return (w1 + w2) / (w1 / d0 + w2 / d1);
  };
  const t = (x - xs[i]) / h(i);
  const m0 = slope(i) * h(i);
  const m1 = slope(i + 1) * h(i);
  const t2 = t * t;
  const t3 = t2 * t;
  return (2 * t3 - 3 * t2 + 1) * ys[i] + (t3 - 2 * t2 + t) * m0 + (-2 * t3 + 3 * t2) * ys[i + 1] + (t3 - t2) * m1;
}

/** Piecewise-linear lookup in [x, y] pairs (for regulation polygons). */
function linear(pairs: readonly V2[], x: number): number {
  if (x <= pairs[0][0]) return pairs[0][1];
  for (let i = 1; i < pairs.length; i++) {
    const [x0, y0] = pairs[i - 1];
    const [x1, y1] = pairs[i];
    if (x <= x1) return x1 === x0 ? Math.min(y0, y1) : y0 + ((y1 - y0) * (x - x0)) / (x1 - x0);
  }
  return pairs[pairs.length - 1][1];
}

type Key = { x: number } & Record<string, number>;
function sampler(keys: readonly Key[]) {
  const xs = keys.map((k) => k.x);
  return (field: string, x: number) => pchip(xs, keys.map((k) => k[field]), x);
}

/** n values from a to b, clustered towards both ends (cosine spacing). */
function stations(a: number, b: number, n: number): number[] {
  return Array.from({ length: n }, (_, i) => a + (b - a) * 0.5 * (1 - Math.cos((Math.PI * i) / (n - 1))));
}

/* ------------------------------------------------------------------ loft --- */

type LoftOptions = {
  /** Material group of the side segment k (between ring points k and k + 1). */
  group?: (k: number, n: number) => number;
  capStart?: number | null;
  capEnd?: number | null;
  /** Faceted normals (thin plates). */
  flat?: boolean;
};

/**
 * Skin through closed rings (same point count, FIA mm). UVs are arc lengths in
 * metres, so procedural carbon keeps a physical weave size on every part.
 * Winding is fixed automatically so every face points outwards.
 */
export function loft(rings: V3[][], o: LoftOptions = {}): THREE.BufferGeometry {
  const m = rings.length;
  const n = rings[0].length;
  const pts = rings.map((r) => r.map(toScene));
  const centres = pts.map((r) => r.reduce((a, p) => a.add(p), new THREE.Vector3()).multiplyScalar(1 / n));
  const pos: number[] = [];
  const uv: number[] = [];
  let along = 0;
  for (let j = 0; j < m; j++) {
    if (j > 0) along += centres[j].distanceTo(centres[j - 1]);
    let around = 0;
    for (let k = 0; k <= n; k++) {
      const p = pts[j][k % n];
      if (k > 0) around += p.distanceTo(pts[j][k - 1]);
      pos.push(p.x, p.y, p.z);
      uv.push(around, along);
    }
  }
  const w = n + 1;
  // Outward test on a middle quad.
  const j0 = Math.max(0, Math.floor((m - 1) / 2) - 0);
  const a = pts[j0][0];
  const b = pts[j0][1];
  const c = pts[Math.min(m - 1, j0 + 1)][0];
  const normal = new THREE.Vector3().subVectors(c, a).cross(new THREE.Vector3().subVectors(b, a));
  const flip = normal.dot(new THREE.Vector3().subVectors(a, centres[j0])) < 0;

  const index: number[] = [];
  const g = new THREE.BufferGeometry();
  const byGroup = new Map<number, number[]>();
  for (let k = 0; k < n; k++) {
    const id = o.group ? o.group(k, n) : 0;
    if (!byGroup.has(id)) byGroup.set(id, []);
    byGroup.get(id)!.push(k);
  }
  for (const [id, ks] of [...byGroup.entries()].sort((p, q) => p[0] - q[0])) {
    const start = index.length;
    for (const k of ks) {
      for (let j = 0; j < m - 1; j++) {
        const q0 = j * w + k;
        const q1 = q0 + 1;
        const q2 = q0 + w;
        const q3 = q2 + 1;
        if (flip) index.push(q0, q1, q2, q1, q3, q2);
        else index.push(q0, q2, q1, q1, q2, q3);
      }
    }
    g.addGroup(start, index.length - start, id);
  }
  // Caps: own vertices, fan from the ring centroid, facing away from the loft.
  const cap = (j: number, other: number, mat: number) => {
    const base = pos.length / 3;
    const ctr = centres[j];
    pos.push(ctr.x, ctr.y, ctr.z);
    uv.push(0, 0);
    for (let k = 0; k < n; k++) {
      const p = pts[j][k];
      pos.push(p.x, p.y, p.z);
      uv.push(p.x, p.z);
    }
    const out = new THREE.Vector3().subVectors(centres[j], centres[other]);
    const fn = new THREE.Vector3()
      .subVectors(pts[j][1], ctr)
      .cross(new THREE.Vector3().subVectors(pts[j][2], ctr));
    const reverse = fn.dot(out) < 0;
    const start = index.length;
    for (let k = 0; k < n; k++) {
      const p = base + 1 + k;
      const q = base + 1 + ((k + 1) % n);
      if (reverse) index.push(base, q, p);
      else index.push(base, p, q);
    }
    g.addGroup(start, index.length - start, mat);
  };
  if (m > 1 && o.capStart != null) cap(0, 1, o.capStart);
  if (m > 1 && o.capEnd != null) cap(m - 1, m - 2, o.capEnd);

  g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute("uv", new THREE.Float32BufferAttribute(uv, 2));
  g.setIndex(index);
  if (o.flat) {
    const flat = g.toNonIndexed();
    flat.computeVertexNormals();
    return flat;
  }
  g.computeVertexNormals();
  return g;
}

/** Superellipse cross-section in a Y-Z plane at X. Starts at the bottom centre. */
type Sec = { x: number; yc: number; hw: number; zc: number; hTop: number; hBot: number; nTop: number; nBot: number };
function superRing(s: Sec, n: number, side = 1): V3[] {
  const out: V3[] = [];
  for (let k = 0; k < n; k++) {
    const th = -Math.PI / 2 + (2 * Math.PI * k) / n;
    const c = Math.cos(th);
    const sn = Math.sin(th);
    const top = sn >= 0;
    const e = 2 / (top ? s.nTop : s.nBot);
    const y = s.yc + s.hw * Math.sign(c) * Math.abs(c) ** e;
    const z = s.zc + (top ? s.hTop : s.hBot) * Math.sign(sn) * Math.abs(sn) ** e;
    out.push([s.x, side * y, z]);
  }
  return side < 0 ? out.reverse() : out;
}

/** Paint above a shoulder line, exposed carbon below (by ring position). */
const paintAbove = (shoulder: number) => (k: number, n: number) =>
  Math.sin(-Math.PI / 2 + (2 * Math.PI * (k + 0.5)) / n) > shoulder ? 0 : 1;

/* ------------------------------------------------------------ materials --- */

export type MatKey = "paint" | "carbon" | "matte" | "dark" | "rubber" | "rim" | "helmet" | "visor" | "light";
export type CheckKind = "fw" | "rw" | "body" | "sidepod" | "airbox" | "tail" | "within-width";
export type Part = {
  name: string;
  geometry: THREE.BufferGeometry;
  /** One material, or one per geometry group (group index = array index). */
  material: MatKey | MatKey[];
  checks?: CheckKind[];
  /** Parts that may extend beyond the 950 mm half-width (tyres and rims [C2.3.1]). */
  wheel?: boolean;
};

/* ------------------------------------------------------------ the body --- */

const BODY_KEYS: Key[] = [
  // x: XF frame; hw: half-width; zb/zt: bottom and top; w: height of widest point (0 bottom .. 1 top)
  { x: -1300, hw: 62, zb: 132, zt: 206, w: 0.45, nt: 2.3, nb: 2.3 },
  { x: -1150, hw: 84, zb: 134, zt: 262, w: 0.42, nt: 2.4, nb: 2.4 },
  { x: -900, hw: 112, zb: 142, zt: 342, w: 0.4, nt: 2.6, nb: 2.5 },
  { x: -600, hw: 140, zb: 168, zt: 430, w: 0.4, nt: 2.8, nb: 2.6 },
  { x: -250, hw: 168, zb: 202, zt: 520, w: 0.42, nt: 3, nb: 2.8 },
  { x: 100, hw: 196, zb: 228, zt: 590, w: 0.45, nt: 3.2, nb: 3 },
  { x: 500, hw: 228, zb: 212, zt: 630, w: 0.45, nt: 3.4, nb: 3.2 },
  { x: 940, hw: 262, zb: 200, zt: 642, w: 0.42, nt: 3.6, nb: 3.4 },
  { x: 1200, hw: 300, zb: 90, zt: 652, w: 0.35, nt: 3.8, nb: 4 },
  { x: 1500, hw: 335, zb: 40, zt: 656, w: 0.3, nt: 4, nb: 4.5 },
  { x: 1830, hw: 350, zb: 30, zt: 662, w: 0.3, nt: 4, nb: 4.5 },
  { x: 2300, hw: 300, zb: 30, zt: 612, w: 0.3, nt: 3.6, nb: 4.5 },
  { x: 2800, hw: 225, zb: 40, zt: 500, w: 0.32, nt: 3.2, nb: 4 },
  { x: 3200, hw: 160, zb: 80, zt: 430, w: 0.38, nt: 3, nb: 3.5 },
  { x: 3400, hw: 135, zb: 115, zt: 410, w: 0.42, nt: 3, nb: 3.2 },
];

function body(): Part {
  const at = sampler(BODY_KEYS);
  const xs = stations(-1300, 3400, 90);
  const rings = xs.map((x) => {
    const zb = at("zb", x);
    const zt = at("zt", x);
    const zc = zb + (zt - zb) * at("w", x);
    return superRing(
      { x, yc: 0, hw: at("hw", x), zc, hTop: zt - zc, hBot: zc - zb, nTop: at("nt", x), nBot: at("nb", x) },
      64,
    );
  });
  return {
    name: "chassis, nose and engine cover",
    geometry: loft(rings, { group: paintAbove(-0.25), capStart: 0, capEnd: 2 }),
    material: ["paint", "carbon", "dark"],
    checks: ["body", "within-width"],
  };
}

const POD_KEYS: Key[] = [
  { x: 1150, yc: 430, hw: 190, zc: 400, ht: 135, hb: 150, nt: 3.2, nb: 2.6 },
  { x: 1350, yc: 465, hw: 222, zc: 385, ht: 165, hb: 185, nt: 3.4, nb: 2.8 },
  { x: 1830, yc: 455, hw: 225, zc: 345, ht: 200, hb: 205, nt: 3.4, nb: 3 },
  { x: 2300, yc: 415, hw: 205, zc: 290, ht: 205, hb: 190, nt: 3.2, nb: 3 },
  { x: 2650, yc: 350, hw: 165, zc: 235, ht: 175, hb: 150, nt: 3, nb: 3 },
  { x: 2890, yc: 232, hw: 108, zc: 200, ht: 140, hb: 120, nt: 2.8, nb: 3 },
  { x: 3200, yc: 200, hw: 80, zc: 178, ht: 105, hb: 98, nt: 2.8, nb: 3 },
  { x: 3350, yc: 170, hw: 50, zc: 175, ht: 80, hb: 70, nt: 2.6, nb: 2.6 },
];

function sidepods(): Part[] {
  const at = sampler(POD_KEYS);
  const xs = stations(1150, 3350, 60);
  return [1, -1].map((side) => ({
    name: side > 0 ? "right sidepod" : "left sidepod",
    geometry: loft(
      xs.map((x) =>
        superRing(
          {
            x,
            yc: at("yc", x),
            hw: at("hw", x),
            zc: at("zc", x),
            hTop: at("ht", x),
            hBot: at("hb", x),
            nTop: at("nt", x),
            nBot: at("nb", x),
          },
          56,
          side,
        ),
      ),
      { group: paintAbove(-0.35), capStart: 2, capEnd: 1 },
    ),
    material: ["paint", "carbon", "dark"] as MatKey[],
    checks: ["sidepod", "within-width"] as CheckKind[],
  }));
}

const AIRBOX_KEYS: Key[] = [
  { x: 1700, hw: 96, zb: 610, zt: 850 },
  { x: 1850, hw: 118, zb: 600, zt: 962 },
  { x: 2050, hw: 126, zb: 585, zt: 950 },
  { x: 2400, hw: 120, zb: 540, zt: 830 },
  { x: 2900, hw: 100, zb: 420, zt: 640 },
  { x: 3350, hw: 82, zb: 340, zt: 520 },
];

function airbox(): Part {
  const at = sampler(AIRBOX_KEYS);
  const rings = stations(1700, 3350, 48).map((x) => {
    const zb = at("zb", x);
    const zt = at("zt", x);
    const zc = zb + (zt - zb) * 0.35;
    return superRing({ x, yc: 0, hw: at("hw", x), zc, hTop: zt - zc, hBot: zc - zb, nTop: 2.1, nBot: 3 }, 48);
  });
  return {
    name: "airbox and engine cover spine",
    geometry: loft(rings, { capStart: 2, capEnd: 0 }),
    material: ["paint", "paint", "dark"],
    checks: ["airbox", "within-width"],
  };
}

const TAIL_KEYS: Key[] = [
  { x: 3350, hw: 128, zb: 125, zt: 455 },
  { x: 3660, hw: 108, zb: 205, zt: 430 },
  { x: 3850, hw: 84, zb: 215, zt: 372 },
  { x: 4155, hw: 58, zb: 225, zt: 360 },
];

function tail(): Part[] {
  const at = sampler(TAIL_KEYS);
  const rings = stations(3350, 4155, 24).map((x) => {
    const zb = at("zb", x);
    const zt = at("zt", x);
    const zc = (zb + zt) / 2;
    return superRing({ x, yc: 0, hw: at("hw", x), zc, hTop: zt - zc, hBot: zc - zb, nTop: 3.5, nBot: 3.5 }, 32);
  });
  const light = new THREE.BoxGeometry(0.012, 0.045, 0.07);
  light.translate(4161 * S, 292 * S, 0);
  // Exhaust tailpipe: one pipe on Y = 0, last 370 mm circular, exit between XR 390 and 400 [C3.9].
  const pipe = new THREE.CylinderGeometry(0.052, 0.055, 0.37, 32, 1, true);
  pipe.rotateZ(Math.PI / 2);
  pipe.translate((PLANES.XR + 395 - 185) * S, 470 * S, 0);
  const bore = new THREE.CircleGeometry(0.05, 32);
  bore.rotateY(Math.PI / 2);
  bore.translate((PLANES.XR + 385) * S, 470 * S, 0);
  return [
    {
      name: "tail",
      geometry: loft(rings, { capStart: 1, capEnd: 1 }),
      material: ["carbon", "carbon"],
      checks: ["tail", "within-width"],
    },
    { name: "rain light", geometry: light, material: "light" },
    { name: "tailpipe", geometry: pipe, material: "rim" },
    { name: "tailpipe bore", geometry: bore, material: "dark" },
  ];
}

/* --------------------------------------------------------------- floor --- */

function floor(): Part[] {
  // Plan half-width of the flat floor (XF frame): inside RV-FLOOR-BODY and its
  // edge volumes, stepping in ahead of the rear tyre (RV-FLOOR-CORNER).
  const half: V2[] = [
    [380, 0],
    [380, 140],
    [520, 520],
    [650, 760],
    [1000, 805],
    [2575, 805],
    [2575, 705],
    [2800, 600],
    [2800, 0],
  ];
  const shape = new THREE.Shape();
  const outline: V2[] = [...half, ...[...half].reverse().map(([x, y]) => [x, -y] as V2)];
  outline.forEach(([x, y], i) => (i === 0 ? shape.moveTo(x * S, y * S) : shape.lineTo(x * S, y * S)));
  const plate = new THREE.ExtrudeGeometry(shape, { depth: 22 * S, bevelEnabled: false });
  plate.rotateX(-Math.PI / 2);

  // Diffuser: floor surface rises from Z 75 at XR - 600 to Z 250 at XR + 300 [App C2 4.5].
  const diff: Key[] = [
    { x: 2790, hw: 600, zu: 0, zt: 75 },
    { x: 3065, hw: 430, zu: 40, zt: 175 },
    { x: 3400, hw: 405, zu: 150, zt: 205 },
    { x: 3700, hw: 395, zu: 232, zt: 250 },
  ];
  const at = sampler(diff);
  const rings = stations(2790, 3700, 28).map((x) => {
    const zu = at("zu", x);
    const zt = at("zt", x) + 12;
    const zc = (zu + zt) / 2;
    return superRing({ x, yc: 0, hw: at("hw", x), zc, hTop: zt - zc, hBot: zc - zu, nTop: 8, nBot: 8 }, 40);
  });
  // Floor edge strakes under the diffuser: four vertical fences.
  const fences = [-280, -110, 110, 280].map((y) => {
    const s = new THREE.Shape();
    const pts: V2[] = [
      [2950, 5],
      [3700, 232],
      [3700, 300],
      [2950, 60],
    ];
    pts.forEach(([x, z], i) => (i === 0 ? s.moveTo(x * S, z * S) : s.lineTo(x * S, z * S)));
    const g = new THREE.ExtrudeGeometry(s, { depth: 8 * S, bevelEnabled: false });
    g.translate(0, 0, -y * S - 4 * S);
    return g;
  });
  return [
    { name: "floor", geometry: plate, material: "matte", checks: ["within-width"] },
    {
      name: "diffuser",
      geometry: loft(rings, { capStart: 3, capEnd: 3 }),
      material: ["matte", "matte", "matte", "dark"],
      checks: ["within-width"],
    },
    { name: "diffuser fences", geometry: mergeGeometries(fences)!, material: "matte" },
  ];
}

/** Wheel wake control boards on the sidepod fronts (RV-FLOOR-BOARD, App C2 7). */
function boards(): Part {
  const a: V2 = [665, 858];
  const b: V2 = [1335, 728];
  const len = Math.hypot(b[0] - a[0], b[1] - a[1]);
  const ang = Math.atan2(b[1] - a[1], b[0] - a[0]);
  const s = new THREE.Shape();
  const prof: V2[] = [
    [0, 72],
    [len, 72],
    [len, 175],
    [len * 0.45, 300],
    [0, 330],
  ];
  prof.forEach(([x, z], i) => (i === 0 ? s.moveTo(x * S, z * S) : s.lineTo(x * S, z * S)));
  const geos = [1, -1].map((side) => {
    const g = new THREE.ExtrudeGeometry(s, { depth: 10 * S, bevelEnabled: false });
    g.translate(0, 0, -5 * S);
    g.rotateY(side * ang);
    g.translate(a[0] * S, 0, -side * a[1] * S);
    return g;
  });
  return { name: "wheel wake boards", geometry: mergeGeometries(geos)!, material: "carbon", checks: ["within-width"] };
}

/* --------------------------------------------------------------- wings --- */

type WingStation = { y: number; le: number; chord: number; z: number; alpha: number };
const MAIN: Section = { m: 0.05, p: 0.4, t: 0.09 };
const FLAP: Section = { m: 0.06, p: 0.4, t: 0.08 };

function wingElement(st: readonly WingStation[], sec: Section, n = 34): THREE.BufferGeometry {
  const ring = profileRing(n, sec).slice(0, -1); // seam at the trailing edge keeps it sharp
  const rings = st.map((s) =>
    ring.map(([px, py]) => {
      const u = px * s.chord;
      const w = py * s.chord;
      const ca = Math.cos(s.alpha);
      const sa = Math.sin(s.alpha);
      return [s.le + u * ca - w * sa, s.y, s.z + u * sa + w * ca] as V3;
    }),
  );
  return loft(rings, { capStart: 0, capEnd: 0 });
}

/**
 * Stack three elements inside the envelope at one span station: the main
 * plane, then two flaps, each leading edge tucked above the previous trailing
 * edge. Angles are solved so the stack fills the available height, which is
 * why the outboard flaps run flatter: the 2026 envelope is shallower there.
 */
function stack(
  lower: number,
  upper: number,
  le: number,
  chords: [number, number, number],
  starts: [number, number, number],
  teFractions: [number, number],
  mode: AeroMode,
  openFlaps: [number, number],
): [WingStation, WingStation, WingStation] {
  const H = upper - lower;
  const z0 = lower + 0.1 * chords[0] + 4;
  const t0 = lower + teFractions[0] * H;
  const a0 = Math.asin(clamp01((t0 - z0) / chords[0]));
  const z1 = z0 + chords[0] * Math.sin(a0) * ((starts[1] - starts[0]) / chords[0]) + 0.04 * chords[1] + 3;
  const t1 = lower + teFractions[1] * H;
  let a1 = Math.asin(clamp01((t1 - z1) / chords[1]));
  const z2 = z1 + chords[1] * Math.sin(a1) * ((starts[2] - starts[1]) / chords[1]) + 0.04 * chords[2] + 3;
  const t2 = upper - 6 - 0.03 * chords[2];
  let a2 = Math.asin(clamp01((t2 - z2) / chords[2]));
  if (mode === "straight") {
    a1 *= openFlaps[0];
    a2 *= openFlaps[1];
  }
  return [
    { y: 0, le: le + starts[0], chord: chords[0], z: z0, alpha: a0 },
    { y: 0, le: le + starts[1], chord: chords[1], z: z1, alpha: a1 },
    { y: 0, le: le + starts[2], chord: chords[2], z: z2, alpha: a2 },
  ];
}

const fwLower = (y: number) => linear(FW.section.slice(0, 3) as V2[], y);
const fwUpper = (y: number) =>
  linear(
    [
      [0, 200],
      [400, 300],
      [675, 275],
    ],
    y,
  );

function frontWing(mode: AeroMode): Part[] {
  const at = (y: number) => {
    const a = Math.abs(y);
    const le = FW.leadingEdgeX(a);
    const C = FW.trailingEdgeX(a) - le;
    const st = stack(
      fwLower(a),
      fwUpper(a),
      le,
      [0.47 * C, 0.29 * C, 0.27 * C],
      [0, 0.43 * C, 0.69 * C],
      [0.36, 0.67],
      mode,
      [0.45, 0.3],
    );
    return st.map((s) => ({ ...s, y }));
  };
  const span = FW.span - 1;
  const main = stations(-span, span, 61).map((y) => at(y)[0]);
  const flaps = [1, 2].map((e) =>
    [1, -1].map((side) => stations(128, span, 28).map((y) => at(side * y)[e])),
  );
  const flapGeos = flaps.flat().map((s) => wingElement(s, FLAP));
  return [
    { name: "front wing main plane", geometry: wingElement(main, MAIN), material: "carbon", checks: ["fw"] },
    {
      name: "front wing flaps (active)",
      geometry: mergeGeometries(flapGeos)!,
      material: "paint",
      checks: ["fw"],
    },
    ...frontEndplates(),
  ];
}

function frontEndplates(): Part[] {
  // Side profile inside RV-FWEP-BODY, clear of the 925 mm tyre cylinder, under the sloping top trim.
  const prof: V2[] = [
    [-1030, 82],
    [-482, 82],
    [-482, 250],
    [-560, 318],
    [-760, 340],
    [-1030, 250],
  ];
  const s = new THREE.Shape();
  prof.forEach(([x, z], i) => (i === 0 ? s.moveTo(x * S, z * S) : s.lineTo(x * S, z * S)));
  const plates = [1, -1].map((side) => {
    const g = new THREE.ExtrudeGeometry(s, { depth: 12 * S, bevelEnabled: false });
    g.translate(0, 0, side > 0 ? -680 * S : 668 * S);
    return g;
  });
  const feet = [1, -1].map((side) => {
    const g = new THREE.BoxGeometry(540 * S, 10 * S, 90 * S);
    g.translate(-756 * S, 86 * S, -side * 628 * S);
    return g;
  });
  return [
    { name: "front wing endplates", geometry: mergeGeometries(plates)!, material: "carbon", checks: ["within-width"] },
    { name: "front wing footplates", geometry: mergeGeometries(feet)!, material: "carbon", checks: ["within-width"] },
  ];
}

function rearWing(mode: AeroMode): Part[] {
  const at = (y: number) => {
    const a = Math.abs(y);
    const st = stack(RW.zBottom(a), RW.zTop, RW.x0 + 6, [212, 138, 112], [0, 198, 318], [0.3, 0.62], mode, [0.18, 0.12]);
    return st.map((s) => ({ ...s, y }));
  };
  const main = stations(-(RW.span - 1), RW.span - 1, 41).map((y) => at(y)[0]);
  const flaps = [1, 2].map((e) => stations(-(RW.flapSpan - 1), RW.flapSpan - 1, 41).map((y) => at(y)[e]));
  // Endplates: the RV-RWEP-BODY band, low and inboard, rising and stepping outboard.
  const centre = (z: number) =>
    linear(
      [
        [250, 360],
        [410, 360],
        [690, 548],
        [880, 553],
      ],
      z,
    );
  const ep = [1, -1].map((side) =>
    loft(
      stations(255, 876, 30).map((z) => {
        const y = centre(z);
        const f = RWEP.frontX(z) + 4;
        const r = RWEP.rearX(z) - 4;
        const ring: V3[] = [
          [f, side * (y - 7), z],
          [r, side * (y - 7), z],
          [r, side * (y + 7), z],
          [f, side * (y + 7), z],
        ];
        return side < 0 ? ring.reverse() : ring;
      }),
      { capStart: 0, capEnd: 0, flat: true },
    ),
  );
  return [
    { name: "rear wing main plane", geometry: wingElement(main, MAIN), material: "carbon", checks: mode === "corner" ? ["rw"] : [] },
    {
      name: "rear wing flap (active)",
      geometry: mergeGeometries(flaps.map((s) => wingElement(s, FLAP)))!,
      material: "paint",
      checks: mode === "corner" ? ["rw"] : [],
    },
    { name: "rear wing endplates", geometry: mergeGeometries(ep)!, material: "carbon", checks: ["within-width"] },
  ];
}

/* ------------------------------------------------- struts, halo, detail --- */

/** Streamlined strut between two FIA points: elliptical section, major axis along the flow. */
function strut(a: V3, b: V3, chord: number, thick: number): THREE.BufferGeometry {
  const pa = toScene(a);
  const pb = toScene(b);
  const d = new THREE.Vector3().subVectors(pb, pa);
  const len = d.length();
  d.normalize();
  const flow = new THREE.Vector3(1, 0, 0);
  const fx = flow.sub(d.clone().multiplyScalar(flow.dot(d)));
  if (fx.lengthSq() < 1e-6) fx.set(0, 0, 1);
  fx.normalize();
  const fz = new THREE.Vector3().crossVectors(fx, d);
  const g = new THREE.CylinderGeometry(1, 1, len, 14, 1, false);
  g.scale((chord * S) / 2, 1, (thick * S) / 2);
  g.applyMatrix4(new THREE.Matrix4().makeBasis(fx, d, fz));
  g.translate((pa.x + pb.x) / 2, (pa.y + pb.y) / 2, (pa.z + pb.z) / 2);
  return g;
}

function suspension(): Part {
  const geos: THREE.BufferGeometry[] = [];
  for (const s of [1, -1]) {
    const P = (x: number, y: number, z: number): V3 => [x, s * y, z];
    // Front: double wishbones, push rod, track rod.
    geos.push(strut(P(-190, 205, 505), P(0, 688, 535), 46, 14));
    geos.push(strut(P(255, 215, 495), P(0, 688, 535), 46, 14));
    geos.push(strut(P(-210, 175, 245), P(12, 700, 182), 50, 15));
    geos.push(strut(P(300, 180, 235), P(12, 700, 182), 50, 15));
    geos.push(strut(P(25, 690, 205), P(-40, 215, 560), 34, 18));
    geos.push(strut(P(70, 220, 330), P(85, 690, 330), 36, 12));
    // Rear: double wishbones, toe link, pull rod, driveshaft.
    geos.push(strut(P(3120, 245, 560), P(PLANES.XR, 640, 565), 46, 14));
    geos.push(strut(P(3500, 190, 540), P(PLANES.XR, 640, 565), 46, 14));
    geos.push(strut(P(3130, 270, 205), P(PLANES.XR - 10, 650, 172), 50, 15));
    geos.push(strut(P(3540, 205, 215), P(PLANES.XR - 10, 650, 172), 50, 15));
    geos.push(strut(P(3560, 200, 362), P(3485, 645, 362), 30, 12));
    geos.push(strut(P(3385, 640, 545), P(3250, 230, 230), 30, 18));
    geos.push(strut(P(PLANES.XR, 150, AXLE_Z.rear), P(PLANES.XR, 645, AXLE_Z.rear), 42, 42));
  }
  // Front wing pylons and rear wing pylon.
  for (const y of [-56, 56]) geos.push(strut([-1090, y, 150], [-1000, y, 96], 110, 12));
  geos.push(strut([PLANES.XR + 50, 0, 455], [PLANES.XR + 225, 0, 742], 170, 18));
  return { name: "suspension and pylons", geometry: mergeGeometries(geos)!, material: "carbon" };
}

function halo(): Part {
  const pts = (s: number) =>
    new THREE.CatmullRomCurve3(
      (
        [
          [800, 0, 640],
          [880, 0, 745],
          [990, 0, 808],
          [1140, s * 150, 826],
          [1390, s * 238, 812],
          [1640, s * 256, 770],
          [1790, s * 250, 700],
          [1830, s * 246, 668],
        ] as V3[]
      ).map(toScene),
      false,
      "centripetal",
    );
  const geos = [1, -1].map((s) => new THREE.TubeGeometry(pts(s), 90, 0.026, 16, false));
  return { name: "halo", geometry: mergeGeometries(geos)!, material: "paint" };
}

function cockpit(): Part[] {
  const ellipse = (z: number, k: number): V3[] =>
    Array.from({ length: 48 }, (_, i) => {
      const t = (2 * Math.PI * i) / 48;
      return [1460 + 380 * k * Math.cos(t), 225 * k * Math.sin(t), z];
    });
  const rim = loft([ellipse(640, 0.98), ellipse(678, 1), ellipse(680, 0.93), ellipse(650, 0.9)], {});
  const hole = new THREE.CircleGeometry(1, 48);
  hole.rotateX(-Math.PI / 2);
  hole.scale(0.37, 1, 0.21);
  hole.translate(1.46, 0.664, 0);
  const helmet = new THREE.SphereGeometry(0.122, 40, 28);
  helmet.translate(1.53, 0.722, 0);
  const visor = new THREE.SphereGeometry(0.1235, 40, 10, -0.95, 1.9, 1.18, 0.36);
  visor.translate(1.53, 0.722, 0);
  const mirrors = [1, -1].flatMap((s) => {
    const h = new THREE.SphereGeometry(1, 24, 16);
    h.scale(0.04, 0.028, 0.085);
    h.translate(1.02, 0.69, -s * 0.445);
    return [h, strut([985, s * 285, 640], [1015, s * 415, 684], 30, 10)];
  });
  return [
    { name: "cockpit rim", geometry: rim, material: "carbon" },
    { name: "cockpit opening", geometry: hole, material: "dark" },
    { name: "helmet", geometry: helmet, material: "helmet" },
    { name: "visor", geometry: visor, material: "visor" },
    { name: "mirrors", geometry: mergeGeometries(mirrors)!, material: "carbon", checks: ["within-width"] },
  ];
}

/* --------------------------------------------------------------- wheels --- */

/**
 * Tyre section: tread width from the supplier, sidewalls wrapping the rim's
 * overall width at the bead. The section shape itself is approximate.
 */
function tyre(d: number, w: number, rimWidth: number): THREE.BufferGeometry {
  const R = (d / 2) * S;
  const ov = (rimWidth / 2) * S;
  const hs = Math.max((w / 2) * S + 0.03, ov + 0.004);
  const rb = (WHEELS.lipDiameter / 2) * S;
  const prof: V2[] = [
    [rb, ov - 0.004],
    [rb + 0.03, ov + 0.004],
    [R - 0.06, hs],
    [R - 0.02, hs - 0.008],
    [R - 0.005, hs - 0.024],
    [R, hs - 0.045],
    [R, -hs + 0.045],
    [R - 0.005, -hs + 0.024],
    [R - 0.02, -hs + 0.008],
    [R - 0.06, -hs],
    [rb + 0.03, -ov - 0.004],
    [rb, -ov + 0.004],
  ];
  const g = new THREE.LatheGeometry(
    prof.map(([r, y]) => new THREE.Vector2(r, y)),
    120,
  );
  g.rotateX(Math.PI / 2);
  return g;
}

function rimFace(): THREE.BufferGeometry {
  const r = (WHEELS.lipDiameter / 2) * S;
  const s = new THREE.Shape();
  s.absarc(0, 0, r, 0, Math.PI * 2, false);
  const spokes = 10;
  for (let i = 0; i < spokes; i++) {
    const a0 = (2 * Math.PI * i) / spokes + 0.11;
    const a1 = (2 * Math.PI * (i + 1)) / spokes - 0.11;
    const h = new THREE.Path();
    const r0 = 0.085;
    const r1 = 0.2;
    h.moveTo(r0 * Math.cos(a0 + 0.08), r0 * Math.sin(a0 + 0.08));
    h.lineTo(r1 * Math.cos(a0), r1 * Math.sin(a0));
    h.absarc(0, 0, r1, a0, a1, false);
    h.lineTo(r0 * Math.cos(a1 - 0.08), r0 * Math.sin(a1 - 0.08));
    h.absarc(0, 0, r0, a1 - 0.08, a0 + 0.08, true);
    s.holes.push(h);
  }
  return new THREE.ExtrudeGeometry(s, { depth: 0.01, bevelEnabled: true, bevelSize: 0.002, bevelThickness: 0.002, bevelSegments: 1, curveSegments: 48 });
}

function wheels(): Part[] {
  const tyres: THREE.BufferGeometry[] = [];
  const rims: THREE.BufferGeometry[] = [];
  const darks: THREE.BufferGeometry[] = [];
  const axles = [
    { x: 0, y: WHEELS.frontY, z: AXLE_Z.front, t: WHEELS.front, mount: WHEELS.overallWidth.front },
    { x: PLANES.XR, y: WHEELS.rearY, z: AXLE_Z.rear, t: WHEELS.rear, mount: WHEELS.overallWidth.rear },
  ];
  for (const a of axles) {
    for (const s of [1, -1]) {
      const c = toScene([a.x, s * a.y, a.z]);
      const t = tyre(a.t.diameter, a.t.width, a.mount);
      t.translate(c.x, c.y, c.z);
      tyres.push(t);
      // Rim face on the outboard side, set 35 mm in from the outer lip.
      const face = rimFace();
      const outer = c.z - s * ((a.mount / 2 - 35) * S);
      face.translate(c.x, c.y, outer - (s > 0 ? 0.01 : 0));
      rims.push(face);
      const lip = new THREE.TorusGeometry((WHEELS.lipDiameter / 2) * S, 0.007, 10, 96);
      lip.translate(c.x, c.y, c.z - s * (a.mount / 2) * S);
      rims.push(lip);
      const nut = new THREE.CylinderGeometry(0.045, 0.05, 0.05, 6);
      nut.rotateX(Math.PI / 2);
      nut.translate(c.x, c.y, outer - s * 0.01);
      rims.push(nut);
      const back = new THREE.CircleGeometry((WHEELS.lipDiameter / 2) * S, 48);
      back.translate(c.x, c.y, c.z + s * 0.02);
      darks.push(back); // the dark material is double-sided
    }
  }
  // Some rim parts are already non-indexed (flat lofts); three returns those unchanged after a
  // console warning, so skipping the call leaves every buffer identical and the console quiet.
  return [
    { name: "tyres", geometry: mergeGeometries(tyres)!, material: "rubber", wheel: true },
    { name: "rims", geometry: mergeGeometries(rims.map((g) => (g.index ? g.toNonIndexed() : g)))!, material: "rim", wheel: true },
    { name: "wheel interiors", geometry: mergeGeometries(darks)!, material: "dark", wheel: true },
  ];
}

/* --------------------------------------------------------- the envelopes --- */

function outsidePolygon(poly: readonly V2[], [a, b]: V2): number {
  let inside = false;
  let dmin = Infinity;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [xi, yi] = poly[i];
    const [xj, yj] = poly[j];
    if (yi > b !== yj > b && a < ((xj - xi) * (b - yi)) / (yj - yi) + xi) inside = !inside;
    const dx = xj - xi;
    const dy = yj - yi;
    const t = Math.max(0, Math.min(1, ((a - xi) * dx + (b - yi) * dy) / (dx * dx + dy * dy)));
    dmin = Math.min(dmin, Math.hypot(a - (xi + t * dx), b - (yi + t * dy)));
  }
  return inside ? 0 : dmin;
}

const bodyPlanLimit = (x: number) =>
  linear(
    [
      ...BODY_FRONT.plan,
      [PLANES.XC + 75, 400],
    ],
    x,
  );
/** RV-BODY-FRONT lower bound at Y = 0 [App C2 12.2]. */
const bodyLowerLimit = (x: number) =>
  linear(
    [
      [-1300, 125],
      [-1000, 125],
      [PLANES.XC - 1830, 225],
      [PLANES.XC - 875, 195],
    ],
    x,
  );
const ecTop = (x: number) => (x <= PLANES.XC ? 600 : 600 - ((x - PLANES.XC) * 250) / (PLANES.XR - 50 - PLANES.XC));

const TESTS: Record<CheckKind, { rule: string; test: (p: V3) => number }> = {
  fw: {
    rule: "RV-FW-PROFILES (App C2 21, 22), Corner and Straight Mode",
    test: ([X, Y, Z]) => {
      const y = Math.abs(Y);
      return Math.max(0, y - FW.span, FW.leadingEdgeX(y) - X, X - FW.trailingEdgeX(y), outsidePolygon(FW.section, [y, Z]));
    },
  },
  rw: {
    rule: "RV-RW-PROFILES (App C2 30), Corner Mode",
    test: ([X, Y, Z]) => {
      const y = Math.abs(Y);
      return Math.max(0, RW.x0 - X, X - RW.x1, y - RW.span, Z - RW.zTop, RW.zBottom(y) - Z);
    },
  },
  body: {
    rule: "RV-BODY-FRONT: nose cylinder, plan and lower bound (App C2 12)",
    test: ([X, Y, Z]) => {
      let e = Math.max(0, BODY_FRONT.noseX - X);
      if (X <= PLANES.XC - 875) e = Math.max(e, Z - noseTopLimit(X), bodyLowerLimit(X) - Z);
      if (X <= PLANES.XC + 75) e = Math.max(e, Math.abs(Y) - bodyPlanLimit(X));
      return e;
    },
  },
  sidepod: {
    rule: "RV-SIDEPOD and RV-EC plan and top (App C2 16, 17)",
    test: ([X, Y, Z]) => {
      const y = Math.abs(Y);
      if (X <= 1300) return Math.max(outsidePolygon(SIDEPOD.plan, [X, y]), SIDEPOD.z0 - Z, Z - SIDEPOD.z1);
      return Math.max(0, y - linear(ENGINE_COVER.plan, X), Z - ecTop(X));
    },
  },
  airbox: {
    rule: "Engine cover spine: Z <= 970, half-width <= 400 (App C2 12, 18)",
    test: ([, Y, Z]) => Math.max(0, Z - ENGINE_COVER.spineTop, Math.abs(Y) - 400),
  },
  tail: {
    rule: "RV-TAIL side and plan (App C2 19)",
    test: ([X, Y, Z]) => {
      const x = X - PLANES.XDIF;
      if (x < -110) return 0; // ahead of the tail volume: covered by the engine cover
      const plan = x <= 10 ? TAIL.halfWidth : TAIL.halfWidth - ((x - 10) * 85) / 750;
      return Math.max(0, x - 760, Math.abs(Y) - plan, outsidePolygon(TAIL.side, [x, Z]));
    },
  },
  "within-width": {
    rule: "Half-width 950 mm except tyres and rims (C2.3.1)",
    test: ([, Y]) => Math.max(0, Math.abs(Y) - HALF_WIDTH),
  },
};

export type Check = { name: string; rule: string; worstMm: number; vertices: number };

function runChecks(parts: Part[]): Check[] {
  const out: Check[] = [];
  for (const kind of Object.keys(TESTS) as CheckKind[]) {
    const { rule, test } = TESTS[kind];
    let worst = 0;
    let count = 0;
    for (const p of parts) {
      if (!p.checks?.includes(kind)) continue;
      const a = p.geometry.getAttribute("position");
      for (let i = 0; i < a.count; i++) {
        worst = Math.max(worst, test(fromScene(a.getX(i), a.getY(i), a.getZ(i))));
        count++;
      }
    }
    if (count) out.push({ name: kind, rule, worstMm: worst, vertices: count });
  }
  return out;
}

/** Reference-volume outlines for the blueprint overlay (FIA mm line pairs). */
export function envelopeLines(): Float32Array {
  const segs: V3[] = [];
  const poly = (pts: V3[], closed = true) => {
    for (let i = 0; i < pts.length - (closed ? 0 : 1); i++) segs.push(pts[i], pts[(i + 1) % pts.length]);
  };
  const subdivide = (p: readonly V2[], k = 8): V2[] =>
    p.flatMap((a, i) => {
      const b = p[(i + 1) % p.length];
      return Array.from({ length: k }, (_, j) => [a[0] + ((b[0] - a[0]) * j) / k, a[1] + ((b[1] - a[1]) * j) / k] as V2);
    });
  for (const s of [1, -1]) {
    // Front wing profiles: section with its swept leading- and trailing-edge trims.
    const sec = subdivide(FW.section);
    const front = sec.map(([y, z]) => [FW.leadingEdgeX(y), s * y, z] as V3);
    const rear = sec.map(([y, z]) => [FW.trailingEdgeX(y), s * y, z] as V3);
    poly(front);
    poly(rear);
    FW.section.forEach(([y, z]) => segs.push([FW.leadingEdgeX(y), s * y, z], [FW.trailingEdgeX(y), s * y, z]));
    // Rear wing profiles (cuboid with its lower trim).
    const rw: V2[] = [
      [0, 725],
      [150, 725],
      [575, 785],
      [575, 880],
      [0, 880],
    ];
    for (const x of [RW.x0, RW.x1]) poly(rw.map(([y, z]) => [x, s * y, z] as V3));
    rw.forEach(([y, z]) => segs.push([RW.x0, s * y, z], [RW.x1, s * y, z]));
    // Rear wing endplate band.
    const ep = subdivide(RWEP.section, 4);
    poly(ep.map(([y, z]) => [RWEP.frontX(z), s * y, z] as V3));
    poly(ep.map(([y, z]) => [RWEP.rearX(z), s * y, z] as V3));
    // Sidepod and engine cover plan at their top and bottom.
    for (const z of [SIDEPOD.z0, SIDEPOD.z1]) poly(SIDEPOD.plan.map(([x, y]) => [x, s * y, z] as V3));
    poly(
      ENGINE_COVER.plan.map(([x, y]) => [x, s * y, ecTop(x)] as V3),
      false,
    );
    // Wheel wake board volume.
    for (const z of [FLOOR_BOARD.z0, FLOOR_BOARD.z1]) poly(FLOOR_BOARD.plan.map(([x, y]) => [x, s * y, z] as V3));
    // Half-width limit at the ground.
    segs.push([-1400, s * HALF_WIDTH, GROUND_Z], [4300, s * HALF_WIDTH, GROUND_Z]);
  }
  // Nose top cylinder at Y = 0, from the nose to XC - 875.
  const nose: V3[] = stations(-1300, PLANES.XC - 875, 40).map((x) => [x, 0, noseTopLimit(x)]);
  poly(nose, false);
  // Axle planes at the ground (the wheelbase).
  for (const x of [PLANES.XF, PLANES.XR]) segs.push([x, -HALF_WIDTH, GROUND_Z], [x, HALF_WIDTH, GROUND_Z]);
  const out = new Float32Array(segs.length * 3);
  segs.forEach((p, i) => {
    const v = toScene(p);
    out.set([v.x, v.y, v.z], i * 3);
  });
  return out;
}

/* ---------------------------------------------------------------- build --- */

export type Built = {
  parts: Part[];
  checks: Check[];
  buildMs: number;
  triangles: number;
  dims: { lengthMm: number; widthMm: number; heightMm: number; wheelbaseMm: number };
};

export function buildCar(mode: AeroMode): Built {
  const t0 = performance.now();
  const parts: Part[] = [
    body(),
    ...sidepods(),
    airbox(),
    ...tail(),
    ...floor(),
    boards(),
    ...frontWing(mode),
    ...rearWing(mode),
    suspension(),
    halo(),
    ...cockpit(),
    ...wheels(),
  ];
  const checks = runChecks(parts);
  let triangles = 0;
  const box = new THREE.Box3();
  for (const p of parts) {
    p.geometry.computeBoundingBox();
    box.union(p.geometry.boundingBox!);
    const idx = p.geometry.getIndex();
    triangles += (idx ? idx.count : p.geometry.getAttribute("position").count) / 3;
  }
  return {
    parts,
    checks,
    buildMs: performance.now() - t0,
    triangles,
    dims: {
      lengthMm: (box.max.x - box.min.x) / S,
      widthMm: (box.max.z - box.min.z) / S,
      heightMm: (box.max.y - GROUND_Z * S) / S,
      wheelbaseMm: PLANES.XR - PLANES.XF,
    },
  };
}
