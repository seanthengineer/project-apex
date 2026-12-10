/**
 * LAB PROTOTYPE (M10 Stage 2): dimensions for an ORIGINAL, UNBRANDED
 * 2026-generation Formula 1 car feasibility model.
 *
 * Baseline: FIA 2026 F1 Regulations, Section C [Technical], Issue 21,
 * 19 October 2026 (WMSC approved 19/10/2026), the latest 2026 issue on the FIA
 * regulations listing on 4 December 2026. File SHA-256
 * 698d14b6c3b340c3a2890096c5ae1e276d90f07f92e3558d625b41ff6dbef2ff.
 *
 * Every number is in millimetres in the FIA Car Coordinate System (C2.1.1:
 * X rearwards, Y to the driver's right, Z up), with X measured from the front
 * axle plane XF = 0 unless stated. Each value is tagged:
 *   [Cx.y] / [App C2 n.m]  taken from the regulation text;
 *   [tyre]                 tyre supplier figure (tyres are not sized in Section C);
 *   [choice]               a modelling choice inside the regulated envelope.
 *
 * The regulations define legal envelopes (reference volumes), not a car. The
 * envelopes below bound the model; the shapes inside them are original design
 * choices and do not reproduce any team's car.
 */

/** Principal planes, as X positions measured from XF = 0. */
export const PLANES = {
  XF: 0,
  /** Wheelbase <= 3400 [C2.3.3]; the model uses the maximum. */
  XR: 3400,
  /** XF must lie between XA = 0 and XA = 150 [C2.3.4]; [choice] XF = XA + 100. */
  XA: -100,
  /** XA to XC between 1830 and 2030 [C2.3.5]; [choice] 1930. */
  XC: 1830,
  /** XC to XPU >= 360 [C2.3.6]; [choice] 400. */
  XPU: 2230,
  /** Final drive axis [C2.2 f]; [choice] on the rear axle plane. */
  XDIF: 3400,
} as const;

/** Half-width limit: no part except tyres and rims beyond 950 from Y = 0 [C2.3.1]. */
export const HALF_WIDTH = 950;

export const WHEELS = {
  /** 18-inch rims: rim diameter 462.5 / 463 [C10.7.3 table]. */
  rimDiameter: 463,
  /** Lip external diameter 496 +/- 0.5, front and rear [C10.7.3 table]. */
  lipDiameter: 496,
  /** Tyre mounting width 315 front, 401.3 rear [C10.7.3 table]. */
  mountWidth: { front: 315, rear: 401.3 },
  /** Overall rim width 334 front, 420.3 rear (reference values) [C10.7.3 table]. */
  overallWidth: { front: 334, rear: 420.3 },
  /**
   * [tyre] 2026 sizes: front 280 wide, rear 375 wide (25 and 30 mm narrower
   * than 2025, FIA June 2024 release); diameters 705 front and 710 rear
   * (Pirelli: 15 and 10 mm smaller than the previous 720).
   */
  front: { diameter: 705, width: 280 },
  rear: { diameter: 710, width: 375 },
  /**
   * [choice] outer rim lips at the 950 mm half-width line (tyres and rims are
   * exempt from it [C2.3.1]; the tyre sidewall wraps the rim).
   */
  frontY: 950 - 334 / 2,
  rearY: 950 - 420.3 / 2,
} as const;

/**
 * Ground plane. [App C2 23.3] centres the front tyre clearance cylinder at
 * Z = 360 at Legality Setup; the model uses a ground at Z = -15 [choice], an
 * illustrative running ride height, with each axle at tyre radius above it.
 */
export const GROUND_Z = -15;
export const AXLE_Z = { front: GROUND_Z + 705 / 2, rear: GROUND_Z + 710 / 2 } as const;

/**
 * Nose top limit [App C2 12.1]: a cylinder of diameter 11,000 mm on the
 * Y-aligned axis [XC = -1000, Z = -4853]. Returns the highest permitted Z of
 * the front bodywork at X (XF frame).
 */
export function noseTopLimit(x: number): number {
  const dx = x - (PLANES.XC - 1000);
  return -4853 + Math.sqrt(5500 ** 2 - dx ** 2);
}

/** Front bodywork envelope (RV-BODY-FRONT) [App C2 12.2, 12.9]. */
export const BODY_FRONT = {
  /** Foremost bodywork plane, XF = -1300; lower bound Z = 125 there. */
  noseX: -1300,
  noseZMin: 125,
  /** Plan half-width polygon at Z = 75: [X, Y] (X in the XF frame). */
  plan: [
    [-1300, 150],
    [PLANES.XC - 1830, 200],
    [PLANES.XC - 1015, 265],
    [PLANES.XC - 400, 400],
  ] as [number, number][],
} as const;

