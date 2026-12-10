/**
 * LAB PROTOTYPE (M10 Stage 2): procedural 2x2 twill carbon textures, generated
 * in the browser (no downloaded or licensed texture). Two maps:
 *
 *  - normal map: each tow is a shallow cylinder across its width, dipping at
 *    the ends of its float, with fine fibre streaks along its length;
 *  - anisotropy map (three.js convention): RG = anisotropy direction in
 *    tangent space mapped from [-1, 1] to [0, 1], B = strength. Warp tows run
 *    along V, weft tows along U, which is what makes woven carbon flash
 *    differently as the light moves.
 */
import * as THREE from "three";

/** Deterministic hash in [0, 1). */
function hash(n: number): number {
  const s = Math.sin(n * 127.1 + 311.7) * 43758.5453;
  return s - Math.floor(s);
}

export type CarbonMaps = { normal: THREE.DataTexture; anisotropy: THREE.DataTexture };

/**
 * @param size texture size in pixels (power of two)
 * @param cells tows per tile side (a multiple of 4 keeps the twill seamless)
 */
export function twillMaps(size = 512, cells = 8): CarbonMaps {
  const normal = new Uint8Array(size * size * 4);
  const aniso = new Uint8Array(size * size * 4);
  const cell = size / cells;
  const strands = 22; // fibre streaks per tow
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const cx = Math.floor(x / cell);
      const cy = Math.floor(y / cell);
      const fx = (x % cell) / cell;
      const fy = (y % cell) / cell;
      // 2x2 twill: the warp floats over two weft tows, stepping by one each row.
      const warp = (((cx - cy) % 4) + 4) % 4 < 2;
      // Position across and along the tow, and along its two-cell float.
      const across = warp ? fx : fy;
      const along = warp ? fy : fx;
      const floatPhase = warp
        ? ((((cy - cx) % 4) + 4) % 4 === 2 ? 0 : 1) * 0.5 + along * 0.5
        : ((((cx - cy) % 4) + 4) % 4 === 0 ? 0 : 1) * 0.5 + along * 0.5;
      const bulge = -Math.cos(Math.PI * across) * 0.55; // slope across the tow
      const dip = -Math.cos(Math.PI * floatPhase) * 0.22; // slope along the float
      const strand = Math.floor(across * strands) + (warp ? cx : cy) * 97 + (warp ? 0 : 50_000);
      const streak = (hash(strand) - 0.5) * 0.18;
      let nx = warp ? bulge + streak : dip;
      let ny = warp ? dip : bulge + streak;
      const len = Math.hypot(nx, ny, 1);
      nx /= len;
      ny /= len;
      const nz = 1 / len;
      const i = (y * size + x) * 4;
      normal[i] = Math.round((nx * 0.5 + 0.5) * 255);
      normal[i + 1] = Math.round((ny * 0.5 + 0.5) * 255);
      normal[i + 2] = Math.round((nz * 0.5 + 0.5) * 255);
      normal[i + 3] = 255;
      // Fibres run along the tow: warp along V (0, 1), weft along U (1, 0).
      aniso[i] = warp ? 128 : 255;
      aniso[i + 1] = warp ? 255 : 128;
      aniso[i + 2] = Math.round(255 * (0.75 + 0.25 * Math.sin(Math.PI * across)));
      aniso[i + 3] = 255;
    }
  }
  const make = (data: Uint8Array) => {
    const t = new THREE.DataTexture(data, size, size, THREE.RGBAFormat);
    t.wrapS = THREE.RepeatWrapping;
    t.wrapT = THREE.RepeatWrapping;
    t.generateMipmaps = true;
    t.minFilter = THREE.LinearMipmapLinearFilter;
    t.magFilter = THREE.LinearFilter;
    t.colorSpace = THREE.NoColorSpace;
    t.needsUpdate = true;
    return t;
  };
  return { normal: make(normal), anisotropy: make(aniso) };
}

/**
 * Weave tone (albedo multiplier, sRGB grey) for the same 2x2 twill and tile
 * layout as twillMaps: warp tows brighter than weft, each tow darkening towards
 * its edges where it dives under its neighbour, with faint strand streaks. Under
 * diffuse light this is what lets the weave read at a distance, where the
 * normal-map relief falls below a pixel and the anisotropic flash only shows in
 * the highlights.
 */
export function twillTone(size = 512, cells = 8): THREE.DataTexture {
  const data = new Uint8Array(size * size * 4);
  const cell = size / cells;
  const strands = 22;
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const cx = Math.floor(x / cell);
      const cy = Math.floor(y / cell);
      const fx = (x % cell) / cell;
      const fy = (y % cell) / cell;
      const warp = (((cx - cy) % 4) + 4) % 4 < 2;
      const across = warp ? fx : fy;
      const strand = Math.floor(across * strands) + (warp ? cx : cy) * 97 + (warp ? 0 : 50_000);
      const edge = 0.76 + 0.24 * Math.pow(Math.sin(Math.PI * across), 0.6);
      const b = Math.min(1, (warp ? 1 : 0.66) * edge + (hash(strand) - 0.5) * 0.08);
      const v = Math.round(255 * Math.max(0, b));
      const i = (y * size + x) * 4;
      data[i] = v;
      data[i + 1] = v;
      data[i + 2] = v;
      data[i + 3] = 255;
    }
  }
  const t = new THREE.DataTexture(data, size, size, THREE.RGBAFormat);
  t.wrapS = THREE.RepeatWrapping;
  t.wrapT = THREE.RepeatWrapping;
  t.generateMipmaps = true;
  t.minFilter = THREE.LinearMipmapLinearFilter;
  t.magFilter = THREE.LinearFilter;
  t.colorSpace = THREE.SRGBColorSpace;
  t.needsUpdate = true;
  return t;
}
