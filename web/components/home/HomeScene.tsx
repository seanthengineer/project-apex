"use client";

/**
 * Homepage car scene (M10 Stage 2d; carbon finish, no decal since Stage 2e). Loaded only on the client, after first
 * paint, with rig data computed in a Web Worker. It owns the WebGL canvas and
 * hands the page an imperative API: render(script, t) applies one frame of a
 * script to the shared rig and requests one frame (frameloop "demand"), so the
 * GSAP timeline in HomeHero drives it without React re-renders.
 *
 * Start-up order, so the page keeps its frame budget: the scene graph is
 * assembled from transferred arrays; nothing is drawn (frameloop "never")
 * while compileAsync compiles every shader program, in parallel where the
 * browser supports KHR_parallel_shader_compile (a frame drawn earlier would
 * wait for the compiler, measured at 2 to 2.5 s on the main thread); then one
 * hidden warm-up frame with every layer visible uploads the remaining GPU
 * state, and the canvas switches to render-on-demand. compile() and the first
 * frame must agree on every program key, or the frame recompiles in place:
 * hence shadows="percentage" below.
 */
import { Canvas, type RootState } from "@react-three/fiber";
import { Component, useCallback, useEffect, useInsertionEffect, useRef, useState, type ReactNode } from "react";
import * as THREE from "three";
import { studioEnvironment } from "@/lab/car2026/materials";
import { HERO_VIEW, TONE_EXPOSURE } from "@/lab/car2026/stage";
import { assembleRig, LAB_SCRIPT, type Rig, type RigData, type Script, type Snapshot } from "@/lab/transition/rig";

/** A context that cannot be created (blocked GPU, lost device) becomes onError, not a crashed page. */
class SceneBoundary extends Component<{ onError: (message: string) => void; children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  componentDidCatch(err: unknown) {
    this.props.onError(err instanceof Error ? err.message : String(err));
  }
  render() {
    return this.state.failed ? null : this.props.children;
  }
}

export type SceneApi = {
  rig: Rig;
  render: (script: Script, t: number) => Snapshot | null;
  /** Re-render the last frame (after a mood or layout change). */
  rerender: () => void;
  /** The full 12 s lab sequence ("Watch the full build"), shipped with this chunk. */
  labScript: Script;
  timings: {
    assembleMs: number;
    envMs: number;
    compileMs: number;
    warmMs: number;
    parallel: boolean;
    /** Shader programs after compileAsync and after the warm-up frame (the difference compiled in place). */
    programs: [number, number];
  };
};

type Props = {
  data: RigData;
  /** Clock and script used for the hidden warm-up frame: a moment with every layer visible. */
  warmUp: { script: Script; t: number };
  maxDpr: number;
  onReady: (api: SceneApi) => void;
  onError: (message: string) => void;
};

/** The reflection room and floor in deep burgundy (M10 visual refinement): the car's
 * clearcoat mirrors the environment it stands in instead of a blue-black studio. */
const HOME_ROOM = { room: "#1c040a", floor: "#2a0710" };

/** Rim light intensity (a directional light from behind and above; see assembleRig). */
const HOME_RIM_LIGHT = 1.8;

