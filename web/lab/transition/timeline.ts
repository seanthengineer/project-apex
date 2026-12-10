/**
 * LAB PROTOTYPE (M10 Stage 2): the engineering-to-carbon car transition.
 *
 * One clock, t in seconds from 0 to DURATION, drives every channel through
 * pure functions, so the sequence can be scrubbed backwards and forwards and
 * always produces the same frame. It follows the grammar of the approved logo
 * reveal: lines draw, material wipes in behind them, one glint, never repeated.
 *
 * Beats (seconds):
 *   01 Reference volumes 0.0-2.2  grid and FIA reference volumes draw nose to tail (plan view)
 *   02 Section drawing   2.0-4.6  exploded components draw as sections, camera tilts down
 *   03 Assembly          4.5-7.0  components dock into the volumes, largest first
 *   04 Material          6.9-9.9  drawing to primer to carbon in two overlapping sweeps; studio light rises
 *   05 Finish            9.6-12.0 one reflection sweep while the camera settles on the approved hero frame
 */
import type { ViewSpec } from "@/lab/car2026/stage";

export const DURATION = 12;

export type Chapter = { id: string; number: string; title: string; start: number; still: number };

/** `still` is the frame shown for the chapter under reduced motion. */
export const CHAPTERS: Chapter[] = [
  { id: "reference", number: "01", title: "Reference volumes", start: 0, still: 2.2 },
  { id: "drawing", number: "02", title: "Section drawing", start: 2.0, still: 4.45 },
  { id: "assembly", number: "03", title: "Assembly", start: 4.6, still: 7.0 },
  { id: "material", number: "04", title: "Material", start: 7.0, still: 8.35 },
  { id: "finish", number: "05", title: "Finish", start: 10.0, still: DURATION },
];

export function chapterAt(t: number): number {
  let i = 0;
  CHAPTERS.forEach((c, k) => {
    if (t >= c.start) i = k;
  });
  return i;
}

/* --------------------------------------------------------------- easing --- */

export const clamp01 = (v: number) => Math.min(1, Math.max(0, v));
/** Progress of t through [a, b], clamped to 0..1. */
export const span = (t: number, a: number, b: number) => clamp01((t - a) / (b - a));
/** The GSAP curves the logo reveal uses, written out so the clock stays pure. */
export const power1InOut = (u: number) => (u < 0.5 ? 2 * u * u : 1 - (-2 * u + 2) ** 2 / 2);
export const power2InOut = (u: number) => (u < 0.5 ? 4 * u ** 3 : 1 - (-2 * u + 2) ** 3 / 2);
export const power3InOut = (u: number) => (u < 0.5 ? 8 * u ** 4 : 1 - (-2 * u + 2) ** 4 / 2);
export const smooth = (u: number) => u * u * (3 - 2 * u);

/** Fade in over [a, b] and out over [c, d]. */
const fade = (t: number, a: number, b: number, c = Infinity, d = Infinity) =>
  Math.min(smooth(span(t, a, b)), 1 - smooth(span(t, c, d)));

/* --------------------------------------------------------------- camera --- */

/** Camera as an orbit about a target: azimuth from +Z towards +X, elevation, distance. */
export type Orbit = { az: number; el: number; dist: number; fov: number; tx: number; ty: number; tz: number };

export function orbitFromView(v: ViewSpec): Orbit {
  const [px, py, pz] = v.pos;
  const [tx, ty, tz] = v.target;
  const dx = px - tx;
  const dy = py - ty;
  const dz = pz - tz;
  const dist = Math.hypot(dx, dy, dz);
  return { az: Math.atan2(dx, dz), el: Math.asin(dy / dist), dist, fov: v.fov, tx, ty, tz };
}

export function orbitPosition(o: Orbit): [number, number, number] {
  const h = o.dist * Math.cos(o.el);
  return [o.tx + h * Math.sin(o.az), o.ty + o.dist * Math.sin(o.el), o.tz + h * Math.cos(o.az)];
}

const DEG = Math.PI / 180;

/**
 * Camera keys. The first sees the car in plan, like the drawing it starts as,
 * through a long lens; the lens widens as the camera descends (a gentle dolly
 * zoom) and the last key is the approved hero frame, passed in by the caller.
 */
export function cameraKeys(hero: ViewSpec): { t: number; o: Orbit }[] {
  return [
    { t: 0, o: { az: 0, el: 88.5 * DEG, dist: 15.6, fov: 16, tx: 1.45, ty: 0, tz: 0 } },
    { t: 2.1, o: { az: -0.06, el: 80 * DEG, dist: 15.0, fov: 16.5, tx: 1.45, ty: 0, tz: 0 } },
    { t: 4.5, o: { az: -0.5, el: 38 * DEG, dist: 11.2, fov: 23, tx: 1.45, ty: 0.25, tz: 0 } },
    { t: 7.0, o: { az: -1.12, el: 15 * DEG, dist: 8.7, fov: 26, tx: 1.45, ty: 0.32, tz: 0 } },
    { t: 9.7, o: { az: -0.95, el: 12.5 * DEG, dist: 7.6, fov: 27.4, tx: 1.36, ty: 0.3, tz: 0 } },
    { t: DURATION, o: orbitFromView(hero) },
  ];
}

