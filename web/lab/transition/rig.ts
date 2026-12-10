/**
 * The three.js rig for the engineering-to-carbon transition (M10 Stage 2),
 * shared by the lab prototype (/lab/car-transition) and the homepage.
 *
 * Two halves, so the expensive geometry work can run in a Web Worker:
 * - computeRigData() is pure data (no materials, no DOM): the approved car,
 *   its exploded pieces, the section drawing, the reference volumes and, when
 *   branding is on, the sidepod wordmark decal. Everything in it survives a
 *   structured clone.
 * - assembleRig(data) builds the scene graph on the main thread and returns
 *   one apply(t) that sets every object from a Script: pure functions of one
 *   clock, so playback, scrubbing and reduced-motion stills share a code path.
 *
 * The car is the approved model (buildCar("corner")) with the approved
 * materials (createMaterials) and studio (../car2026/stage). The transition
 * adds layers in front of it (reference volumes, section drawing, a primer
 * layer) and removes them by the end: under the lab script, at t = DURATION
 * every added layer is hidden, the lights and environment are at their
 * approved values and the camera is on the approved hero frame.
 *
 * Branding is a separate, reversible layer: a decal mesh projected onto the
 * near sidepod's own surface. It never changes the car's geometry; with
 * branding off (the lab) it does not exist.
 */
import * as THREE from "three";
import { DecalGeometry } from "three/examples/jsm/geometries/DecalGeometry.js";
import { buildCar, envelopeLines, type Check, type MatKey } from "@/lab/car2026/build";
import { CAR_SILVER, createMaterials, machinedSilver, type Finish } from "@/lab/car2026/materials";
import { GROUND_Z, HALF_WIDTH, PLANES } from "@/lab/car2026/spec";
import { CENTRE_X, HERO_VIEW, LIGHTS, SHADOW_OPACITY, type Vec } from "@/lab/car2026/stage";
import { drawnCount, GROUPS, piecesFromParts, SECTION_PITCH, sortSegments, type Piece } from "./drawing";
import {
  cameraAt,
  cameraKeys,
  channelsAt,
  DOCK_START,
  dockEnd,
  DURATION,
  explodeAt,
  orbitPosition,
  type Channels,
} from "./timeline";

const G = GROUND_Z / 1000;
const BLUEPRINT = "#7fdbe6";
const SECTION = "#c6dbe5";
/**
 * The homepage's construction lines (M10 visual refinement): Machined Silver and
 * a paler silver, in place of the lab's cyan, so the build draws in the site's
 * own palette. The lab keeps BLUEPRINT and SECTION.
 */
const HOME_BLUEPRINT = "#c6c9cf";
const HOME_SECTION = "#e4e6ea";

/* ------------------------------------------------------------------ data --- */

type Typed = Float32Array | Uint32Array | Uint16Array | Int32Array | Int16Array | Uint8Array | Int8Array;

/** A BufferGeometry as plain arrays (structured-clone safe). Shared arrays stay shared. */
export type GeoData = {
  attributes: Record<string, { array: Typed; itemSize: number; normalized: boolean }>;
  index: Typed | null;
  groups: { start: number; count: number; materialIndex?: number }[];
};

export type PieceData = Omit<Piece, "geometry" | "offset"> & { geometry: GeoData; offset: Vec };

export type BuiltSummary = {
  checks: Check[];
  buildMs: number;
  triangles: number;
  dims: { lengthMm: number; widthMm: number; heightMm: number; wheelbaseMm: number };
};

/** The sidepod wordmark: geometry on the host piece's surface, and where it sits. */
export type DecalData = {
  /** Index of the host piece in `pieces`. */
  host: number;
  geometry: GeoData;
  /** Centre on the surface and outward surface normal (scene metres, assembled car). */
  point: Vec;
  normal: Vec;
  /** Projected size, metres. */
  width: number;
  height: number;
};

