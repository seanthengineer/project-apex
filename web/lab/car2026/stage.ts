/**
 * LAB PROTOTYPE (M10 Stage 2): the approved studio for the 2026 car.
 *
 * Camera views, lights, ground shadow and tone mapping as approved by the
 * owner on 4 December 2026 (/lab/car-2026). Shared so that the
 * engineering-to-carbon transition (/lab/car-transition) ends on exactly the
 * approved frame instead of a copy that could drift. Scene units are metres.
 */
export type Vec = [number, number, number];

export type ViewSpec = { pos: Vec; target: Vec; fov: number; up?: Vec };

export const VIEWS: Record<string, ViewSpec> = {
  "three-quarter": { pos: [-3.3, 1.75, 4.9], target: [1.3, 0.3, 0], fov: 28 },
  side: { pos: [1.43, 0.42, 13.4], target: [1.43, 0.42, 0], fov: 15 },
  top: { pos: [1.43, 13.4, 0.0001], target: [1.43, 0, 0], fov: 15, up: [0, 0, -1] },
  front: { pos: [-13.5, 0.62, 0], target: [1.43, 0.48, 0], fov: 10 },
  "rear-three-quarter": { pos: [6.9, 1.6, -3.9], target: [1.6, 0.4, 0], fov: 28 },
};

/** The approved hero frame. */
export const HERO_VIEW = VIEWS["three-quarter"];

/** Turntable pivot (scene X of the car's visual centre). */
export const CENTRE_X = 1.43;

export const TONE_EXPOSURE = 1.05;

export const LIGHTS = {
  key: { position: [-1.2, 8, 1.8] as Vec, intensity: 1.6 },
  fill: { position: [5, 2.5, -4] as Vec, intensity: 0.9, color: "#cfe6ff" },
  front: { position: [1.4, 1, 6] as Vec, intensity: 0.35 },
} as const;

export const SHADOW_OPACITY = 0.42;
