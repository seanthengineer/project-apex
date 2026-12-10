/**
 * APEX mark geometry: LAB PROTOTYPE, not yet approved for production.
 *
 * Source: the owner-approved logo, design-references/m10/04_APEX_Logo_User_Approved.webp
 * (557 x 165 px). Every coordinate below is in that image's pixel frame, so the
 * prototype can be overlaid on the reference for review. The letters are
 * constructed vector geometry, never a trace or an embedded raster.
 *
 * How the numbers were obtained (4 December 2026):
 * - Letters: brightness threshold (luminance > 95), stroke runs measured row by
 *   row, edges fitted as straight lines. Cap line y = 105.5, baseline y = 149.5,
 *   so the cap height is 44 px.
 * - Slant: the E bars step left 0.52 px per px of height (about 27.5 degrees).
 *   The A, P and X use their own measured slopes.
 * - Arc: an intensity-weighted centreline from x = 150 to 475 fits a circle with
 *   centre (338.7, 681.0) and radius 613.6, RMS residual 0.56 px. The logo arc is
 *   a constant-radius corner, which the reveal animation uses.
 * - Terminal: the amber quadrilateral measured at x 481 to 510, y 84 to 96.
 */

export type Point = readonly [number, number];

/** Cap line, baseline and slant of the lettering (reference pixels). */
export const CAP_Y = 105.5;
export const BASE_Y = 149.5;
export const SLANT = 0.52; // dx per dy, leftwards going down

/** Polygon to SVG path data. */
export function polygonPath(points: readonly Point[]): string {
  return (
    points.map(([x, y], i) => `${i === 0 ? "M" : "L"}${round(x)} ${round(y)}`).join(" ") +
    " Z"
  );
}

function round(v: number): number {
  return Math.round(v * 100) / 100;
}

/**
 * A: an open lambda without a crossbar. The left leg is a long blade that
 * continues below the baseline to a point; the right leg is a short stroke.
 * The blade's inner edge kinks at the baseline (measured slope -1.45 above,
 * -2.0 below), which sharpens the point.
 */
export const LETTER_A: readonly Point[] = [
  [104.7, 105.5], // top flat, left
  [116.8, 105.5], // top flat, right
  [137.7, 149.5], // right leg, outer foot (slope +0.476)
  [125.7, 149.5], // right leg, inner foot (slope +0.4545)
  [108.3, 111.3], // crotch: intersection of the two inner edges
  [53.5, 149.0], // blade inner edge at the baseline (slope -1.4545)
  [22.5, 164.5], // blade point
  [41.3, 148.5], // blade outer edge at the baseline (slope -1.476)
];

/**
 * P: open at the upper left. A top bar runs into a slanted, rounded right side
 * and returns as the bowl bar, from which a short slanted stem drops to the
 * baseline. There is no stem between the top bar and the bowl bar.
 */
export const LETTER_P_PATH = [
  "M186 105",
  "L257 105",
  "Q264 105 263.5 112", // rounded outer top-right corner
  "L256 127.5", // right side, slope -0.48
  "Q254 134.5 246 134.5", // rounded outer bottom-right corner
  "L181 134.5", // bowl bar, lower edge
  "L174 149.5", // stem, right edge (slope -0.47)
  "L163.5 149.5", // stem foot
  "L173.5 128.5", // stem, left edge
  "L241 128.5", // bowl bar, upper edge
  "Q247.5 128.5 248.5 124", // rounded inner bottom-right corner
  "L252 115", // inner right edge
  "Q252.6 111.5 249.5 111.5", // inner top-right corner
  "L183 111.5", // top bar, lower edge
  "Z",
].join(" ");

