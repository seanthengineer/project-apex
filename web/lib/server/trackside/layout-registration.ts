import { readFile, stat } from "node:fs/promises";
import { join } from "node:path";

import type { Reference } from "@/lib/trackside/contract";
import { stationToXY } from "@/lib/trackside/geometry";
import { hasVisualAgreement } from "@/lib/trackside/satellite";

import { imageryMode } from "./access";

const R = 6378137;
const N = 192;
type Point = { x: number; y: number };
type Layout = {
  source: string;
  coordinates: [number, number][];
  imagery?: { release: number; captureDates: string[]; attribution: string };
  pavementReview?: { evidence: string; p95LimitM: number; maxLimitM: number };
};
type Registry = { sessions: Record<string, string>; layouts: Record<string, Layout> };

function sample(line: Point[], count: number): Point[] {
  const closed = [...line, line[0]];
  const steps = [0];
  for (let i = 1; i < closed.length; i++) {
    steps.push(steps[i - 1] + Math.hypot(closed[i].x - closed[i - 1].x, closed[i].y - closed[i - 1].y));
  }
  const length = steps[steps.length - 1];
  if (!(length > 0)) return [];
  let i = 1;
  return Array.from({ length: count }, (_, k) => {
    const at = length * k / count;
    while (steps[i] <= at) i++;
    const f = (at - steps[i - 1]) / (steps[i] - steps[i - 1]);
    return {
      x: closed[i - 1].x + f * (closed[i].x - closed[i - 1].x),
      y: closed[i - 1].y + f * (closed[i].y - closed[i - 1].y),
    };
  });
}

function fit(from: Point[], to: Point[]) {
  function centre(points: Point[]) {
    return points.reduce((p, q) => ({ x: p.x + q.x / points.length, y: p.y + q.y / points.length }), { x: 0, y: 0 });
  }
  const c = centre(from);
  const d = centre(to);
  let energy = 0;
  let dot = 0;
  let cross = 0;
  for (let i = 0; i < from.length; i++) {
    const x = from[i].x - c.x;
    const y = from[i].y - c.y;
    const u = to[i].x - d.x;
    const v = to[i].y - d.y;
    energy += x * x + y * y;
    dot += x * u + y * v;
    cross += x * v - y * u;
  }
  const a = dot / energy;
  const b = cross / energy;
  return {
    scale: Math.hypot(a, b),
    project: (p: Point) => ({
      x: d.x + a * (p.x - c.x) - b * (p.y - c.y),
      y: d.y + b * (p.x - c.x) + a * (p.y - c.y),
    }),
  };
}

function squared(a: Point, b: Point) {
  return (a.x - b.x) ** 2 + (a.y - b.y) ** 2;
}

function closest(p: Point, line: Point[]) {
  let x = line[0].x;
  let y = line[0].y;
  let distance = Infinity;
  for (let i = 0; i < line.length; i++) {
    const start = line[i];
    const end = line[(i + 1) % line.length];
    const dx = end.x - start.x;
    const dy = end.y - start.y;
    const denominator = dx * dx + dy * dy;
    if (denominator === 0) continue;
    const t = Math.max(0, Math.min(1, ((p.x - start.x) * dx + (p.y - start.y) * dy) / denominator));
    const candidateX = start.x + t * dx;
    const candidateY = start.y + t * dy;
    const error = (candidateX - p.x) ** 2 + (candidateY - p.y) ** 2;
    if (error < distance) {
      x = candidateX;
      y = candidateY;
      distance = error;
    }
  }
  return { x, y };
}

