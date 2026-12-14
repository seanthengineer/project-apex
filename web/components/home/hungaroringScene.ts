/**
 * The Hungaroring object's WebGL scene (M10 visual refinement, Stage 5), split
 * from HungaroringObject.tsx so that three.js and everything that names it load
 * only with this chunk, when the object comes near the viewport. Nothing the
 * landing page's server HTML references contains three.js (lab-car.spec.ts).
 *
 * The ribbon: the OpenStreetMap centreline (hungaroring.ts) offset both ways
 * along its normal, extruded with bevels on every edge. Its half-width plus
 * bevel (22 m at circuit scale) stays inside the tightest turn radius of the
 * line (26.8 m), so the inner edge never folds. Machined Silver, lit by the
 * graphite studio; drawn on demand, only while it moves.
 *
 * Built in stages (owner's scroll corrections, 10 December 2026). Built in one
 * go it held the main thread for about 0.55 s, 0.24 s of it waiting on the GPU
 * to link the shaders, and it ran as the visitor scrolled towards it. Now each
 * stage is its own task, the shaders compile in parallel (compileAsync, with
 * KHR_parallel_shader_compile where the browser has it) and the first frame is
 * drawn only once they are ready.
 */
import * as THREE from "three";
import gsap from "gsap";
import { machinedSilver, studioEnvironment } from "@/lab/car2026/materials";
import { HUNGARORING } from "./hungaroring";

export type ObjectState = "rest" | "hover" | "go";

/** Ribbon half-width and bevel, in units of the outline's larger extent (1207.7 m). */
const HALF_WIDTH = 0.0135;
const BEVEL = 0.005;
const DEPTH = 0.04;

/** Rotations (radians) of each pose; positive y turns the face to the right. */
const POSES: Record<ObjectState, { ry: number; rx: number; scale: number }> = {
  rest: { ry: 0.42, rx: -0.16, scale: 1 },
  hover: { ry: -0.5, rx: -0.1, scale: 1.04 },
  go: { ry: 0, rx: 0, scale: 1.55 },
};

export type HungaroringScene = { pose: (p: ObjectState) => void; dispose: () => void };

/** Yield to the browser between stages, so input and frames are served in between. */
const nextTask = () => new Promise<void>((resolve) => setTimeout(resolve, 0));

/**
 * Builds the object into `canvas`, sized to `el`, in the pose that `state()`
 * gives when it is ready. Resolves to null when WebGL is unavailable or
 * `cancelled()` turns true during the build (the caller's SVG stays). Sets
 * el.dataset.ready after the first frame and removes it if the context is lost.
 */
export async function mountHungaroring(
  el: HTMLElement,
  canvas: HTMLCanvasElement,
  state: () => ObjectState,
  cancelled: () => boolean,
): Promise<HungaroringScene | null> {
  let renderer: THREE.WebGLRenderer;
  try {
    renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: "low-power" });
  } catch {
    return null;
  }
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.15;
  renderer.setClearColor(0x000000, 0);
  const abandon = () => {
    renderer.dispose();
    return null;
  };

  await nextTask();
  if (cancelled()) return abandon();
  const scene = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(studioEnvironment({ room: "#202124", floor: "#333436" }), 0.02).texture;
  pmrem.dispose();

  await nextTask();
  if (cancelled()) {
    scene.environment?.dispose();
    return abandon();
  }

  const pts = HUNGARORING.points;
  const n = pts.length;
  const left: THREE.Vector2[] = [];
  const right: THREE.Vector2[] = [];
  for (let i = 0; i < n; i++) {
    const [px, py] = pts[i];
    const [ax, ay] = pts[(i - 1 + n) % n];
    const [bx, by] = pts[(i + 1) % n];
    const tx = bx - ax;
    const ty = by - ay;
    const len = Math.hypot(tx, ty) || 1;
    const nx = -ty / len;
    const ny = tx / len;
    left.push(new THREE.Vector2(px + nx * HALF_WIDTH, py + ny * HALF_WIDTH));
    right.push(new THREE.Vector2(px - nx * HALF_WIDTH, py - ny * HALF_WIDTH));
  }
  const area = (r: THREE.Vector2[]) => Math.abs(THREE.ShapeUtils.area(r));
  const [outer, inner] = area(left) > area(right) ? [left, right] : [right, left];
  const shape = new THREE.Shape(outer);
  shape.holes.push(new THREE.Path(inner));
  const geometry = new THREE.ExtrudeGeometry(shape, {
    depth: DEPTH,
    bevelEnabled: true,
    bevelThickness: BEVEL,
    bevelSize: BEVEL,
    bevelSegments: 3,
    curveSegments: 1,
  });
  geometry.center();
  geometry.computeVertexNormals();

  const material = machinedSilver({ roughness: 0.26 });
  const mesh = new THREE.Mesh(geometry, material);
  const pivot = new THREE.Group();
  pivot.add(mesh);
  scene.add(pivot);

  const key = new THREE.DirectionalLight("#ffffff", 1.4);
  key.position.set(-1.5, 2.5, 3);
  const rim = new THREE.DirectionalLight("#ffffff", 1.6);
  rim.position.set(2.5, 1.5, -2.5);
  scene.add(key, rim, new THREE.AmbientLight("#f5f1eb", 0.15));

  const camera = new THREE.PerspectiveCamera(26, 1, 0.1, 20);
  camera.position.set(0, 0, 2.75);

  // The shaders link off the main thread; the first frame waits for them instead of stalling.
  try {
    await renderer.compileAsync(scene, camera);
  } catch {
    /* compile errors surface on the first render, as before */
  }
  if (cancelled()) {
    geometry.dispose();
    material.dispose();
    scene.environment?.dispose();
    return abandon();
  }

  const pose = { ...POSES[state()] };
  const draw = () => {
    pivot.rotation.set(pose.rx, pose.ry, 0);
    pivot.scale.setScalar(pose.scale);
    renderer.render(scene, camera);
  };

  const size = () => {
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height) return;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(r.width, r.height, false);
    camera.aspect = r.width / r.height;
    camera.updateProjectionMatrix();
    draw();
  };
  const ro = new ResizeObserver(size);
  ro.observe(el);

  const lost = (e: Event) => {
    e.preventDefault();
    delete el.dataset.ready;
  };
  canvas.addEventListener("webglcontextlost", lost);

  size();
  el.dataset.ready = "";

  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)");
  return {
    pose: (p) => {
      const target = POSES[p];
      if (reduce.matches) {
        // Reduced motion: no turn; activation keeps the resting pose (the link navigates at once).
        Object.assign(pose, p === "go" ? POSES.rest : target);
        draw();
        return;
      }
      gsap.to(pose, {
        ...target,
        duration: p === "go" ? 0.62 : 0.9,
        ease: p === "go" ? "power3.in" : "power3.out",
        overwrite: true,
        onUpdate: draw,
      });
    },
    dispose: () => {
      canvas.removeEventListener("webglcontextlost", lost);
      ro.disconnect();
      gsap.killTweensOf(pose);
      geometry.dispose();
      material.dispose();
      scene.environment?.dispose();
      renderer.dispose();
    },
  };
}
