/**
 * The homepage car sequence (M10 Stage 2d, revised in Stage 2e): a condensed
 * engineering-to-carbon build, then one slow push-in that comes to rest on a
 * low side close-up of the cockpit, sidepod and engine cover. There is no pull
 * back: the close-up is the resting hero frame, and scrolling only lets it
 * breathe (Composition.scroll).
 *
 * Same grammar and rig as the 12 s lab sequence (./timeline, ./rig), shorter:
 * every channel is a pure function of one clock c (seconds, 0 to
 * HOME_DURATION), so the homepage can be skipped, scrubbed or replayed and
 * always lands on the same frame.
 *
 * Beats (c, seconds):
 *   0.0-1.3  blueprint grid, reference volumes and exploded section drawing (plan view)
 *   1.0-2.3  components dock, largest structure first (camera descending)
 *   1.9-3.7  drawing to primer to carbon, nose to tail; studio light rises
 *   3.0-7.0  push in along the near flank, settling on the side close-up; one
 *            reflection pass crosses the carbon and comes back to the approved light
 */
import type { Vec } from "@/lab/car2026/stage";
import type { Pose, Script } from "./rig";
import {
  cameraAt,
  clamp01,
  orbitFromView,
  orbitPosition,
  power1InOut,
  power2InOut,
  power3InOut,
  smooth,
  span,
  type Channels,
  type Orbit,
} from "./timeline";

export const HOME_DURATION = 7.0;

export type HomeChapter = { id: string; number: string; title: string; start: number };

/** Chapter read-out for the stage corner (names only: nothing here is a measurement). */
export const HOME_CHAPTERS: HomeChapter[] = [
  { id: "drawing", number: "01", title: "Section drawing", start: 0 },
  { id: "assembly", number: "02", title: "Assembly", start: 1.0 },
  { id: "material", number: "03", title: "Carbon", start: 1.9 },
  { id: "detail", number: "04", title: "Detail", start: 3.6 },
];

const chapterAt = (c: number) => {
  let i = 0;
  HOME_CHAPTERS.forEach((ch, k) => {
    if (c >= ch.start) i = k;
  });
  return i;
};

const fade = (t: number, a: number, b: number, c = Infinity, d = Infinity) =>
  Math.min(smooth(span(t, a, b)), 1 - smooth(span(t, c, d)));

export function homeChannels(time: number): Channels {
  const c = Math.min(HOME_DURATION, Math.max(0, time));
  return {
    t: c,
    chapter: chapterAt(c),
    grid: fade(c, 0, 0.4, 2.4, 3.2),
    envelopeDraw: power2InOut(span(c, 0.05, 0.9)),
    envelope: fade(c, 0, 0.01, 2.2, 3.0),
    labels: 0,
    slug: 0,
    drawFront: power1InOut(span(c, 0.2, 1.3)),
    sweepPrimer: power2InOut(span(c, 1.9, 3.1)),
    sweepCarbon: power2InOut(span(c, 2.4, 3.7)),
    scanPlane: fade(c, 1.85, 2.05, 2.9, 3.15),
    light: smooth(span(c, 1.6, 3.0)),
    shadow: smooth(span(c, 2.6, 3.6)),
    // One reflection pass across the carbon during the push-in, landing on the approved 0.
    envRotation: 0.42 - 0.42 * power2InOut(span(c, 3.4, HOME_DURATION)),
  };
}

/** Docking: a 0.55 s wave of starts (gaps shrinking), each 0.75 s long. */
const DOCK = { start: 1.0, spread: 0.55, duration: 0.75 };

export function homeExplode(c: number, k: number, n: number): number {
  const start = DOCK.start + DOCK.spread * (1 - (1 - k / Math.max(1, n - 1)) ** 1.6);
  return 1 - power3InOut(span(c, start, start + DOCK.duration));
}

const DEG = Math.PI / 180;

