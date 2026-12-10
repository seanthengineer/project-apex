/**
 * LAB PROTOTYPE (M10 Stage 2): engineering drawing and exploded-view data for
 * the car transition, derived from the approved 2026 car geometry.
 *
 * Nothing here changes the approved car. Parts whose geometry merges the left
 * and right sides are only partitioned into two index subsets that share the
 * original vertex buffers, so every triangle is drawn exactly once; the
 * drawing is computed from the same triangles (plane sections plus feature
 * edges), so it is the car's own geometry, not an illustration of it.
 */
import * as THREE from "three";
import type { MatKey, Part } from "@/lab/car2026/build";

export type Piece = {
  /** Source part name, with "left" or "right" appended when it was split. */
  name: string;
  source: string;
  geometry: THREE.BufferGeometry;
  material: MatKey | MatKey[];
  checks: Part["checks"];
  /** Assembly group index (dock order), or -1 for parts that never move. */
  group: number;
  /** Exploded offset in scene metres. */
  offset: THREE.Vector3;
  /** Section drawing: segment end points (scene metres) sorted by their lower X. */
  lines: Float32Array;
  /** Lower X of each segment, ascending (for the drawing front). */
  lineMinX: Float32Array;
};

/** Assembly groups in dock order: the largest structure first, the details last. */
export const GROUPS = [
  "floor",
  "sidepods",
  "engine cover and tail",
  "front wing",
  "rear wing",
  "wheel wake boards",
  "wheels",
  "halo, driver and mirrors",
] as const;

type Rule = { match: RegExp; group: number; offset: [number, number, number]; outward?: number; split?: boolean };

/**
 * Exploded-view directions. Outward offsets point away from the centreline
 * (scene Z); a split part's two halves move to opposite sides.
 */
const RULES: Rule[] = [
  { match: /^(floor|diffuser|diffuser fences)$/, group: 0, offset: [0, -0.55, 0] },
  { match: /sidepod$/, group: 1, offset: [0, 0, 0], outward: 0.8 },
  { match: /^airbox/, group: 2, offset: [0, 0.55, 0] },
  { match: /^(tail|rain light|tailpipe|tailpipe bore)$/, group: 2, offset: [0.6, 0.08, 0] },
  { match: /^front wing/, group: 3, offset: [-0.9, -0.04, 0] },
  { match: /^rear wing/, group: 4, offset: [0.6, 0.55, 0] },
  { match: /^wheel wake boards$/, group: 5, offset: [0, 0.05, 0], outward: 0.9, split: true },
  { match: /^(tyres|rims|wheel interiors)$/, group: 6, offset: [0, 0, 0], outward: 1.0, split: true },
  { match: /^halo$/, group: 7, offset: [0, 0.5, 0] },
  { match: /^(helmet|visor)$/, group: 7, offset: [0, 0.32, 0] },
  { match: /^mirrors$/, group: 7, offset: [0, 0.18, 0], outward: 0.35, split: true },
];

/** Section pitch along X, metres (60 mm). Offset so no plane falls exactly on a loft station. */
export const SECTION_PITCH = 0.06;
const SECTION_PHASE = 0.0137;
/** Feature edges: crease angle in degrees. */
export const CREASE_DEG = 40;

function triangleIndices(g: THREE.BufferGeometry): Uint32Array {
  const idx = g.getIndex();
  if (idx) return Uint32Array.from(idx.array as ArrayLike<number>);
  const n = g.getAttribute("position").count;
  return Uint32Array.from({ length: n }, (_, i) => i);
}

/** Partition a geometry's triangles by the sign of their centroid Z, sharing its attributes. */
export function splitBySide(g: THREE.BufferGeometry): [THREE.BufferGeometry, THREE.BufferGeometry] {
  if (g.groups.length > 1) throw new Error("splitBySide expects a single-material geometry");
  const pos = g.getAttribute("position");
  const tri = triangleIndices(g);
  const sides: number[][] = [[], []];
  for (let i = 0; i < tri.length; i += 3) {
    const z = pos.getZ(tri[i]) + pos.getZ(tri[i + 1]) + pos.getZ(tri[i + 2]);
    sides[z >= 0 ? 0 : 1].push(tri[i], tri[i + 1], tri[i + 2]);
  }
  return sides.map((s) => {
    const out = new THREE.BufferGeometry();
    for (const [name, attr] of Object.entries(g.attributes)) out.setAttribute(name, attr);
    out.setIndex(s);
    out.computeBoundingBox();
    out.computeBoundingSphere();
    return out;
  }) as [THREE.BufferGeometry, THREE.BufferGeometry];
}