/**
 * Monotone cubic Hermite through the keys (Fritsch-Carlson slopes), with zero
 * velocity at the first and last key: the camera eases out of the plan view
 * and settles onto the hero frame without overshooting any key.
 */
export function hermite(ts: readonly number[], ys: readonly number[], t: number): number {
  const n = ts.length;
  if (t <= ts[0]) return ys[0];
  if (t >= ts[n - 1]) return ys[n - 1];
  const h = ts.slice(1).map((v, i) => v - ts[i]);
  const d = h.map((hi, i) => (ys[i + 1] - ys[i]) / hi);
  const m = ts.map((_, i) => {
    if (i === 0 || i === n - 1) return 0;
    if (d[i - 1] * d[i] <= 0) return 0;
    const w1 = 2 * h[i] + h[i - 1];
    const w2 = h[i] + 2 * h[i - 1];
    return (w1 + w2) / (w1 / d[i - 1] + w2 / d[i]);
  });
  let k = 0;
  while (t > ts[k + 1]) k++;
  const u = (t - ts[k]) / h[k];
  const h00 = 2 * u ** 3 - 3 * u ** 2 + 1;
  const h10 = u ** 3 - 2 * u ** 2 + u;
  const h01 = -2 * u ** 3 + 3 * u ** 2;
  const h11 = u ** 3 - u ** 2;
  return h00 * ys[k] + h10 * h[k] * m[k] + h01 * ys[k + 1] + h11 * h[k] * m[k + 1];
}

export function cameraAt(keys: { t: number; o: Orbit }[], t: number): Orbit {
  const ts = keys.map((k) => k.t);
  const ch = (f: (o: Orbit) => number) =>
    hermite(
      ts,
      keys.map((k) => f(k.o)),
      t,
    );
  return {
    az: ch((o) => o.az),
    el: ch((o) => o.el),
    dist: ch((o) => o.dist),
    fov: ch((o) => o.fov),
    tx: ch((o) => o.tx),
    ty: ch((o) => o.ty),
    tz: ch((o) => o.tz),
  };
}

/* --------------------------------------------------------------- assembly --- */

/** Assembly starts here; groups dock in importance order with shrinking gaps. */
export const DOCK_START = 4.5;
export const DOCK_SPREAD = 1.3;
export const DOCK_DURATION = 1.15;

/** Start of group k of n: gaps shrink as the group goes on (a wave, not a queue). */
export function dockStart(k: number, n: number): number {
  return DOCK_START + DOCK_SPREAD * (1 - (1 - k / Math.max(1, n - 1)) ** 1.6);
}

export function dockEnd(k: number, n: number): number {
  return dockStart(k, n) + DOCK_DURATION;
}

/** Remaining explode fraction of group k of n at time t (1 = fully exploded, 0 = docked). */
export function explodeAt(t: number, k: number, n: number): number {
  return 1 - power3InOut(span(t, dockStart(k, n), dockEnd(k, n)));
}

/* --------------------------------------------------------------- channels --- */

export type Channels = {
  t: number;
  chapter: number;
  /** Blueprint grid and reference planes. */
  grid: number;
  /** Fraction of the reference-volume outline drawn (nose to tail), and its opacity. */
  envelopeDraw: number;
  envelope: number;
  /** Dimension labels. */
  labels: number;
  /** Chapter title card; it leaves as the camera settles, so the sequence ends on the bare hero frame. */
  slug: number;
  /** Section-drawing front, 0 (nose) to 1 (tail). */
  drawFront: number;
  /** Drawing-to-primer sweep and primer-to-carbon sweep, 0 (nose) to 1 (tail). */
  sweepPrimer: number;
  sweepCarbon: number;
  /** The scan plane that leads the first sweep. */
  scanPlane: number;
  /** Studio light, environment and ground shadow, 0 to 1 of the approved values. */
  light: number;
  shadow: number;
  /** Environment rotation about Y in radians: the single reflection sweep, ending at 0. */
  envRotation: number;
};

export function channelsAt(time: number): Channels {
  const t = Math.min(DURATION, Math.max(0, time));
  return {
    t,
    chapter: chapterAt(t),
    grid: fade(t, 0, 0.6, 7.4, 8.8),
    envelopeDraw: power2InOut(span(t, 0.25, 2.1)),
    envelope: fade(t, 0, 0.01, 8.2, 9.4),
    labels: fade(t, 1.0, 1.6, 2.7, 3.3),
    slug: 1 - smooth(span(t, 11.2, 11.9)),
    drawFront: power1InOut(span(t, 1.9, 4.4)),
    sweepPrimer: power2InOut(span(t, 6.9, 8.9)),
    sweepCarbon: power2InOut(span(t, 7.7, 9.9)),
    scanPlane: fade(t, 6.85, 7.15, 8.6, 9.0),
    light: smooth(span(t, 6.4, 8.2)),
    shadow: smooth(span(t, 7.6, 9.4)),
    envRotation: -0.9 * (1 - power2InOut(span(t, 9.6, 11.8))),
  };
}