export type RigData = {
  built: BuiltSummary;
  pieces: PieceData[];
  envelope: { lines: Float32Array; minX: Float32Array };
  drawingMs: number;
  decal: DecalData | null;
};

export type RigOptions = { branding?: boolean };

/** Wordmark proportions: the approved mark's view box, 500 x 108 units. */
export const DECAL_ASPECT = 500 / 108;
/** Wordmark width on the sidepod, metres, and its centre in the car's frame. */
const DECAL_WIDTH = 0.6;
const DECAL_AT = { x: 1.98, y: 0.355 };

function toGeoData(g: THREE.BufferGeometry): GeoData {
  const attributes: GeoData["attributes"] = {};
  for (const [name, a] of Object.entries(g.attributes)) {
    const attr = a as THREE.BufferAttribute;
    attributes[name] = { array: attr.array as Typed, itemSize: attr.itemSize, normalized: attr.normalized };
  }
  const index = g.getIndex();
  return {
    attributes,
    index: index ? (index.array as Typed) : null,
    groups: g.groups.map(({ start, count, materialIndex }) => ({ start, count, materialIndex })),
  };
}

function fromGeoData(d: GeoData, cache: Map<Typed, THREE.BufferAttribute>): THREE.BufferGeometry {
  const g = new THREE.BufferGeometry();
  const attr = (array: Typed, itemSize: number, normalized: boolean) => {
    let a = cache.get(array);
    if (!a) {
      a = new THREE.BufferAttribute(array, itemSize, normalized);
      cache.set(array, a);
    }
    return a;
  };
  for (const [name, a] of Object.entries(d.attributes)) g.setAttribute(name, attr(a.array, a.itemSize, a.normalized));
  if (d.index) g.setIndex(attr(d.index, 1, false));
  for (const gr of d.groups) g.addGroup(gr.start, gr.count, gr.materialIndex);
  g.computeBoundingBox();
  return g;
}

/** Every distinct ArrayBuffer in the data, for a zero-copy postMessage. */
export function transferables(data: RigData): ArrayBuffer[] {
  const set = new Set<ArrayBuffer>();
  const add = (a: Typed | null) => {
    if (a && a.buffer instanceof ArrayBuffer) set.add(a.buffer);
  };
  const geo = (g: GeoData) => {
    Object.values(g.attributes).forEach((a) => add(a.array));
    add(g.index);
  };
  for (const p of data.pieces) {
    geo(p.geometry);
    add(p.lines);
    add(p.lineMinX);
  }
  add(data.envelope.lines);
  add(data.envelope.minX);
  if (data.decal) geo(data.decal.geometry);
  return [...set];
}

/**
 * The wordmark on the near (+Z, camera-side) sidepod. A ray from outside the
 * car finds the surface; the projector's X axis follows the car's length
 * (nose to tail reads left to right from this side) and its Y axis is up,
 * both made tangent to the surface. DecalGeometry then clips the sidepod's own
 * triangles to the projector box, so the mark lies on the real surface.
 */