/** E: three slanted bars, no stem. The middle bar is shorter and inset. */
export const LETTER_E_BARS: readonly (readonly Point[])[] = [
  [
    [301, 105],
    [378.5, 105],
    [375.5, 111.5],
    [298, 111.5],
  ],
  [
    [291, 123],
    [353.5, 123],
    [349.5, 130.5],
    [288, 130.5],
  ],
  [
    [281, 143],
    [359.5, 143],
    [356, 149.5],
    [278, 149.5],
  ],
];

/**
 * X: two crossing strokes with different slopes, merged into one outline.
 * Stroke 1 runs top-left to bottom-right (slope +1.21); stroke 2 runs top-right
 * to bottom-left (slope -1.90). The four notches are computed edge intersections.
 */
export const LETTER_X: readonly Point[] = [
  [406.5, 105],
  [420.5, 105],
  [439.71, 121.44], // notch: stroke 1 right edge x stroke 2 left edge
  [470, 105],
  [484.5, 105],
  [445.52, 126.41], // notch: stroke 1 right edge x stroke 2 right edge
  [472.5, 149.5],
  [459, 149.5],
  [437.17, 131.0], // notch: stroke 1 left edge x stroke 2 right edge
  [403.5, 149.5],
  [388, 149.5],
  [431.29, 126.01], // notch: stroke 1 left edge x stroke 2 left edge
];

export interface LetterShape {
  id: "A" | "P" | "E" | "X";
  d: string;
}

export const LETTERS: readonly LetterShape[] = [
  { id: "A", d: polygonPath(LETTER_A) },
  { id: "P", d: LETTER_P_PATH },
  { id: "E", d: LETTER_E_BARS.map(polygonPath).join(" ") },
  { id: "X", d: polygonPath(LETTER_X) },
];

/* ---------------------------------------------------------------- arc --- */

/** The arc's circle, fitted to the reference (RMS 0.56 px). */
export const ARC_CIRCLE = { cx: 338.7, cy: 681.0, r: 613.6 } as const;

/** Arc extent along x (the hairline start is faint in the reference). */
export const ARC_X0 = 142;
export const ARC_X1 = 488;

/** y on the upper half of the arc circle for a given x. */
export function arcY(x: number): number {
  const { cx, cy, r } = ARC_CIRCLE;
  return cy - Math.sqrt(r * r - (x - cx) * (x - cx));
}

function arcAngle(x: number): number {
  const { cx, cy } = ARC_CIRCLE;
  return Math.atan2(arcY(x) - cy, x - cx);
}

/** Points along the arc centreline, evenly spaced by angle (= by arc length). */
export function arcCentreline(n: number, x0 = ARC_X0, x1 = ARC_X1): Point[] {
  const { cx, cy, r } = ARC_CIRCLE;
  const a0 = arcAngle(x0);
  const a1 = arcAngle(x1);
  const out: Point[] = [];
  for (let i = 0; i < n; i++) {
    const a = a0 + ((a1 - a0) * i) / (n - 1);
    out.push([cx + r * Math.cos(a), cy + r * Math.sin(a)]);
  }
  return out;
}

/**
 * Stroke thickness along the arc, u in [0, 1]: a hairline at the start growing
 * to about 5.9 px at the end. This matches the reference's visible taper; the
 * reference's glow is deliberately not reproduced as thickness.
 */
export function arcThickness(u: number): number {
  return 0.3 + 5.6 * Math.pow(u, 1.15);
}

/** Tapered arc ("blade") as a filled outline. */
export function arcBladePath(n = 72, x0 = ARC_X0, x1 = ARC_X1): string {
  const { cx, cy } = ARC_CIRCLE;
  const centre = arcCentreline(n, x0, x1);
  const outer: Point[] = [];
  const inner: Point[] = [];
  centre.forEach(([x, y], i) => {
    const u = i / (n - 1);
    const half = arcThickness(u) / 2;
    const len = Math.hypot(x - cx, y - cy);
    const nx = (x - cx) / len;
    const ny = (y - cy) / len;
    outer.push([x + nx * half, y + ny * half]);
    inner.push([x - nx * half, y - ny * half]);
  });
  return polygonPath([...outer, ...inner.reverse()]);
}

