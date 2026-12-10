"use client";

/**
 * Rendering feasibility scene: LAB PROTOTYPE (M10 Stage 2), not production.
 *
 * A generic carbon wing element (test article, not a car) revealed from
 * drafting lines to carbon by a moving clipping plane, then one light sweep.
 * frameloop="demand": frames are drawn only while something changes.
 * Instruments measure GPU, frame times at four mesh densities, and what a
 * pre-rendered delivery of the same reveal would weigh.
 */
import { Canvas, useFrame, type RootState } from "@react-three/fiber";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import * as THREE from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import { RESOLUTIONS, draftLines, endplates } from "@/lab/car/aerofoil";
import { DURATION, RevealRig, timedWing } from "@/lab/car/rig";
import styles from "./car.module.css";

type Anim = { t: number; playing: boolean };
type Built = { triangles: number; buildMs: number };
type BenchRow = { label: string; triangles: number; buildMs: number; p50: number; p95: number; max: number };
type Delivery = {
  canvas: string;
  frames: number;
  webpSequenceKB: number;
  posterWebpKB: number;
  posterJpegKB: number;
  webmKB: number | null;
  webmMime: string | null;
};

declare global {
  interface Window {
    __apexCar?: {
      gpu: string;
      built?: Built;
      bench?: BenchRow[];
      delivery?: Delivery;
      state: () => Anim;
      /** Lab and test hook: show the reveal at time t (seconds), paused. */
      seek: (t: number) => void;
      /** Frames rendered so far (three.js renderer count): proves on-demand idling. */
      frames: () => number;
    };
  }
}

function quantile(sorted: number[], q: number) {
  return sorted[Math.min(sorted.length - 1, Math.floor(q * sorted.length))];
}
const nextFrame = () => new Promise<number>((r) => requestAnimationFrame(r));

function Article({
  rig,
  level,
  advance,
  yaw,
  onBuilt,
}: {
  rig: RevealRig;
  level: number;
  /** Advance the reveal clock by delta seconds; returns the new state. */
  advance: (delta: number) => Anim;
  yaw: () => number;
  onBuilt: (b: Built) => void;
}) {
  const wing = useMemo(() => timedWing(level), [level]);

  useEffect(() => {
    const idx = wing.geometry.getIndex();
    onBuilt({ triangles: (idx ? idx.count : 0) / 3 + 24, buildMs: wing.buildMs });
    return () => wing.geometry.dispose();
  }, [wing, onBuilt]);

  const lines = useMemo(() => {
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(draftLines(), 3));
    return g;
  }, []);
  const plates = useMemo(() => endplates(), []);
  const plateGeo = useMemo(() => new THREE.BoxGeometry(...plates[0].size), [plates]);
  const plateEdges = useMemo(() => new THREE.EdgesGeometry(plateGeo), [plateGeo]);

  useFrame((state, delta) => {
    const a = advance(delta);
    rig.apply(a.t, yaw());
    if (a.playing) state.invalidate();
  });

  // Local callback refs: passing the rig's own methods as ref= would make the
  // React Compiler treat the whole rig (materials included) as a ref.
  const groupRef = useCallback((g: THREE.Group | null) => rig.attachGroup(g), [rig]);
  const sweepRef = useCallback((l: THREE.DirectionalLight | null) => rig.attachSweep(l), [rig]);

  return (
    <group ref={groupRef}>
      <directionalLight position={[2, 3, 1.5]} intensity={1.1} />
      <directionalLight position={[-2.5, 1.2, -3]} intensity={0.7} />
      <directionalLight ref={sweepRef} intensity={0} />
      <mesh geometry={wing.geometry} material={rig.wingMaterial} />
      {plates.map((p, i) => (
        <group key={i} position={p.position}>
          <mesh geometry={plateGeo} material={rig.plateMaterial} />
          <lineSegments geometry={plateEdges} material={rig.lineMaterial} />
        </group>
      ))}
      <lineSegments geometry={lines} material={rig.lineMaterial} />
    </group>
  );
}