function sidepodDecal(pieces: Piece[]): DecalData | null {
  const host = pieces.findIndex((p) => {
    if (!/sidepod$/.test(p.source)) return false;
    const b = p.geometry.boundingBox!;
    return (b.min.z + b.max.z) / 2 > 0;
  });
  if (host < 0) return null;
  const mesh = new THREE.Mesh(pieces[host].geometry, new THREE.MeshBasicMaterial({ side: THREE.DoubleSide }));
  mesh.updateMatrixWorld();
  const box = pieces[host].geometry.boundingBox!;
  const ray = new THREE.Raycaster(
    new THREE.Vector3(DECAL_AT.x, DECAL_AT.y, box.max.z + 1),
    new THREE.Vector3(0, 0, -1),
  );
  const hit = ray.intersectObject(mesh, false)[0];
  if (!hit || !hit.face) return null;
  const point = hit.point.clone();
  const normal = hit.face.normal.clone().transformDirection(mesh.matrixWorld);
  if (normal.z < 0) normal.negate();
  const xAxis = new THREE.Vector3(1, 0, 0).projectOnPlane(normal).normalize();
  const yAxis = new THREE.Vector3().crossVectors(normal, xAxis).normalize();
  const basis = new THREE.Matrix4().makeBasis(xAxis, yAxis, normal);
  const orientation = new THREE.Euler().setFromRotationMatrix(basis);
  const width = DECAL_WIDTH;
  const height = width / DECAL_ASPECT;
  const geometry = new DecalGeometry(mesh, point, orientation, new THREE.Vector3(width, height, 0.3));
  mesh.material.dispose();
  return {
    host,
    geometry: toGeoData(geometry),
    point: [point.x, point.y, point.z],
    normal: [normal.x, normal.y, normal.z],
    width,
    height,
  };
}

/** Pure data, no materials or DOM: safe to run in a Web Worker. */
export function computeRigData(opts: RigOptions = {}): RigData {
  const built = buildCar("corner");
  const t0 = performance.now();
  const pieces = piecesFromParts(built.parts);
  const drawingMs = performance.now() - t0;
  const decal = opts.branding ? sidepodDecal(pieces) : null;
  return {
    built: { checks: built.checks, buildMs: built.buildMs, triangles: built.triangles, dims: built.dims },
    pieces: pieces.map(({ geometry, offset, ...rest }) => ({
      ...rest,
      geometry: toGeoData(geometry),
      offset: [offset.x, offset.y, offset.z],
    })),
    envelope: sortSegments(envelopeLines()),
    drawingMs,
    decal,
  };
}

/* ---------------------------------------------------------------- script --- */

export type Pose = {
  pos: Vec;
  target: Vec;
  fov: number;
  /**
   * Vertical shift of the principal point as a fraction of the frame height
   * (positive moves the subject down). Used to centre the subject in the band
   * the page leaves free between the title and the cards.
   */
  shiftY?: number;
};

/** What a sequence does: every channel, the camera and the assembly as pure functions of one clock. */
export type Script = {
  duration: number;
  channels: (t: number) => Channels;
  camera: (t: number, aspect: number) => Pose;
  explode: (t: number, group: number, groups: number) => number;
};

const LAB_KEYS = cameraKeys(HERO_VIEW);

/** The 12 s lab sequence, ending exactly on the approved hero frame. */
export const LAB_SCRIPT: Script = {
  duration: DURATION,
  channels: channelsAt,
  camera: (t) => {
    const o = cameraAt(LAB_KEYS, t);
    const end = t >= LAB_KEYS[LAB_KEYS.length - 1].t;
    return {
      pos: end ? HERO_VIEW.pos : orbitPosition(o),
      target: end ? HERO_VIEW.target : [o.tx, o.ty, o.tz],
      fov: o.fov,
    };
  },
  explode: explodeAt,
};

/* ------------------------------------------------------------------- rig --- */

export type Anchor = { id: string; text: string; at: THREE.Vector3 };

export type Snapshot = {
  t: number;
  chapter: number;
  camera: { pos: number[]; target: number[]; fov: number };
  maxExplode: number;
  docked: number;
  visible: {
    carbon: number;
    primer: number;
    drawing: number;
    envelope: boolean;
    grid: boolean;
    scanPlane: boolean;
  };
  envelopeDrawn: number;
  light: number;
  envIntensity: number;
  envRotation: number;
  shadowOpacity: number;
};

/**
 * Ambient adjustments on top of a script's final frame (homepage only): a slow
 * key-light drift and a faint fill tint answering the hovered destination.
 * All zero by default, which leaves the approved studio untouched.
 */
export type Mood = {
  /** Key light azimuth offset about the car, radians. */
  keyAz: number;
  /** Extra environment rotation, radians. */
  envOffset: number;
  /** Fill light tint and how much of it (0 to 1). */
  tint: THREE.Color;
  tintAmount: number;
};

