"use client";

/**
 * 2026 car feasibility scene: LAB PROTOTYPE (M10 Stage 2), not production.
 * An original, unbranded car built procedurally inside the FIA Section C
 * Issue 21 reference volumes (see @/lab/car2026/spec). frameloop="demand".
 */
import { Canvas, type RootState } from "@react-three/fiber";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import * as THREE from "three";
import { buildCar, envelopeLines, type Built, type Check } from "@/lab/car2026/build";
import { createMaterials, studioEnvironment } from "@/lab/car2026/materials";
import { GROUND_Z, type AeroMode } from "@/lab/car2026/spec";
import { CENTRE_X, LIGHTS, SHADOW_OPACITY, TONE_EXPOSURE, VIEWS } from "@/lab/car2026/stage";
import styles from "../car/car.module.css";

type View = string;

type Info = {
  regulation: string;
  mode: AeroMode;
  view: View;
  triangles: number;
  drawCalls: number;
  buildMs: number;
  dims: Built["dims"];
  checks: Check[];
};

declare global {
  interface Window {
    __apexCar2026?: {
      ready: boolean;
      setView: (v: View) => void;
      setMode: (m: AeroMode) => void;
      setEnvelope: (on: boolean) => void;
      info: () => Info;
    };
  }
}

function Car({
  built,
  envelope,
  groupRef,
}: {
  built: Built;
  envelope: boolean;
  groupRef: (g: THREE.Group | null) => void;
}) {
  const [mats] = useState(createMaterials);
  const lines = useMemo(() => {
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(envelopeLines(), 3));
    return g;
  }, []);
  const lineMat = useMemo(
    () => new THREE.LineBasicMaterial({ color: "#63d2f5", transparent: true, opacity: 0.6, depthTest: false }),
    [],
  );
  return (
    <group position={[CENTRE_X, 0, 0]}>
      <group ref={groupRef}>
        <group position={[-CENTRE_X, 0, 0]}>
          {built.parts.map((p) => (
            <mesh
              key={p.name}
              geometry={p.geometry}
              material={Array.isArray(p.material) ? p.material.map((k) => mats[k]) : mats[p.material]}
              castShadow
              receiveShadow
            />
          ))}
          <lineSegments geometry={lines} material={lineMat} visible={envelope} renderOrder={10} />
        </group>
      </group>
    </group>
  );
}