function prefersReducedMotion() {
  return typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

export default function CarScene() {
  const [rig] = useState(() => new RevealRig());
  const [reduced] = useState(prefersReducedMotion);
  const anim = useRef<Anim>({ t: reduced ? DURATION : 0, playing: !reduced });
  const yawRef = useRef(0);
  const root = useRef<RootState | null>(null);
  const drag = useRef<{ x: number } | null>(null);
  const builtRef = useRef<Built | null>(null);

  const [level, setLevel] = useState(1);
  const [gpu, setGpu] = useState("measuring");
  const [built, setBuilt] = useState<Built | null>(null);
  const [canvasSize, setCanvasSize] = useState("");
  const [bench, setBench] = useState<BenchRow[] | null>(null);
  const [delivery, setDelivery] = useState<Delivery | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  const advance = useCallback((delta: number) => {
    if (anim.current.playing) {
      anim.current.t = Math.min(DURATION, anim.current.t + Math.min(delta, 1 / 30));
      if (anim.current.t >= DURATION) anim.current.playing = false;
    }
    return anim.current;
  }, []);
  const yaw = useCallback(() => yawRef.current, []);

  const onBuilt = useCallback((b: Built) => {
    builtRef.current = b;
    setBuilt(b);
    root.current?.invalidate();
  }, []);

  useEffect(() => {
    window.__apexCar = {
      gpu,
      built: built ?? undefined,
      bench: bench ?? undefined,
      delivery: delivery ?? undefined,
      state: () => ({ ...anim.current }),
      seek: (t: number) => {
        anim.current = { t, playing: false };
        root.current?.invalidate();
      },
      frames: () => root.current?.gl.info.render.frame ?? 0,
    };
  }, [gpu, built, bench, delivery]);

  const onCreated = useCallback((state: RootState) => {
    root.current = state;
    const { gl, scene } = state;
    gl.localClippingEnabled = true;
    const pmrem = new THREE.PMREMGenerator(gl);
    scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    scene.environmentIntensity = 0.6;
    pmrem.dispose();
    const ctx = gl.getContext();
    const ext = ctx.getExtension("WEBGL_debug_renderer_info");
    setGpu(ext ? String(ctx.getParameter(ext.UNMASKED_RENDERER_WEBGL)) : String(ctx.getParameter(ctx.RENDERER)));
    setCanvasSize(`${gl.domElement.width} x ${gl.domElement.height} px`);
    state.invalidate();
  }, []);

  const replay = () => {
    anim.current = { t: reduced ? DURATION : 0, playing: !reduced };
    root.current?.invalidate();
  };

  const rotate = (delta: number) => {
    yawRef.current = Math.max(-0.7, Math.min(0.7, yawRef.current + delta));
    root.current?.invalidate();
  };

  /** Render one frame synchronously and wait for the GPU (readPixels forces a sync). */
  const renderSync = (t: number) => {
    const s = root.current!;
    rig.apply(t, yawRef.current);
    s.gl.render(s.scene, s.camera);
    const ctx = s.gl.getContext();
    ctx.readPixels(0, 0, 1, 1, ctx.RGBA, ctx.UNSIGNED_BYTE, new Uint8Array(4));
  };

  const runBench = async () => {
    if (!root.current) return;
    setBusy("Benchmarking");
    anim.current = { t: DURATION, playing: false };
    const rows: BenchRow[] = [];
    const start = level;
    for (let i = 0; i < RESOLUTIONS.length; i++) {
      setLevel(i);
      for (let k = 0; k < 20; k++) await nextFrame(); // let React rebuild the mesh
      const times: number[] = [];
      for (let f = 0; f < 90; f++) {
        await nextFrame();
        yawRef.current = Math.sin(f / 12) * 0.3;
        const t0 = performance.now();
        renderSync(DURATION);
        times.push(performance.now() - t0);
      }
      times.sort((a, b) => a - b);
      rows.push({
        label: RESOLUTIONS[i].label,
        triangles: root.current.gl.info.render.triangles,
        buildMs: builtRef.current?.buildMs ?? NaN,
        p50: quantile(times, 0.5),
        p95: quantile(times, 0.95),
        max: times[times.length - 1],
      });
    }
    yawRef.current = 0;
    setLevel(start);
    setBench(rows);
    setBusy(null);
    root.current.invalidate();
  };

  const runDelivery = async () => {
    if (!root.current) return;
    setBusy("Measuring delivery");
    const canvas = root.current.gl.domElement;
    const blob = (type: string, q: number) =>
      new Promise<Blob>((res) => canvas.toBlob((b) => res(b!), type, q));
    const fps = 30;
    const frames = Math.round(DURATION * fps);
    anim.current = { t: 0, playing: false };
    let seq = 0;
    for (let i = 0; i < frames; i++) {
      renderSync(i / fps);
      seq += (await blob("image/webp", 0.8)).size; // the bitmap is snapshotted at call time
    }
    renderSync(DURATION);
    const posterWebp = (await blob("image/webp", 0.8)).size;
    renderSync(DURATION);
    const posterJpeg = (await blob("image/jpeg", 0.82)).size;

    // Real-time WebM of the same reveal, encoded by the browser's MediaRecorder.
    let webm: number | null = null;
    const candidates = ["video/webm;codecs=vp9", "video/webm;codecs=vp8", "video/webm"];
    const mime =
      candidates.find((m) => typeof MediaRecorder !== "undefined" && MediaRecorder.isTypeSupported(m)) ?? null;
    if (mime) {
      const stream = canvas.captureStream(fps);
      const rec = new MediaRecorder(stream, { mimeType: mime });
      const chunks: Blob[] = [];
      rec.ondataavailable = (e) => chunks.push(e.data);
      const stopped = new Promise<void>((r) => (rec.onstop = () => r()));
      rec.start();
      anim.current = { t: 0, playing: true };
      root.current.invalidate();
      await new Promise((r) => setTimeout(r, DURATION * 1000 + 300));
      rec.stop();
      await stopped;
      stream.getTracks().forEach((tr) => tr.stop());
      webm = chunks.reduce((s, c) => s + c.size, 0);
    }
    anim.current = { t: DURATION, playing: false };
    root.current.invalidate();
    setDelivery({
      canvas: `${canvas.width} x ${canvas.height} px`,
      frames,
      webpSequenceKB: seq / 1024,
      posterWebpKB: posterWebp / 1024,
      posterJpegKB: posterJpeg / 1024,
      webmKB: webm === null ? null : webm / 1024,
      webmMime: mime,
    });
    setBusy(null);
  };

  const kb = (x: number) => `${x.toFixed(0)} KB`;
  const ms = (x: number) => `${x.toFixed(1)} ms`;

  return (
    <div className={styles.scene}>
      <div
        className={styles.stage}
        role="img"
        aria-label="Rendered test article: a carbon fibre wing element with endplates, revealed from drafting lines. Not a car. Drag or use the arrow keys to turn it."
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
          if (e.key === "ArrowLeft") rotate(-0.08);
          if (e.key === "ArrowRight") rotate(0.08);
        }}
      >
        <Canvas
          frameloop="demand"
          dpr={[1, 2]}
          camera={{ position: [1.55, 0.9, -2.35], fov: 30, near: 0.05, far: 20 }}
          gl={{ antialias: true, powerPreference: "high-performance" }}
          onCreated={onCreated}
        >
          <Article rig={rig} level={level} advance={advance} yaw={yaw} onBuilt={onBuilt} />
        </Canvas>
      </div>

      <div className={styles.controls} role="group" aria-label="Prototype controls">
        <button type="button" onClick={replay} disabled={!!busy}>
          Replay
        </button>
        <label>
          <span>Mesh density</span>
          <select value={level} onChange={(e) => setLevel(Number(e.target.value))} disabled={!!busy}>
            {RESOLUTIONS.map((r, i) => (
              <option key={r.label} value={i}>
                {r.label}
              </option>
            ))}
          </select>
        </label>
        <button type="button" onClick={runBench} disabled={!!busy}>
          Run frame-time benchmark
        </button>
        <button type="button" onClick={runDelivery} disabled={!!busy}>
          Measure pre-rendered delivery
        </button>
        <span className={styles.busy} aria-live="polite">
          {busy ? `${busy}...` : reduced ? "Reduced motion: final frame shown, no reveal." : ""}
        </span>
      </div>

      <dl className={styles.stats} data-testid="car-stats">
        <div>
          <dt>GPU (WebGL renderer)</dt>
          <dd data-testid="gpu">{gpu}</dd>
        </div>
        <div>
          <dt>Triangles</dt>
          <dd>{built ? built.triangles.toLocaleString("en-GB") : "..."}</dd>
        </div>
        <div>
          <dt>Mesh build</dt>
          <dd>{built ? ms(built.buildMs) : "..."}</dd>
        </div>
        <div>
          <dt>Canvas</dt>
          <dd>{canvasSize}</dd>
        </div>
      </dl>

      {bench && (
        <div className={styles.tableWrap}>
          <table className={styles.table} data-testid="bench">
            <caption>Render time per frame, GPU-synchronised (90 frames, final state, turning)</caption>
            <thead>
              <tr>
                <th scope="col">Density</th>
                <th scope="col">Triangles</th>
                <th scope="col">Mesh build</th>
                <th scope="col">Median</th>
                <th scope="col">95th percentile</th>
                <th scope="col">Worst</th>
              </tr>
            </thead>
            <tbody>
              {bench.map((r) => (
                <tr key={r.label}>
                  <th scope="row">{r.label}</th>
                  <td>{r.triangles.toLocaleString("en-GB")}</td>
                  <td>{ms(r.buildMs)}</td>
                  <td>{ms(r.p50)}</td>
                  <td>{ms(r.p95)}</td>
                  <td>{ms(r.max)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {delivery && (
        <div className={styles.tableWrap}>
          <table className={styles.table} data-testid="delivery">
            <caption>
              Pre-rendered delivery of the same {DURATION} s reveal at {delivery.canvas}
            </caption>
            <tbody>
              <tr>
                <th scope="row">WebP sequence ({delivery.frames} frames, 30 fps, q 0.8)</th>
                <td>{kb(delivery.webpSequenceKB)}</td>
              </tr>
              <tr>
                <th scope="row">WebM, browser MediaRecorder ({delivery.webmMime ?? "unsupported"})</th>
                <td>{delivery.webmKB === null ? "n/a" : kb(delivery.webmKB)}</td>
              </tr>
              <tr>
                <th scope="row">Poster frame, WebP q 0.8</th>
                <td>{kb(delivery.posterWebpKB)}</td>
              </tr>
              <tr>
                <th scope="row">Poster frame, JPEG q 0.82</th>
                <td>{kb(delivery.posterJpegKB)}</td>
              </tr>
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