/**
 * Wider-than-reference frames keep the authored distance; narrower ones
 * (portrait phones) move the camera back along its own line of sight, so the
 * subject keeps its share of the frame's width without widening the lens.
 */
export const REFERENCE_ASPECT = 16 / 10;
export const fitFactor = (aspect: number, k = 0.85) => Math.max(1, REFERENCE_ASPECT / Math.max(0.2, aspect)) ** k;

/**
 * The resting close-up crops the car on purpose, so a portrait screen backs off
 * less than the build does: the cockpit and sidepod keep their scale and the
 * nose and tail leave the frame. The exponent eases over the push-in.
 */
const REST_FIT = 0.42;

/**
 * The resting homepage frame (Stage 2e): a low side close-up from the near
 * (+Z) flank, nose leaving the frame to the left, cockpit, halo, sidepod and
 * engine cover across it, after the approved landing reference
 * (design-references/m10/01_Landing_Approved.png), framed on this car.
 */
export const HOME_REST: Orbit = { az: -0.34, el: 10 * DEG, dist: 3.6, fov: 28, tx: 1.95, ty: 0.5, tz: 0.05 };

export type Composition = {
  /** Principal-point shift so the subject sits in the band below the settled mark. */
  shiftY: number;
  /**
   * Scroll progress over the first viewport (0 at rest, 1 once the destinations
   * are in view): the camera eases a little back and round, so the car stays
   * alive behind the panels without competing with them.
   */
  scroll: number;
  /**
   * Progress of the full-screen research statement (0 while it is below the
   * fold, 1 once it fills the screen): the camera settles a little further back
   * and above, and the blueprint floor the car was drawn on returns beneath it.
   */
  statement: number;
  /**
   * Reduced motion: the resting camera holds its frame however far the visitor
   * scrolls (no easing back, no lowering under the statement). The statement
   * still brings the blueprint floor back, which is a fade, not a movement.
   */
  still?: boolean;
};

/** The resting frame as the visitor scrolls (p and q in [0, 1]). */
export function restOrbit(p: number, q = 0): Orbit {
  const u = smooth(clamp01(p));
  const v = smooth(clamp01(q));
  return {
    ...HOME_REST,
    az: HOME_REST.az - 0.16 * u - 0.12 * v,
    el: HOME_REST.el + 3 * DEG * u + 5 * DEG * v,
    dist: HOME_REST.dist * (1 + 0.22 * u) * (1 + 0.12 * v),
    ty: HOME_REST.ty - 0.04 * u - 0.04 * v,
  };
}

/** Principal-point shift (fraction of the frame height) that lowers the car under the statement on portrait screens. */
const STATEMENT_LOWER = 0.2;

/** Opacity of the blueprint floor grid under the resting car at statement progress q. */
export const statementGrid = (q: number) => 0.6 * smooth(clamp01((q - 0.15) / 0.7));

export type DecalAnchor = { point: Vec; normal: Vec };

function poseOf(o: Orbit, aspect: number, shiftY: number, k = 0.85): Pose {
  const f = fitFactor(aspect, k);
  const pos = orbitPosition({ ...o, dist: o.dist * f });
  return { pos, target: [o.tx, o.ty, o.tz], fov: o.fov, shiftY };
}

export function homeKeys(anchor: DecalAnchor | null): { t: number; o: Orbit }[] {
  // Without a decal (branding off or no hit) the close-up frames the same flank.
  const [px, py, pz] = anchor?.point ?? [1.98, 0.355, 0.68];
  return [
    { t: 0, o: { az: 0, el: 88.5 * DEG, dist: 15.6, fov: 16, tx: 1.45, ty: 0, tz: 0 } },
    { t: 1.4, o: { az: -0.4, el: 42 * DEG, dist: 11.5, fov: 22, tx: 1.45, ty: 0.2, tz: 0 } },
    { t: 3.0, o: { az: -0.95, el: 16 * DEG, dist: 8.2, fov: 25, tx: 1.5, ty: 0.3, tz: 0 } },
    { t: 4.7, o: { az: -0.62, el: 11 * DEG, dist: 4.0, fov: 27, tx: px - 0.05, ty: py + 0.08, tz: pz * 0.5 } },
    { t: HOME_DURATION, o: HOME_REST },
  ];
}