/** Match an analytical line without changing any part of the delivered reference. */
export function matchSatelliteLayout(reference: Reference, layout: Layout) {
  if (reference.provenance.data_kind !== "provider" || reference.line.length < 8 ||
      reference.line.length > 10_000 || layout.coordinates.length < 8 || layout.coordinates.length > 2048) return null;
  const local = reference.line.map(({ x_m, y_m }) => ({ x: x_m, y: y_m }));
  const lat = layout.coordinates[0][1] * Math.PI / 180;
  const ground = Math.cos(lat);
  const x0 = R * layout.coordinates[0][0] * Math.PI / 180;
  const y0 = R * Math.asinh(Math.tan(lat));
  const geographic = layout.coordinates.map(([lon, latitude]) => ({
    x: R * lon * Math.PI / 180 - x0,
    y: R * Math.asinh(Math.tan(latitude * Math.PI / 180)) - y0,
  }));
  const from = sample(local, N);
  const target = sample(geographic, N);
  if (!from.length || !target.length) return null;
  let transform = fit(from, target);
  let best = Infinity;
  for (const order of [target, [...target].reverse()]) {
    for (let offset = 0; offset < N; offset++) {
      const aligned = order.slice(offset).concat(order.slice(0, offset));
      const trial = fit(from, aligned);
      const score = from.reduce((sum, p, i) => sum + squared(trial.project(p), aligned[i]), 0);
      if (score < best) {
        best = score;
        transform = trial;
      }
    }
  }
  for (let i = 0; i < 32; i++) {
    const image = from.map(transform.project);
    const next = fit(from, image.map((p) => closest(p, geographic)));
    const change = from.reduce((sum, p, j) => sum + squared(next.project(p), image[j]), 0);
    transform = next;
    if (change < 0.0001) break;
  }
  const scale = transform.scale * ground;
  if (!(scale >= 0.95 && scale <= 1.05)) return null;
  const map = local.map(transform.project);
  const distances = [
    ...sample(map, 512).concat(map).map((p) => Math.sqrt(squared(p, closest(p, geographic))) * ground),
    ...sample(geographic, 512).concat(geographic).map((p) => Math.sqrt(squared(p, closest(p, map))) * ground),
  ].sort((a, b) => a - b);
  const p95M = distances[Math.ceil(distances.length * .95) - 1];
  const maxM = distances[distances.length - 1];
  const reviewedPavement = layout.pavementReview;
  if (!hasVisualAgreement(p95M, maxM, reviewedPavement)) return null;
  return {
    sessionId: reference.session_id,
    referenceId: reference.reference_id,
    classification: "visual",
    attribution: layout.imagery?.attribution ?? "Vantor, Earthstar Geographics, and the GIS User Community",
    archiveRelease: layout.imagery?.release,
    visualEvidence: { accepted: true, p95M, maxM, automatedLayout: true, reviewedPavement },
    fit: Array.from({ length: 24 }, (_, i) => {
      const stationM = i * reference.length_m / 24;
      const point = transform.project(stationToXY(reference.line, stationM, reference.length_m)!);
      return {
        stationM, longitude: (point.x + x0) / R * 180 / Math.PI,
        latitude: Math.atan(Math.sinh((point.y + y0) / R)) * 180 / Math.PI,
        source: layout.source,
      };
    }),
  };
}

let registry: { stamp: string; data: Promise<Registry> } | undefined;
const automatic = new Map<string, ReturnType<typeof matchSatelliteLayout>>();

/** The reviewed layout registry. A public deployment uses only an explicitly configured one. */
export function layoutRegistryPath(): string | null {
  return process.env.TRACKSIDE_SATELLITE_LAYOUT_REGISTRY ||
    (imageryMode() === "public" ? null : join(process.cwd(), "..", "outputs", "tmp", "trackside-satellite-layouts.json"));
}

export async function automaticSatelliteRegistration(reference: Reference) {
  const path = layoutRegistryPath();
  if (!path) return null;
  const info = await stat(/* turbopackIgnore: true */ path);
  if (!info.isFile() || info.size > 4_194_304) return null;
  const stamp = `${path}:${info.mtimeMs}:${info.size}`;
  if (registry?.stamp !== stamp) {
    registry = { stamp, data: readFile(/* turbopackIgnore: true */ path, "utf8").then(JSON.parse) };
    automatic.clear();
  }
  const data = await registry.data;
  if (registry.stamp !== stamp) return null;
  const cacheKey = `${reference.session_id}/${reference.reference_id}/${reference.provenance.input_fingerprint}`;
  if (automatic.has(cacheKey)) return automatic.get(cacheKey);
  const layout = data.layouts[data.sessions[reference.session_id]];
  const result = layout ? matchSatelliteLayout(reference, layout) : null;
  if (automatic.size >= 64) automatic.delete(automatic.keys().next().value!);
  automatic.set(cacheKey, result);
  return result;
}