/**
 * Engineering drawing of one geometry: its intersections with the planes
 * X = k * pitch (sections) plus its feature edges. Returns segments sorted by
 * their lower X so a drawing front can reveal them nose to tail.
 */
export function drawingLines(g: THREE.BufferGeometry, pitch = SECTION_PITCH): { lines: Float32Array; minX: Float32Array } {
  const pos = g.getAttribute("position");
  const tri = triangleIndices(g);
  const segs: number[] = [];
  const p = [new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3()];
  for (let i = 0; i < tri.length; i += 3) {
    for (let k = 0; k < 3; k++) p[k].fromBufferAttribute(pos, tri[i + k]);
    const lo = Math.min(p[0].x, p[1].x, p[2].x);
    const hi = Math.max(p[0].x, p[1].x, p[2].x);
    for (let k = Math.ceil((lo - SECTION_PHASE) / pitch); k * pitch + SECTION_PHASE <= hi; k++) {
      const x = k * pitch + SECTION_PHASE;
      const hits: number[] = [];
      for (let e = 0; e < 3; e++) {
        const a = p[e];
        const b = p[(e + 1) % 3];
        if ((a.x - x) * (b.x - x) < 0) {
          const u = (x - a.x) / (b.x - a.x);
          hits.push(x, a.y + (b.y - a.y) * u, a.z + (b.z - a.z) * u);
        }
      }
      if (hits.length === 6) segs.push(...hits);
    }
  }
  const edges = new THREE.EdgesGeometry(g, CREASE_DEG).getAttribute("position").array as Float32Array;
  for (let i = 0; i < edges.length; i++) segs.push(edges[i]);
  return sortSegments(segs);
}

/** Sort line-segment pairs (x, y, z, x, y, z) by their lower X. */
export function sortSegments(segs: ArrayLike<number>): { lines: Float32Array; minX: Float32Array } {
  const n = Math.floor(segs.length / 6);
  const order = Array.from({ length: n }, (_, i) => i);
  const lower = (i: number) => Math.min(segs[i * 6], segs[i * 6 + 3]);
  order.sort((a, b) => lower(a) - lower(b));
  const lines = new Float32Array(n * 6);
  const minX = new Float32Array(n);
  order.forEach((s, i) => {
    for (let k = 0; k < 6; k++) lines[i * 6 + k] = segs[s * 6 + k];
    minX[i] = lower(s);
  });
  return { lines, minX };
}

/** Number of sorted segments whose lower X is at or behind the front. */
export function drawnCount(minX: Float32Array, front: number): number {
  let lo = 0;
  let hi = minX.length;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (minX[mid] <= front) lo = mid + 1;
    else hi = mid;
  }
  return lo;
}

/** Split, group and draw the approved parts for the transition. */
export function piecesFromParts(parts: Part[]): Piece[] {
  const out: Piece[] = [];
  for (const part of parts) {
    const rule = RULES.find((r) => r.match.test(part.name));
    const halves: [string, THREE.BufferGeometry][] = rule?.split
      ? splitBySide(part.geometry).map((g, i) => [i === 0 ? "left" : "right", g] as [string, THREE.BufferGeometry])
      : [["", part.geometry]];
    for (const [side, geometry] of halves) {
      geometry.computeBoundingBox();
      const centreZ = (geometry.boundingBox!.min.z + geometry.boundingBox!.max.z) / 2;
      const offset = new THREE.Vector3(...(rule?.offset ?? [0, 0, 0]));
      if (rule?.outward) offset.z += Math.sign(centreZ || 1) * rule.outward;
      const { lines, minX } = drawingLines(geometry);
      out.push({
        name: side ? `${part.name} (${side})` : part.name,
        source: part.name,
        geometry,
        material: part.material,
        checks: part.checks,
        group: rule?.group ?? -1,
        offset,
        lines,
        lineMinX: minX,
      });
    }
  }
  return out;
}