/** Front wing profiles envelope RV-FW-PROFILES [App C2 21, 22]. */
export const FW = {
  /** Y-Z polygon at XF = -1250 [22.1]. */
  section: [
    [0, 60],
    [100, 60],
    [675, 115],
    [675, 275],
    [400, 300],
    [0, 200],
  ] as [number, number][],
  /** Leading-edge trim plane through [-1250, 100] and [-1025, 700] [21.1]. */
  leadingEdgeX: (y: number) => -1250 + Math.max(0, y - 100) * (225 / 600),
  /** Trailing-edge limit: plane through [-750, 0], [-500, 400] and XF = -475 [22.2, 22.4]. */
  trailingEdgeX: (y: number) => Math.min(-475, -750 + y * (250 / 400)),
  span: 675,
  /** Up to three profiles [C3.10.1 b, c]; primary and secondary flaps move [C3.10]. */
  profiles: 3,
  /** Endplate envelope RV-FWEP-BODY: X -1250..-300, Y 575..680, Z 75..375 [23.1]. */
  endplate: { x0: -1250, x1: -300, y0: 575, y1: 680, z0: 75, z1: 375 },
  /** Front tyre clearance: cylinder diameter 925 about [XF 0, Z 360] [23.3]. */
  tyreClearanceRadius: 462.5,
} as const;

/** Rear wing profiles envelope RV-RW-PROFILES [App C2 30]. */
export const RW = {
  /** Cuboid XR 165..630, Y 0..575, Z 725..880 [30.1]. */
  x0: PLANES.XR + 165,
  x1: PLANES.XR + 630,
  span: 575,
  zTop: 880,
  /** Lower trim plane: Z 725 at Y 150 rising to 785 at Y 575 [30.2]. */
  zBottom: (y: number) => 725 + Math.max(0, y - 150) * (60 / 425),
  /** Up to three volumes; the forwardmost is the fixed mainplane [C3.11.1 b, C3.11]. */
  profiles: 3,
  /** RW Flap excludes volumes outboard of Y = 535 [C3.11, Rear Wing Adjuster System a.ii]. */
  flapSpan: 535,
} as const;

/** Rear wing endplate envelope RV-RWEP-BODY [App C2 31]: a Y-Z band, X from XR 150 to 750. */
export const RWEP = {
  section: [
    [345, 250],
    [345, 425],
    [535, 700],
    [535, 880],
    [575, 880],
    [575, 675],
    [375, 375],
    [375, 250],
  ] as [number, number][],
  /** Forward trim [31.3 a]: X runs from XR 375 at Z 250 to XR 160 at Z 700. */
  frontX: (z: number) => PLANES.XR + Math.max(160, 375 - (z - 250) * (215 / 450)),
  /** Rear trim [31.3 b]: X runs from XR 625 at Z 250 to XR 750 at Z 625. */
  rearX: (z: number) => PLANES.XR + Math.min(750, 625 + (z - 250) * (125 / 375)),
} as const;

/** Sidepod envelope RV-SIDEPOD [App C2 16]: plan polygon (XF frame), Z 125..600. */
export const SIDEPOD = {
  plan: [
    [900, 0],
    [900, 275],
    [1200, 715],
    [1300, 715],
    [1300, 0],
  ] as [number, number][],
  z0: 125,
  z1: 600,
} as const;

/** Engine cover RV-EC [App C2 17]: half-width 715 at XF 1300 narrowing to 300 at XR - 50. */
export const ENGINE_COVER = {
  plan: [
    [1300, 715],
    [PLANES.XR - 1500, 715],
    [PLANES.XR - 500, 575],
    [PLANES.XR - 500, 350],
    [PLANES.XR - 50, 300],
  ] as [number, number][],
  /** Top trimmed from Z 600 at XC to Z 350 at XR - 50 outboard [17.4]; spine to Z 970 [18.1]. */
  spineTop: 970,
} as const;

/** Floor body RV-FLOOR-BODY [App C2 4]: XF 350 to XR 300, half-width up to 390. */
export const FLOOR = {
  /** Upper surface section at Y = 0 [4.5]: diffuser rises from Z 75 at XR - 600 to Z 250 at XR + 300. */
  diffuser: [
    [PLANES.XR - 600, 75],
    [PLANES.XR - 350, 175],
    [PLANES.XR + 300, 250],
  ] as [number, number][],
  /** Floor corner RV-FLOOR-CORNER [10.1]: outer edge 750 at XR - 825 stepping in to 420 at XR - 335. */
  corner: [
    [PLANES.XR - 825, 750],
    [PLANES.XR - 825, 625],
    [PLANES.XR - 495, 580],
    [PLANES.XR - 495, 510],
    [PLANES.XR - 335, 420],
  ] as [number, number][],
} as const;

/** Wheel wake control board RV-FLOOR-BOARD [App C2 7]: XF 650..1350, Y 710..890, Z 70..450. */
export const FLOOR_BOARD = {
  plan: [
    [650, 890],
    [825, 890],
    [1350, 750],
    [1350, 710],
    [750, 800],
    [650, 800],
  ] as [number, number][],
  z0: 70,
  z1: 450,
} as const;

/** Tail RV-TAIL [App C2 19]: XDIF -110..760, Z up to 500, half-width up to 145. */
export const TAIL = {
  side: [
    [-110, 0],
    [-110, 500],
    [260, 500],
    [450, 380],
    [760, 380],
    [760, 175],
    [450, 175],
    [10, 0],
  ] as [number, number][],
  halfWidth: 145,
} as const;

/** Active aerodynamics: the two states named in Issue 21. */
export type AeroMode = "corner" | "straight";