export default function Car2026Scene() {
  const [mode, setMode] = useState<AeroMode>("corner");
  const [envelope, setEnvelope] = useState(false);
  const [view, setView] = useState<View>("three-quarter");
  const built = useMemo(() => buildCar(mode), [mode]);
  const root = useRef<RootState | null>(null);
  const group = useRef<THREE.Group | null>(null);
  const drag = useRef<{ x: number } | null>(null);
  const viewRef = useRef<View>("three-quarter");
  const [ready, setReady] = useState(false);

  useEffect(() => () => built.parts.forEach((p) => p.geometry.dispose()), [built]);

  const applyView = useCallback((v: View) => {
    const s = root.current;
    const spec = VIEWS[v];
    if (!s || !spec) return;
    const cam = s.camera as THREE.PerspectiveCamera;
    cam.up.set(...(spec.up ?? [0, 1, 0]));
    cam.position.set(...spec.pos);
    cam.fov = spec.fov;
    cam.lookAt(...spec.target);
    cam.updateProjectionMatrix();
    if (group.current) group.current.rotation.y = 0;
    viewRef.current = v;
    setView(v);
    s.invalidate();
  }, []);

  const groupRef = useCallback((g: THREE.Group | null) => {
    group.current = g;
  }, []);

  useEffect(() => {
    root.current?.invalidate();
  }, [built, envelope]);

  useEffect(() => {
    window.__apexCar2026 = {
      ready,
      setView: applyView,
      setMode,
      setEnvelope,
      info: () => ({
        regulation: "FIA 2026 F1 Regulations, Section C [Technical], Issue 21 (19 October 2026)",
        mode,
        view: viewRef.current,
        triangles: built.triangles,
        drawCalls: root.current?.gl.info.render.calls ?? 0,
        buildMs: built.buildMs,
        dims: built.dims,
        checks: built.checks,
      }),
    };
  }, [applyView, built, mode, ready]);

  const onCreated = useCallback(
    (state: RootState) => {
      root.current = state;
      const { gl, scene } = state;
      gl.toneMapping = THREE.ACESFilmicToneMapping;
      gl.toneMappingExposure = TONE_EXPOSURE;
      const pmrem = new THREE.PMREMGenerator(gl);
      scene.environment = pmrem.fromScene(studioEnvironment(), 0.02).texture;
      scene.environmentIntensity = 1;
      pmrem.dispose();
      applyView("three-quarter");
      setReady(true);
    },
    [applyView],
  );

  const rotate = (delta: number) => {
    if (!group.current) return;
    group.current.rotation.y += delta;
    root.current?.invalidate();
  };

  const worst = Math.max(...built.checks.map((c) => c.worstMm));
  const modeName = mode === "corner" ? "Corner Mode" : "Straight Mode";

  return (
    <div className={styles.scene}>
      <div
        className={styles.stage}
        data-testid="car-2026-stage"
        role="img"
        aria-label={`Original, unbranded 2026-generation Formula 1 car, ${view.replace(/-/g, " ")} view, ${modeName}. Drag or use the arrow keys to turn it.`}
        tabIndex={0}
        onPointerDown={(e) => {
          drag.current = { x: e.clientX };
          e.currentTarget.setPointerCapture(e.pointerId);
        }}
        onPointerMove={(e) => {
          if (!drag.current) return;
          rotate((e.clientX - drag.current.x) * 0.006);
          drag.current = { x: e.clientX };
        }}
        onPointerUp={() => {
          drag.current = null;
        }}
        onKeyDown={(e) => {
          if (e.key === "ArrowLeft") rotate(-0.1);
          if (e.key === "ArrowRight") rotate(0.1);
        }}
      >
        <Canvas
          frameloop="demand"
          dpr={[1, 2]}
          shadows="soft"
          camera={{ position: [-3.3, 1.75, 4.9], fov: 28, near: 0.1, far: 60 }}
          gl={{ antialias: true, powerPreference: "high-performance" }}
          onCreated={onCreated}
        >
          <directionalLight
            position={LIGHTS.key.position}
            intensity={LIGHTS.key.intensity}
            castShadow
            shadow-mapSize={[2048, 2048]}
            shadow-camera-left={-4}
            shadow-camera-right={4}
            shadow-camera-top={4}
            shadow-camera-bottom={-4}
            shadow-bias={-0.0004}
          />
          <directionalLight position={LIGHTS.fill.position} intensity={LIGHTS.fill.intensity} color={LIGHTS.fill.color} />
          <directionalLight position={LIGHTS.front.position} intensity={LIGHTS.front.intensity} />
          <mesh rotation-x={-Math.PI / 2} position={[CENTRE_X, GROUND_Z / 1000 - 0.001, 0]} receiveShadow>
            <planeGeometry args={[14, 8]} />
            <shadowMaterial opacity={SHADOW_OPACITY} />
          </mesh>
          <Car built={built} envelope={envelope} groupRef={groupRef} />
        </Canvas>
      </div>

      <div className={styles.controls} role="group" aria-label="View controls">
        {Object.keys(VIEWS).map((v) => (
          <button key={v} type="button" aria-pressed={view === v} onClick={() => applyView(v)}>
            {v.replace(/-/g, " ")}
          </button>
        ))}
        <button
          type="button"
          aria-pressed={mode === "straight"}
          onClick={() => setMode(mode === "corner" ? "straight" : "corner")}
        >
          {modeName}
        </button>
        <button type="button" aria-pressed={envelope} onClick={() => setEnvelope(!envelope)}>
          FIA envelopes {envelope ? "on" : "off"}
        </button>
      </div>

      <dl className={styles.stats} data-testid="car-2026-stats">
        <div>
          <dt>Triangles</dt>
          <dd>{Math.round(built.triangles).toLocaleString("en-GB")}</dd>
        </div>
        <div>
          <dt>Procedural build</dt>
          <dd>{built.buildMs.toFixed(0)} ms</dd>
        </div>
        <div>
          <dt>Length, width, height</dt>
          <dd>
            {(built.dims.lengthMm / 1000).toFixed(2)} x {(built.dims.widthMm / 1000).toFixed(2)} x{" "}
            {(built.dims.heightMm / 1000).toFixed(2)} m
          </dd>
        </div>
        <div>
          <dt>Worst envelope exceedance</dt>
          <dd data-testid="worst-exceedance">{worst.toFixed(1)} mm</dd>
        </div>
      </dl>

      <div className={styles.tableWrap}>
        <table className={styles.table} data-testid="envelope-checks">
          <caption>Vertex checks against the modelled reference volumes ({modeName})</caption>
          <thead>
            <tr>
              <th scope="col">Envelope</th>
              <th scope="col">Vertices</th>
              <th scope="col">Worst exceedance</th>
            </tr>
          </thead>
          <tbody>
            {built.checks.map((c) => (
              <tr key={c.name}>
                <th scope="row">{c.rule}</th>
                <td>{c.vertices.toLocaleString("en-GB")}</td>
                <td>{c.worstMm.toFixed(1)} mm</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
