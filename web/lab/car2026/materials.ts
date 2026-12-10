/**
 * LAB PROTOTYPE (M10 Stage 2): materials for the original 2026 car model.
 * Unbranded: graphite-navy satin paint from the APEX palette over exposed
 * carbon. No team livery, sponsor, number or tyre branding. Carbon uses the
 * procedural twill maps from the rendering feasibility lab (no downloaded texture).
 */
import * as THREE from "three";
import { twillMaps, twillTone } from "@/lab/car/carbon";
import type { MatKey } from "./build";

/**
 * "paint" is the approved reference finish (satin graphite-navy shell over
 * exposed carbon), used by the lab pages. "carbon" (the homepage, M10 Stage 2e)
 * lays clearcoated twill carbon over the whole shell: the same geometry and
 * material keys, with a weave tone map and a tow size that resolves at the
 * homepage's close range.
 */
export type Finish = "paint" | "carbon";

export function createMaterials(opts: { finish?: Finish } = {}): Record<MatKey, THREE.Material> {
  if (opts.finish === "carbon") return carbonFinish();
  const { normal, anisotropy } = twillMaps(512, 8);
  for (const t of [normal, anisotropy]) t.repeat.set(16, 16); // one tile per 62.5 mm
  const carbon = new THREE.MeshPhysicalMaterial({
    color: "#111316",
    roughness: 0.38,
    metalness: 0.1,
    clearcoat: 0.7,
    clearcoatRoughness: 0.12,
    envMapIntensity: 0.9,
    normalMap: normal,
    normalScale: new THREE.Vector2(0.45, 0.45),
    anisotropy: 0.7,
    anisotropyMap: anisotropy,
  });
  const matte = carbon.clone();
  matte.color.set("#0d0f11");
  matte.roughness = 0.75;
  matte.clearcoat = 0.08;
  matte.clearcoatRoughness = 0.5;
  matte.envMapIntensity = 0.3;
  return {
    paint: new THREE.MeshPhysicalMaterial({
      color: "#1b2330",
      roughness: 0.42,
      metalness: 0.35,
      clearcoat: 1,
      clearcoatRoughness: 0.08,
      envMapIntensity: 1,
    }),
    carbon,
    matte,
    ...shared(),
  };
}

/** Materials common to both finishes: interior, tyres, rims, driver and lights. */
function shared() {
  return {
    dark: new THREE.MeshStandardMaterial({ color: "#05070a", roughness: 0.9, side: THREE.DoubleSide }),
    rubber: new THREE.MeshPhysicalMaterial({ color: "#161719", roughness: 0.88, sheen: 0.25, sheenColor: "#3a3d42", envMapIntensity: 0.4 }),
    rim: new THREE.MeshStandardMaterial({ color: "#23272c", roughness: 0.35, metalness: 0.8, envMapIntensity: 0.6 }),
    helmet: new THREE.MeshPhysicalMaterial({ color: "#c7d0d8", roughness: 0.3, metalness: 0.2, clearcoat: 1 }),
    visor: new THREE.MeshPhysicalMaterial({ color: "#0a0d12", roughness: 0.05, metalness: 0.6, clearcoat: 1 }),
    light: new THREE.MeshStandardMaterial({ color: "#3a0a0a", emissive: "#c8352f", emissiveIntensity: 0.6 }),
  };
}

/** Tile repeats per metre of loft arc length (the shell's UVs are in metres): 8 tows per tile. */
const CARBON_REPEAT = 12; // 83 mm tile, 10.4 mm tow: a visual scale, coarser than real 3K tow