export type Rig = {
  root: THREE.Group;
  built: BuiltSummary;
  pieces: Piece[];
  anchors: Anchor[];
  /** Time at which each check's components have all docked (lab script). */
  checkDockTimes: Record<string, number>;
  stats: { pieces: number; sections: number; segments: number; envelopeSegments: number; drawingMs: number };
  decal: (DecalData & { mesh: THREE.Mesh; material: THREE.MeshStandardMaterial; artwork: boolean }) | null;
  mood: Mood;
  /** Give the decal its artwork (the approved mark, drawn to a canvas). */
  setDecalImage: (source: HTMLCanvasElement | ImageBitmap) => void;
  apply: (t: number, camera: THREE.PerspectiveCamera, scene: THREE.Scene, script?: Script) => Snapshot;
  dispose: () => void;
};

function lineMaterial(color: string, opacity: number, depthTest = true) {
  return new THREE.LineBasicMaterial({ color, transparent: true, opacity, depthTest, depthWrite: false });
}

function segmentsGeometry(points: number[]): THREE.BufferGeometry {
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute(points, 3));
  return g;
}

/** Blueprint ground: a 0.5 m grid, and the reference lines (axle planes, centreline) brighter. */
function blueprintGrid() {
  const minor: number[] = [];
  const y = G - 0.002;
  for (let x = -2.5; x <= 5.5001; x += 0.5) minor.push(x, y, -2.2, x, y, 2.2);
  for (let z = -2; z <= 2.0001; z += 0.5) minor.push(-2.5, y, z, 5.5, y, z);
  const ref: number[] = [];
  for (const X of [PLANES.XF, PLANES.XR]) ref.push(X / 1000, y, -1.4, X / 1000, y, 1.4);
  ref.push(-1.9, y, 0, 4.9, y, 0);
  // Dimension lines: wheelbase on the near side, half-width ahead of the nose.
  const zw = 1.3;
  ref.push(0, y, zw, PLANES.XR / 1000, y, zw);
  for (const X of [0, PLANES.XR / 1000]) ref.push(X, y, zw - 0.06, X, y, zw + 0.06);
  const xh = -1.6;
  ref.push(xh, y, 0, xh, y, HALF_WIDTH / 1000);
  for (const Z of [0, HALF_WIDTH / 1000]) ref.push(xh - 0.06, y, Z, xh + 0.06, y, Z);
  return { minor: segmentsGeometry(minor), ref: segmentsGeometry(ref) };
}

function primerMaterial(planes: THREE.Plane[]) {
  // Engineering primer: a neutral, slightly cool mid grey with a satin finish.
  return new THREE.MeshStandardMaterial({
    color: "#8b959d",
    roughness: 0.55,
    metalness: 0.05,
    envMapIntensity: 0.7,
    clippingPlanes: planes,
    shadowSide: THREE.FrontSide,
  });
}

/** The lab rig: computed and assembled on the main thread, no branding. */
export function createRig(): Rig {
  return assembleRig(computeRigData());
}

/**
 * Options for the homepage (M10 visual refinement); the lab passes none and is unchanged.
 * @param opts.finish the car surface; the lab keeps the approved "paint" reference finish.
 *   The homepage's "carbon" finish also draws its construction lines in silver and gives
 *   the halo and the wheel rims a machined silver finish (materials.ts, machinedSilver).
 * @param opts.driver false leaves out the driver's helmet and visor: the cockpit, the halo
 *   and every other part are unchanged.
 * @param opts.rimLight intensity of a rim light from behind and above the car, which draws
 *   a bright edge along its upper surfaces against the dark ground (0 or absent: none).
 */
