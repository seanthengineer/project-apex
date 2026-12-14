/**
 * Identity resolution and pair styling for Trackside.
 *
 * The colour maths mirrors `src/apex/corners/style.py` (OKLab, delta E x 100, Machado et al.
 * 2009 colour-vision-deficiency matrices at severity 1) so the browser and the research
 * figures separate a pair of drivers by the same rule.
 *
 * Official colours are never altered here. Contrast is fixed by surfaces, outlines and halos
 * in the UI, never by changing a team colour.
 */
import { constructorFor } from "./constructors";
import type { ConstructorIdentity } from "./constructors";
import { preparedConstructorFor, type PreparedConstructor } from "./prepared";

export { constructorFor };
export type { ConstructorIdentity, Logo } from "./constructors";

export type Role = "A" | "B";

/** Structural driver record: the generated contract driver type is compatible with it. */
export type DriverRecord = {
  driver_id: string;
  car_number: string;
  code: string;
  name: string;
  team: string;
};

export type DriverIdentity = {
  driverId: string;
  code: string;
  name: string;
  carNumber: string;
  /** Official F1 number artwork has no usable licence: numbers are typographic. */
  numberArtwork: null;
  team: string;
  constructor: ConstructorIdentity | null;
  artwork: PreparedConstructor | null;
  identityColour: string;
  timingColour: string;
};

export type RoleStyle = {
  colour: string;
  dash: "solid" | "dashed";
  marker: "circle" | "square";
  /** Draw an outline or halo around the mark (pair fallback, or colour too dark for the well). */
  outline: boolean;
};

export type ResolveOptions = {
  /** Session id (M09 form, e.g. `2026_Azerbaijan_Grand_Prix`) for colours that changed mid-season. */
  sessionId?: string;
};

/** Deep burgundy-black the workstation draws behind traces. */
export const INSTRUMENT_WELL = "#202124";
/** Mugello burgundy, the dominant surface. */
export const GROUND = "#0D0D0D";
/** Porcelain, the neutral fallback for an unknown team. */
export const PORCELAIN = "#F5F1EB";

/** OKLab delta E x 100 below which full-colour readers cannot separate a pair. */
export const MIN_DE_NORMAL = 15;
/** OKLab delta E x 100 under each colour-vision-deficiency simulation. */
export const MIN_DE_CVD = 8;
/** WCAG 2.x minimum for graphical objects. */
export const MIN_CONTRAST = 3;

// ---------------------------------------------------------------- colour maths
type Vec3 = [number, number, number];
type Mat3 = [Vec3, Vec3, Vec3];

const CVD: Record<"protan" | "deutan" | "tritan", Mat3> = {
  protan: [
    [0.152286, 1.052583, -0.204868],
    [0.114503, 0.786281, 0.099216],
    [-0.003882, -0.048116, 1.051998],
  ],
  deutan: [
    [0.367322, 0.860646, -0.227968],
    [0.280085, 0.672501, 0.047413],
    [-0.01182, 0.04294, 0.968881],
  ],
  tritan: [
    [1.255528, -0.076749, -0.178779],
    [-0.078411, 0.930809, 0.147602],
    [0.004733, 0.691367, 0.3039],
  ],
};

export type Cvd = keyof typeof CVD;

function hexToRgb(hex: string): Vec3 {
  const h = hex.replace(/^#/, "");
  if (!/^[0-9a-fA-F]{6}$/.test(h)) throw new Error(`expected #rrggbb, got ${hex}`);
  return [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16) / 255) as Vec3;
}

function toLinear(c: number): number {
  return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
}

function mul(m: Mat3, v: Vec3): Vec3 {
  return [
    m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2],
    m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2],
    m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2],
  ];
}

const M1: Mat3 = [
  [0.4122214708, 0.5363325363, 0.0514459929],
  [0.2119034982, 0.6806995451, 0.1073969566],
  [0.0883024619, 0.2817188376, 0.6299787005],
];
const M2: Mat3 = [
  [0.2104542553, 0.793617785, -0.0040720468],
  [1.9779984951, -2.428592205, 0.4505937099],
  [0.0259040371, 0.7827717662, -0.808675766],
];