function carbonFinish(): Record<MatKey, THREE.Material> {
  const { normal, anisotropy } = twillMaps(512, 8);
  const tone = twillTone(512, 8);
  for (const t of [normal, anisotropy, tone]) t.repeat.set(CARBON_REPEAT, CARBON_REPEAT);
  const weave = (color: string, extra: THREE.MeshPhysicalMaterialParameters) =>
    new THREE.MeshPhysicalMaterial({
      color,
      map: tone,
      normalMap: normal,
      anisotropyMap: anisotropy,
      ...extra,
    });
  // Shell: lacquered carbon, a deep clearcoat over the weave.
  const shell = weave("#1b1f26", {
    roughness: 0.3,
    metalness: 0.15,
    clearcoat: 1,
    clearcoatRoughness: 0.05,
    envMapIntensity: 1,
    normalScale: new THREE.Vector2(0.45, 0.45),
    anisotropy: 0.8,
  });
  const carbon = weave("#181b20", {
    roughness: 0.36,
    metalness: 0.12,
    clearcoat: 0.8,
    clearcoatRoughness: 0.1,
    envMapIntensity: 0.9,
    normalScale: new THREE.Vector2(0.5, 0.5),
    anisotropy: 0.75,
  });
  const matte = weave("#15181c", {
    roughness: 0.72,
    metalness: 0.05,
    clearcoat: 0.1,
    clearcoatRoughness: 0.5,
    envMapIntensity: 0.35,
    normalScale: new THREE.Vector2(0.4, 0.4),
    anisotropy: 0.5,
  });
  // M10 visual refinement: the homepage's wheel rims (and the tailpipe, which shares
  // the material) are machined satin silver, a restrained accent on existing parts.
  return { paint: shell, carbon, matte, ...shared(), rim: machinedSilver(CAR_SILVER) };
}

/**
 * Machined satin silver (M10 visual refinement, the APEX metal): Machined Silver
 * #C6C9CF, satin rather than mirror, with a directional (anisotropic) sheen like
 * a turned or brushed finish. Used on the homepage car (halo and wheel rims) and
 * on the landing page's Hungaroring object.
 *
 * @param tune overrides for a setting. A fully metallic surface shows only what
 * it reflects, so in the car's dark burgundy studio it read as dark carbon
 * (wip2 captures); the car therefore uses CAR_SILVER.
 */
export function machinedSilver(tune: Partial<Pick<THREE.MeshPhysicalMaterialParameters, "metalness" | "roughness" | "envMapIntensity">> = {}): THREE.MeshPhysicalMaterial {
  return new THREE.MeshPhysicalMaterial({
    color: "#c6c9cf",
    metalness: 1,
    roughness: 0.3,
    anisotropy: 0.55,
    envMapIntensity: 1,
    ...tune,
  });
}

/**
 * The car's machined silver: a small diffuse share, so the key and rim lights
 * show the metal's own colour, and stronger reflections of the studio's
 * softboxes, so the satin highlights carry along the halo and the rim spokes.
 */
export const CAR_SILVER = { metalness: 0.8, roughness: 0.34, envMapIntensity: 1.8 } as const;

/**
 * Procedural automotive studio for image-based lighting: a dark room with one
 * large overhead softbox, two long side strips and a low rear rim strip.
 * Clearcoats then carry clean highlight lines instead of mirroring a bright
 * room. Values above 1 make the panels HDR. No HDR file is downloaded.
 *
 * @param opts.room the room's (and floor's) colour. The lab keeps the approved
 * near-black; the homepage (M10 visual refinement) uses a deep burgundy, so the
 * car's reflections belong to the burgundy environment it stands in.
 */
export function studioEnvironment(opts: { room?: string; floor?: string } = {}): THREE.Scene {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(opts.room ?? "#07090c");
  const panel = (w: number, h: number, intensity: number, tint = "#ffffff") => {
    const m = new THREE.MeshBasicMaterial({ color: new THREE.Color(tint).multiplyScalar(intensity), side: THREE.DoubleSide });
    return new THREE.Mesh(new THREE.PlaneGeometry(w, h), m);
  };
  const top = panel(7, 2.2, 3.2);
  top.rotation.x = Math.PI / 2;
  top.position.set(0, 5, 0);
  scene.add(top);
  for (const s of [1, -1]) {
    const strip = panel(9, 0.5, 2.4, "#e6f0ff");
    strip.position.set(0, 1.6, s * 5);
    scene.add(strip);
    const low = panel(9, 0.18, 1.2);
    low.position.set(0, 0.35, s * 5);
    scene.add(low);
  }
  const rim = panel(0.4, 3, 1.6, "#ffe9d2");
  rim.rotation.y = Math.PI / 2;
  rim.position.set(6, 1.4, 0);
  scene.add(rim);
  const front = panel(0.6, 2, 1.1);
  front.rotation.y = Math.PI / 2;
  front.position.set(-6, 1.8, 1.5);
  scene.add(front);
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(30, 30), new THREE.MeshBasicMaterial({ color: opts.floor ?? "#16191d" }));
  floor.rotation.x = -Math.PI / 2;
  floor.position.y = -0.02;
  scene.add(floor);
  return scene;
}