export function assembleRig(
  data: RigData,
  opts: { finish?: Finish; driver?: boolean; rimLight?: number } = {},
): Rig {
  const cache = new Map<Typed, THREE.BufferAttribute>();
  const home = opts.finish === "carbon";
  const bp = home ? HOME_BLUEPRINT : BLUEPRINT;
  const shown = opts.driver === false ? data.pieces.filter((p) => !/^(helmet|visor)$/.test(p.source)) : data.pieces;
  const pieces: Piece[] = shown.map((p) => ({
    ...p,
    geometry: fromGeoData(p.geometry, cache),
    offset: new THREE.Vector3(...p.offset),
  }));
  const nGroups = GROUPS.length;
  const env = data.envelope;

  const root = new THREE.Group();
  root.name = "transition";

  // Clipping planes (world space). Drawing keeps x >= s1; primer keeps s2 <= x <= s1; carbon keeps x <= s2.
  const keepAhead1 = new THREE.Plane(new THREE.Vector3(1, 0, 0), 0);
  const keepBehind1 = new THREE.Plane(new THREE.Vector3(-1, 0, 0), 0);
  const keepAhead2 = new THREE.Plane(new THREE.Vector3(1, 0, 0), 0);
  const keepBehind2 = new THREE.Plane(new THREE.Vector3(-1, 0, 0), 0);

  const mats = createMaterials({ finish: opts.finish });
  const haloMat = home ? machinedSilver(CAR_SILVER) : null;
  for (const m of [...Object.values(mats), ...(haloMat ? [haloMat] : [])]) {
    m.clippingPlanes = [keepBehind2];
  }
  const primer = primerMaterial([keepBehind1, keepAhead2]);
  const sectionMat = lineMaterial(home ? HOME_SECTION : SECTION, 0.46);
  sectionMat.clippingPlanes = [keepAhead1];

  // Extent of the assembled car along X.
  const box = new THREE.Box3();
  for (const p of pieces) box.union(p.geometry.boundingBox!);
  const margin = 0.05;
  const xMin = box.min.x - margin;
  const xMax = box.max.x + margin;
  // Extent of the exploded drawing along X (for the drawing front).
  let dMin = Infinity;
  let dMax = -Infinity;
  for (const p of pieces) {
    dMin = Math.min(dMin, p.geometry.boundingBox!.min.x + p.offset.x);
    dMax = Math.max(dMax, p.geometry.boundingBox!.max.x + p.offset.x);
  }

  type Node = { piece: Piece; group: THREE.Group; carbon: THREE.Mesh; primer: THREE.Mesh; drawing: THREE.LineSegments };
  const nodes: Node[] = pieces.map((piece) => {
    const group = new THREE.Group();
    group.name = piece.name;
    const matOf = (k: MatKey) => (haloMat && piece.source === "halo" ? haloMat : mats[k]);
    const carbon = new THREE.Mesh(
      piece.geometry,
      Array.isArray(piece.material) ? piece.material.map(matOf) : matOf(piece.material),
    );
    carbon.castShadow = true;
    carbon.receiveShadow = true;
    const primerMesh = new THREE.Mesh(
      piece.geometry,
      Array.isArray(piece.material) ? piece.material.map(() => primer) : primer,
    );
    primerMesh.castShadow = true;
    primerMesh.receiveShadow = true;
    const lg = new THREE.BufferGeometry();
    lg.setAttribute("position", new THREE.BufferAttribute(piece.lines, 3));
    const drawing = new THREE.LineSegments(lg, sectionMat);
    drawing.frustumCulled = false;
    group.add(carbon, primerMesh, drawing);
    root.add(group);
    return { piece, group, carbon, primer: primerMesh, drawing };
  });

  // Branding: the wordmark decal rides with its sidepod and arrives with the carbon.
  let decal: Rig["decal"] = null;
  if (data.decal) {
    // A 1 x 1 transparent placeholder: the shader is compiled with a map from the
    // start, so swapping in the real artwork later never recompiles it.
    const placeholder = new THREE.DataTexture(new Uint8Array(4), 1, 1);
    placeholder.colorSpace = THREE.SRGBColorSpace;
    placeholder.needsUpdate = true;
    const material = new THREE.MeshStandardMaterial({
      map: placeholder,
      transparent: true,
      depthWrite: false,
      polygonOffset: true,
      polygonOffsetFactor: -4,
      polygonOffsetUnits: -4,
      // Metallic ink: the approved steel and amber, lit by the studio.
      metalness: 0.55,
      roughness: 0.32,
      envMapIntensity: 1.1,
      clippingPlanes: [keepBehind2],
    });
    const mesh = new THREE.Mesh(fromGeoData(data.decal.geometry, cache), material);
    mesh.name = "sidepod wordmark";
    mesh.renderOrder = 2;
    // data.decal.host indexes data.pieces; the driver may have been left out of `pieces`.
    nodes[shown.indexOf(data.pieces[data.decal.host])].group.add(mesh);
    decal = { ...data.decal, mesh, material, artwork: false };
  }

  // Reference volumes, sorted nose to tail so they draw on in that order.
  const envGeo = new THREE.BufferGeometry();
  envGeo.setAttribute("position", new THREE.BufferAttribute(env.lines, 3));
  const envMat = lineMaterial(bp, 0.62, false);
  const envelope = new THREE.LineSegments(envGeo, envMat);
  envelope.renderOrder = 10;
  envelope.frustumCulled = false;
  root.add(envelope);

  const grid = blueprintGrid();
  const gridMinorMat = lineMaterial(bp, 0.08);
  const gridRefMat = lineMaterial(bp, 0.34);
  const gridMinor = new THREE.LineSegments(grid.minor, gridMinorMat);
  const gridRef = new THREE.LineSegments(grid.ref, gridRefMat);
  root.add(gridMinor, gridRef);

  // Scan plane leading the drawing-to-primer sweep.
  const scan = new THREE.Group();
  const sh = 1.08;
  const sw = 1.06;
  const outline = segmentsGeometry([
    0, G, -sw, 0, G + sh, -sw,
    0, G + sh, -sw, 0, G + sh, sw,
    0, G + sh, sw, 0, G, sw,
    0, G, sw, 0, G, -sw,
  ]);
  const scanLineMat = lineMaterial(bp, 0.8);
  const scanFillMat = new THREE.MeshBasicMaterial({
    color: bp,
    transparent: true,
    opacity: 0.06,
    side: THREE.DoubleSide,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  });
  const fill = new THREE.Mesh(new THREE.PlaneGeometry(2 * sw, sh), scanFillMat);
  fill.rotation.y = Math.PI / 2;
  fill.position.y = G + sh / 2;
  scan.add(new THREE.LineSegments(outline, scanLineMat), fill);
  root.add(scan);

  // Approved studio lights and ground shadow.
  const key = new THREE.DirectionalLight("#ffffff", LIGHTS.key.intensity);
  key.position.set(...LIGHTS.key.position);
  key.castShadow = true;
  key.shadow.mapSize.set(2048, 2048);
  Object.assign(key.shadow.camera, { left: -4, right: 4, top: 4, bottom: -4 });
  key.shadow.bias = -0.0004;
  const fillLight = new THREE.DirectionalLight(LIGHTS.fill.color, LIGHTS.fill.intensity);
  fillLight.position.set(...LIGHTS.fill.position);
  const front = new THREE.DirectionalLight("#ffffff", LIGHTS.front.intensity);
  front.position.set(...LIGHTS.front.position);
  const shadowMat = new THREE.ShadowMaterial({ opacity: SHADOW_OPACITY });
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(14, 8), shadowMat);
  ground.rotation.x = -Math.PI / 2;
  ground.position.set(CENTRE_X, G - 0.001, 0);
  ground.receiveShadow = true;
  root.add(key, fillLight, front, ground);
  // Homepage rim light: behind the car (seen from the hero camera) and high, no shadows.
  const rim = opts.rimLight ? new THREE.DirectionalLight("#ffffff", opts.rimLight) : null;
  if (rim) {
    rim.position.set(CENTRE_X + 3.2, 3.4, -5.5);
    rim.target.position.set(CENTRE_X, 0.4, 0);
    root.add(rim, rim.target);
  }

  const anchors: Anchor[] = [
    { id: "xf", text: "XF", at: new THREE.Vector3(0, G, 1.55) },
    { id: "xr", text: "XR", at: new THREE.Vector3(PLANES.XR / 1000, G, 1.55) },
    { id: "wheelbase", text: "Wheelbase 3,400 mm", at: new THREE.Vector3(PLANES.XR / 2000, G, 1.3) },
    { id: "half-width", text: "Half-width 950 mm", at: new THREE.Vector3(-1.6, G, HALF_WIDTH / 2000) },
  ];

  // When each check's components are all in place (anchored parts count from the start of assembly).
  const checkDockTimes: Record<string, number> = {};
  for (const p of pieces) {
    const at = p.group < 0 ? DOCK_START : dockEnd(p.group, nGroups);
    for (const c of p.checks ?? []) checkDockTimes[c] = Math.max(checkDockTimes[c] ?? 0, at);
  }

  const mood: Mood = { keyAz: 0, envOffset: 0, tint: new THREE.Color(LIGHTS.fill.color), tintAmount: 0 };
  const fillBase = new THREE.Color(LIGHTS.fill.color);
  const white = new THREE.Color("#ffffff");
  const keyBase = new THREE.Vector3(...LIGHTS.key.position);
  const keyPivot = new THREE.Vector3(CENTRE_X, 0, 0);
  const yAxis = new THREE.Vector3(0, 1, 0);

  const lerp = (a: number, b: number, u: number) => a + (b - a) * u;

  const apply = (time: number, camera: THREE.PerspectiveCamera, scene: THREE.Scene, script = LAB_SCRIPT): Snapshot => {
    const c: Channels = script.channels(time);
    const { t } = c;

    // Camera.
    const pose = script.camera(t, camera.aspect);
    camera.up.set(0, 1, 0);
    camera.position.set(pose.pos[0], pose.pos[1], pose.pos[2]);
    camera.fov = pose.fov;
    camera.lookAt(pose.target[0], pose.target[1], pose.target[2]);
    // setViewOffset also sets camera.aspect = fullWidth / fullHeight: pass the real aspect.
    if (pose.shiftY) camera.setViewOffset(camera.aspect, 1, 0, -pose.shiftY, camera.aspect, 1);
    else if (camera.view?.enabled) camera.clearViewOffset();
    camera.updateProjectionMatrix();
    camera.updateMatrixWorld();

    // Sweeps.
    const s1 = lerp(xMin, xMax, c.sweepPrimer);
    const s2 = lerp(xMin, xMax, c.sweepCarbon);
    keepAhead1.constant = -s1;
    keepBehind1.constant = s1;
    keepAhead2.constant = -s2;
    keepBehind2.constant = s2;
    const drawX = lerp(dMin - 0.01, dMax + 0.01, c.drawFront);

    let maxExplode = 0;
    let docked = 0;
    const vis = { carbon: 0, primer: 0, drawing: 0 };
    for (const n of nodes) {
      const e = n.piece.group < 0 ? 0 : script.explode(t, n.piece.group, nGroups);
      maxExplode = Math.max(maxExplode, e);
      if (e === 0) docked++;
      n.group.position.copy(n.piece.offset).multiplyScalar(e);
      n.carbon.visible = c.sweepCarbon > 0;
      n.primer.visible = c.sweepPrimer > 0 && c.sweepCarbon < 1;
      const count = drawnCount(n.piece.lineMinX, drawX - n.group.position.x);
      n.drawing.geometry.setDrawRange(0, count * 2);
      n.drawing.visible = count > 0 && c.sweepPrimer < 1;
      vis.carbon += Number(n.carbon.visible);
      vis.primer += Number(n.primer.visible);
      vis.drawing += Number(n.drawing.visible);
    }
    if (decal) decal.mesh.visible = c.sweepCarbon > 0;

    // Reference volumes and blueprint.
    const envCount = Math.round(env.minX.length * c.envelopeDraw);
    envGeo.setDrawRange(0, envCount * 2);
    envMat.opacity = 0.62 * c.envelope;
    envelope.visible = envCount > 0 && c.envelope > 0;
    gridMinorMat.opacity = 0.08 * c.grid;
    gridRefMat.opacity = 0.34 * c.grid;
    gridMinor.visible = gridRef.visible = c.grid > 0;
    scan.position.x = s1;
    scanLineMat.opacity = 0.8 * c.scanPlane;
    scanFillMat.opacity = 0.06 * c.scanPlane;
    scan.visible = c.scanPlane > 0;

    // Studio light: the approved values scaled by one ramp, plus the (default zero) mood.
    key.intensity = LIGHTS.key.intensity * c.light;
    if (rim) rim.intensity = (opts.rimLight ?? 0) * c.light;
    fillLight.intensity = LIGHTS.fill.intensity * c.light;
    front.intensity = LIGHTS.front.intensity * c.light;
    if (mood.keyAz !== 0) {
      key.position.copy(keyBase).sub(keyPivot).applyAxisAngle(yAxis, mood.keyAz).add(keyPivot);
    } else {
      key.position.copy(keyBase);
    }
    fillLight.color.copy(fillBase).lerp(mood.tint, mood.tintAmount);
    front.color.copy(white).lerp(mood.tint, mood.tintAmount);
    scene.environmentIntensity = c.light;
    scene.environmentRotation.set(0, c.envRotation + mood.envOffset, 0);
    shadowMat.opacity = SHADOW_OPACITY * c.shadow;
    ground.visible = c.shadow > 0;

    return {
      t,
      chapter: c.chapter,
      camera: { pos: [...camera.position.toArray()], target: [...pose.target], fov: camera.fov },
      maxExplode,
      docked,
      visible: {
        ...vis,
        envelope: envelope.visible,
        grid: gridMinor.visible,
        scanPlane: scan.visible,
      },
      envelopeDrawn: c.envelopeDraw,
      light: c.light,
      envIntensity: scene.environmentIntensity,
      envRotation: c.envRotation,
      shadowOpacity: shadowMat.opacity,
    };
  };

  const segments = pieces.reduce((s, p) => s + p.lineMinX.length, 0);
  return {
    root,
    built: data.built,
    pieces,
    anchors,
    checkDockTimes,
    stats: {
      pieces: pieces.length,
      sections: Math.round((box.max.x - box.min.x) / SECTION_PITCH),
      segments,
      envelopeSegments: env.minX.length,
      drawingMs: data.drawingMs,
    },
    decal,
    mood,
    setDecalImage: (source) => {
      if (!decal) return;
      const tex = new THREE.CanvasTexture(source as HTMLCanvasElement);
      tex.colorSpace = THREE.SRGBColorSpace;
      tex.anisotropy = 8;
      decal.material.map?.dispose();
      decal.material.map = tex;
      decal.artwork = true;
    },
    apply,
    dispose: () => {
      root.traverse((o) => {
        if (o instanceof THREE.Mesh || o instanceof THREE.LineSegments) {
          o.geometry.dispose();
          const m = o.material as THREE.Material | THREE.Material[];
          (Array.isArray(m) ? m : [m]).forEach((x) => x.dispose());
        }
      });
      decal?.material.map?.dispose();
      key.shadow.map?.dispose();
    },
  };
}