/** The homepage sequence. `comp` is read on every frame, so layout changes apply at once. */
export function homeScript(anchor: DecalAnchor | null, comp: Composition): Script {
  const keys = homeKeys(anchor);
  return {
    duration: HOME_DURATION,
    channels: (c) => {
      const ch = homeChannels(c);
      // At rest only: the statement brings the drawing floor back under the finished car.
      return c >= HOME_DURATION && comp.statement > 0 ? { ...ch, grid: statementGrid(comp.statement) } : ch;
    },
    camera: (c, aspect) => {
      // Under reduced motion scrolling never reaches the camera (Composition.still).
      const scrolled = !comp.still;
      const base =
        c >= HOME_DURATION ? (scrolled ? restOrbit(comp.scroll, comp.statement) : restOrbit(0)) : cameraAt(keys, c);
      // Into the rest, a portrait frame centres the cockpit and looks a little more from above.
      const rest = smooth(span(c, 4.7, HOME_DURATION));
      const tall = clamp01((REFERENCE_ASPECT / Math.max(0.2, aspect) - 1) / 2.5) * rest;
      const o: Orbit = { ...base, tx: base.tx - 0.24 * tall, el: base.el + 5 * DEG * tall };
      const k = 0.85 + (REST_FIT - 0.85) * rest;
      // The page band only matters once the mark has settled at the top; ease it in. On a
      // portrait screen the statement's words take the upper half, so the car lowers under them.
      const lower = scrolled ? STATEMENT_LOWER * tall * smooth(clamp01(comp.statement)) : 0;
      return poseOf(o, aspect, comp.shiftY * smooth(span(c, 2.4, 4.0)) + lower, k);
    },
    explode: homeExplode,
  };
}

/** A script whose camera backs off along its line of sight on narrow frames (see fitFactor). */
export function fitScript(script: Script): Script {
  return {
    ...script,
    camera: (t, aspect) => {
      const p = script.camera(t, aspect);
      const f = fitFactor(aspect);
      const pos = p.pos.map((v, i) => p.target[i] + (v - p.target[i]) * f) as Vec;
      return { ...p, pos };
    },
  };
}

/**
 * Settle from the last frame of one script onto the first of another
 * (the lab's 12 s build ending on the homepage frame): only the camera moves,
 * through orbit space with zero velocity at both ends.
 */
export function blendScript(from: Script, fromT: number, to: Script, toT: number, duration: number): Script {
  return {
    duration,
    channels: (t) => ({ ...to.channels(toT), t }),
    explode: (_t, k, n) => to.explode(toT, k, n),
    camera: (t, aspect) => {
      const a = from.camera(fromT, aspect);
      const b = to.camera(toT, aspect);
      const oa = orbitFromView({ pos: a.pos, target: a.target, fov: a.fov });
      const ob = orbitFromView({ pos: b.pos, target: b.target, fov: b.fov });
      const u = power2InOut(clamp01(t / duration));
      const mix = (x: number, y: number) => x + (y - x) * u;
      const o: Orbit = {
        az: mix(oa.az, ob.az),
        el: mix(oa.el, ob.el),
        dist: mix(oa.dist, ob.dist),
        fov: mix(oa.fov, ob.fov),
        tx: mix(oa.tx, ob.tx),
        ty: mix(oa.ty, ob.ty),
        tz: mix(oa.tz, ob.tz),
      };
      return {
        pos: orbitPosition(o),
        target: [o.tx, o.ty, o.tz],
        fov: o.fov,
        shiftY: mix(a.shiftY ?? 0, b.shiftY ?? 0),
      };
    },
  };
}
