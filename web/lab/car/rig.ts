/**
 * LAB PROTOTYPE (M10 Stage 2): the mutable three.js side of the rendering
 * test, kept out of React so components only hold a stable instance.
 * Owns the clipping planes, materials and the sweep light, and applies the
 * reveal as a pure function of time (seekable, capturable).
 */
import * as THREE from "three";
import { RESOLUTIONS, wingGeometry } from "./aerofoil";
import { twillMaps } from "./carbon";

export const DURATION = 2.8; // seconds
const REACH = 0.95; // half-width of the reveal travel, scene units

const clamp01 = (x: number) => Math.min(1, Math.max(0, x));
const inOut = (x: number) => (x < 0.5 ? 4 * x * x * x : 1 - (-2 * x + 2) ** 3 / 2);
const lerp = (a: number, b: number, t: number) => a + (b - a) * t;

/** Reveal beats: drafting lines 0 to 0.75 s, carbon 0.55 to 1.7 s, light sweep 1.55 to 2.65 s. */
export function stateAt(t: number) {
  return {
    draftX: lerp(-REACH, REACH, inOut(clamp01(t / 0.75))),
    skinX: lerp(-REACH, REACH, inOut(clamp01((t - 0.55) / 1.15))),
    sweep: clamp01((t - 1.55) / 1.1),
  };
}

/** Build the wing at a density and time the build (milliseconds). */
export function timedWing(level: number): { geometry: THREE.BufferGeometry; buildMs: number } {
  const t0 = performance.now();
  const geometry = wingGeometry(RESOLUTIONS[level]);
  return { geometry, buildMs: performance.now() - t0 };
}

export class RevealRig {
  // A plane keeps points where dot(normal, p) + constant >= 0.
  readonly draftReveal = new THREE.Plane(new THREE.Vector3(-1, 0, 0), -REACH); // x <= draftX
  readonly skinHide = new THREE.Plane(new THREE.Vector3(1, 0, 0), REACH); // x >= skinX
  readonly skinReveal = new THREE.Plane(new THREE.Vector3(-1, 0, 0), -REACH); // x <= skinX
  readonly wingMaterial: THREE.MeshPhysicalMaterial;
  readonly plateMaterial: THREE.MeshPhysicalMaterial;
  readonly lineMaterial: THREE.LineBasicMaterial;
  private sweep: THREE.DirectionalLight | null = null;
  private group: THREE.Group | null = null;

  constructor() {
    const maps = twillMaps(512, 8);
    const carbon = (repeat: [number, number]) => {
      const normal = maps.normal.clone();
      const anisotropy = maps.anisotropy.clone();
      normal.repeat.set(...repeat);
      anisotropy.repeat.set(...repeat);
      return new THREE.MeshPhysicalMaterial({
        color: 0x17191c,
        metalness: 0.25,
        roughness: 0.4,
        clearcoat: 1,
        clearcoatRoughness: 0.06,
        normalMap: normal,
        normalScale: new THREE.Vector2(0.5, 0.5),
        anisotropy: 0.8,
        anisotropyMap: anisotropy,
        clippingPlanes: [this.skinReveal],
      });
    };
    this.wingMaterial = carbon([7, 26]);
    this.plateMaterial = carbon([5, 2.5]);
    // Union clipping: a line shows only where it is inside both planes.
    this.lineMaterial = new THREE.LineBasicMaterial({
      color: 0xa7b6c2,
      transparent: true,
      opacity: 0.8,
      clippingPlanes: [this.draftReveal, this.skinHide],
    });
  }

  attachSweep = (light: THREE.DirectionalLight | null) => {
    this.sweep = light;
  };

  attachGroup = (group: THREE.Group | null) => {
    this.group = group;
  };

  apply(t: number, yaw: number) {
    const s = stateAt(t);
    this.draftReveal.constant = s.draftX;
    this.skinHide.constant = -s.skinX;
    this.skinReveal.constant = s.skinX;
    if (this.sweep) {
      this.sweep.position.set(lerp(-3.2, 3.2, s.sweep), 1.6, 1.2);
      this.sweep.intensity = 5 * Math.sin(Math.PI * s.sweep);
    }
    if (this.group) this.group.rotation.y = yaw;
  }
}