/** The amber terminal beyond the arc's end. */
export const TERMINAL: readonly Point[] = [
  [495.5, 84],
  [510, 88],
  [498.5, 96],
  [481, 96],
];

export const TERMINAL_PATH = polygonPath(TERMINAL);
export const TERMINAL_CENTRE: Point = [496.3, 91];

/* ------------------------------------------------------------ framing --- */

/** Tight bounds of the finished mark, with a small margin. */
export const MARK_VIEWBOX = "16 60 500 108";

/**
 * Construction lines: the mark's own geometry, not decoration. They show the
 * cap line, the baseline, two slant guides and the arc's full circle beyond
 * its drawn extent.
 */
export const CONSTRUCTION = {
  capLine: { x1: 8, x2: 548, y: CAP_Y },
  baseLine: { x1: 8, x2: 548, y: BASE_Y },
  slantGuides: [
    // through the E bars' left ends
    { x1: 301 + SLANT * (105 - 40), y1: 40, x2: 301 - SLANT * (175 - 105), y2: 175 },
    // through the P stem's left edge
    { x1: 173.5 + 0.476 * (128.5 - 40), y1: 40, x2: 173.5 - 0.476 * (175 - 128.5), y2: 175 },
  ],
  arcExtended: { x0: 40, x1: 545 },
} as const;

/** Colours sampled from the reference and mapped onto the APEX palette. */
export const MARK_COLOURS = {
  /**
   * Diagonal machined steel (owner refinement, 4 December 2026): cool, clean
   * blue-grey from a bright upper-left to a deeper steel lower-right. Less
   * muted than the reference sampling; still not mirror chrome.
   */
  metal: [
    { offset: 0, color: "#eef5f9" },
    { offset: 0.22, color: "#d3dfe7" },
    { offset: 0.5, color: "#aebcc6" },
    { offset: 0.78, color: "#97a4ae" },
    { offset: 1, color: "#7d8994" },
  ],
  /**
   * Reflection overlay across the letter height (0 = cap line, 1 = baseline):
   * skylight, a crisp dark horizon at 0.47, then a soft lift from below.
   */
  reflect: [
    { offset: 0, color: "#ffffff", opacity: 0.55 },
    { offset: 0.28, color: "#ffffff", opacity: 0.16 },
    { offset: 0.465, color: "#ffffff", opacity: 0 },
    { offset: 0.475, color: "#0a1620", opacity: 0.28 },
    { offset: 0.66, color: "#0a1620", opacity: 0.1 },
    { offset: 0.86, color: "#ffffff", opacity: 0.04 },
    { offset: 1, color: "#ffffff", opacity: 0.24 },
  ],
  /**
   * Arc: machined silver along its whole length (owner specification, 10
   * December 2026). It used to warm from silver to amber towards the terminal;
   * the amber stops are replaced by the arc's own steel tones, so the blade
   * reads as one machined part. Geometry, taper and curve are unchanged.
   * (Owner to confirm: docs/m10/visual-refinement.md, decision 1.)
   */
  arc: [
    { offset: 0, color: "#eef2f5" },
    { offset: 0.45, color: "#dfe6eb" },
    { offset: 0.72, color: "#c9d2d9" },
    { offset: 0.9, color: "#dde4e9" },
    { offset: 1, color: "#b9c3cb" },
  ],
  /**
   * The terminal: Mugello burgundy (the first authorised logo change), held
   * apart from the identical burgundy ground by a fine machined-silver edge
   * (the second). Same polygon as before.
   */
  terminal: "#490a16",
  terminalEdge: [
    { offset: 0, color: "#f4f8fb" },
    { offset: 0.55, color: "#c6cdd3" },
    { offset: 1, color: "#8f9aa3" },
  ],
  /** Pale line colour for drafting strokes. */
  draft: "#c6d2da",
} as const;