export default function HomeScene({ data, warmUp, maxDpr, onReady, onError }: Props) {
  const [{ rig, assembleMs }] = useState(() => {
    performance.mark("apex:assemble");
    const t0 = performance.now();
    // The homepage car is carbon all over (Stage 2e); the lab pages keep the reference paint.
    // M10 visual refinement: no driver's head (the cockpit and halo stay), machined silver
    // halo and rims, and a rim light from behind (lab/transition/rig.ts, assembleRig).
    const r = assembleRig(data, { finish: "carbon", driver: false, rimLight: HOME_RIM_LIGHT });
    return { rig: r, assembleMs: performance.now() - t0 };
  });
  const state = useRef<RootState | null>(null);
  const [frameloop, setFrameloop] = useState<"never" | "demand">("never");
  const last = useRef<{ script: Script; t: number } | null>(null);

  /*
   * Dispose GPU resources on final removal only. The homepage route is kept in a
   * hidden <Activity> while the visitor is on another page (cacheComponents), and
   * hiding cleans up layout and passive effects but not insertion effects, which
   * is also how R3F's Canvas keeps its renderer (react-three-fiber Canvas). A
   * passive-effect dispose here released every buffer and program on each hide,
   * so a return with browser back re-uploaded and recompiled the whole car.
   */
  const gone = useRef(false);
  useInsertionEffect(
    () => () => {
      gone.current = true;
      rig.dispose();
    },
    [rig],
  );

  /*
   * Start-up (onCreated) is asynchronous and can finish after the visitor has left. Handing the
   * ready scene to a page that is not showing started the car sequence or the light drift there,
   * after the page's own cleanup had run, so nothing ever stopped it (measured: 60 extra frames a
   * second on the hidden page, indefinitely). `shown` follows the passive effects, which the
   * <Activity> cleans up on hide and runs again on return: a scene that becomes ready while the
   * page is hidden is held and handed over when the page is shown again. A scene removed for good
   * (`gone`) stops where it is and hands nothing over.
   */
  const shown = useRef(false);
  const held = useRef<SceneApi | null>(null);
  useEffect(() => {
    shown.current = true;
    const api = held.current;
    held.current = null;
    if (api) onReady(api);
    return () => {
      shown.current = false;
    };
  }, [onReady]);

  const render = useCallback(
    (script: Script, t: number) => {
      const s = state.current;
      last.current = { script, t };
      if (!s) return null;
      const shot = rig.apply(t, s.camera as THREE.PerspectiveCamera, s.scene, script);
      s.invalidate();
      return shot;
    },
    [rig],
  );

  const onCreated = useCallback(
    async (s: RootState) => {
      state.current = s;
      performance.mark("apex:context");
      const { gl, scene, camera } = s;
      // A lost device (GPU reset, driver update, too many contexts) is not restored: the
      // page hands the stage to the poster instead (HomeHero.onSceneError).
      // (R3F's own final unmount also loses the context on purpose: that one is not an error.)
      gl.domElement.addEventListener(
        "webglcontextlost",
        () => {
          if (!gone.current) onError("WebGL context lost");
        },
        { once: true },
      );
      try {
        gl.localClippingEnabled = true;
        gl.toneMapping = THREE.ACESFilmicToneMapping;
        gl.toneMappingExposure = TONE_EXPOSURE;
        // Yield between the heavy steps so input (skip, scroll) is served in between.
        const yieldTask = () => new Promise<void>((r) => setTimeout(r, 0));
        await yieldTask();
        if (gone.current) return;
        const tPm = performance.now();
        const pmrem = new THREE.PMREMGenerator(gl);
        scene.environment = pmrem.fromScene(studioEnvironment(HOME_ROOM), 0.02).texture;
        pmrem.dispose();
        const envMs = performance.now() - tPm;
        performance.mark("apex:env");
        await yieldTask();
        if (gone.current) return;
        // Every layer visible at once, so compileAsync sees every program.
        rig.apply(warmUp.t, camera as THREE.PerspectiveCamera, scene, warmUp.script);
        const t0 = performance.now();
        await gl.compileAsync(scene, camera);
        if (gone.current) return;
        const compileMs = performance.now() - t0;
        const programsCompiled = gl.info.programs?.length ?? 0;
        performance.mark("apex:compiled");
        const t1 = performance.now();
        gl.render(scene, camera);
        const warmMs = performance.now() - t1;
        const programsWarm = gl.info.programs?.length ?? 0;
        performance.mark("apex:warm");
        setFrameloop("demand");
        if (last.current) render(last.current.script, last.current.t);
        const api: SceneApi = {
          rig,
          render,
          rerender: () => {
            if (last.current) render(last.current.script, last.current.t);
          },
          labScript: LAB_SCRIPT,
          timings: {
            assembleMs,
            envMs,
            compileMs,
            warmMs,
            parallel: gl.extensions.has("KHR_parallel_shader_compile"),
            programs: [programsCompiled, programsWarm],
          },
        };
        if (shown.current) onReady(api);
        else held.current = api;
      } catch (err) {
        if (!gone.current) onError(err instanceof Error ? err.message : String(err));
      }
    },
    [assembleMs, onError, onReady, render, rig, warmUp],
  );

  return (
    <SceneBoundary onError={onError}>
      <Canvas
        frameloop={frameloop}
        dpr={[1, maxDpr]}
        // PCF, which is what three r187 renders for "soft" anyway (PCFSoftShadowMap was
        // removed); declaring it keeps compile() and the first frame on the same key.
        shadows="percentage"
        camera={{ position: HERO_VIEW.pos, fov: HERO_VIEW.fov, near: 0.1, far: 60 }}
        gl={{ antialias: true, powerPreference: "high-performance" }}
        onCreated={onCreated}
        aria-hidden="true"
      >
        <primitive object={rig.root} />
      </Canvas>
    </SceneBoundary>
  );
}