function linToOklab(lin: Vec3): Vec3 {
  const lms = mul(M1, lin).map(Math.cbrt) as Vec3;
  return mul(M2, lms);
}

function linearRgb(hex: string): Vec3 {
  return hexToRgb(hex).map(toLinear) as Vec3;
}

function clip01(v: Vec3): Vec3 {
  return v.map((x) => Math.min(1, Math.max(0, x))) as Vec3;
}

/** Relative luminance (WCAG 2.x). */
export function relativeLuminance(hex: string): number {
  const [r, g, b] = linearRgb(hex);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/** WCAG contrast ratio between two colours, 1 to 21, order independent. */
export function contrast(fg: string, bg: string): number {
  const a = relativeLuminance(fg);
  const b = relativeLuminance(bg);
  const hi = Math.max(a, b);
  const lo = Math.min(a, b);
  return (hi + 0.05) / (lo + 0.05);
}

/** OKLab distance x 100, optionally after simulating a colour-vision deficiency. */
export function deltaE(a: string, b: string, cvd?: Cvd): number {
  let la = linearRgb(a);
  let lb = linearRgb(b);
  if (cvd) {
    la = clip01(mul(CVD[cvd], la));
    lb = clip01(mul(CVD[cvd], lb));
  }
  const oa = linToOklab(la);
  const ob = linToOklab(lb);
  return 100 * Math.hypot(oa[0] - ob[0], oa[1] - ob[1], oa[2] - ob[2]);
}

/** Smallest delta E x 100 over the protan, deutan and tritan simulations. */
export function minCvdDeltaE(a: string, b: string): number {
  return Math.min(deltaE(a, b, "protan"), deltaE(a, b, "deutan"), deltaE(a, b, "tritan"));
}

/** True when a colour needs an outline or halo to reach 3:1 on the instrument well. */
export function needsHalo(colour: string, well: string = INSTRUMENT_WELL): boolean {
  return contrast(colour, well) < MIN_CONTRAST;
}

// ---------------------------------------------------------------- identity
export function resolveIdentity(
  season: number,
  driver: DriverRecord,
  options: ResolveOptions = {},
): DriverIdentity {
  const team = constructorFor(season, driver.team, options.sessionId);
  return {
    driverId: driver.driver_id,
    code: driver.code,
    name: driver.name,
    carNumber: driver.car_number,
    numberArtwork: null,
    team: driver.team,
    constructor: team,
    artwork: preparedConstructorFor(season, driver.team),
    identityColour: team?.identityColour ?? PORCELAIN,
    timingColour: team?.timingColour ?? PORCELAIN,
  };
}

/**
 * Role styles for a comparison pair. Role A is a solid line with a circle marker. Role B is
 * a square marker, and is also dashed and outlined when the pair cannot be told apart by
 * colour: same constructor, delta E x 100 below MIN_DE_NORMAL, or below MIN_DE_CVD under any
 * colour-vision-deficiency simulation. Colours are the official timing colours, unaltered.
 * A colour that would not reach 3:1 on the instrument well is flagged for an outline.
 */
export function pairStyles(a: DriverIdentity, b: DriverIdentity): Record<Role, RoleStyle> {
  const sameConstructor = a.constructor !== null && a.constructor?.id === b.constructor?.id;
  const tooClose =
    sameConstructor ||
    deltaE(a.timingColour, b.timingColour) < MIN_DE_NORMAL ||
    minCvdDeltaE(a.timingColour, b.timingColour) < MIN_DE_CVD;
  return {
    A: {
      colour: a.timingColour,
      dash: "solid",
      marker: "circle",
      outline: needsHalo(a.timingColour),
    },
    B: {
      colour: b.timingColour,
      dash: tooClose ? "dashed" : "solid",
      marker: "square",
      outline: tooClose || needsHalo(b.timingColour),
    },
  };
}
