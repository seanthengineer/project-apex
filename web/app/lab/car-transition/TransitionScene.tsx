"use client";

/**
 * Engineering-to-carbon car transition: LAB PROTOTYPE (M10 Stage 2), not production.
 *
 * One GSAP timeline tweens a single clock through a setter (as the logo reveal
 * does), so seek(), progress() and reverse playback all land on the same frame.
 * The setter calls rig.apply(t), which positions the camera, the exploded
 * components, the drawing fronts, the material sweeps and the studio light,
 * then asks React Three Fiber for one frame (frameloop="demand"). Overlay text
 * changes only when a chapter or a docking state changes.
 */
import { useGSAP } from "@gsap/react";
import { Canvas, type RootState } from "@react-three/fiber";
import gsap from "gsap";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import * as THREE from "three";
import { studioEnvironment } from "@/lab/car2026/materials";
import { HERO_VIEW, TONE_EXPOSURE } from "@/lab/car2026/stage";
import { createRig, type Snapshot } from "@/lab/transition/rig";
import { CHAPTERS, channelsAt, DURATION, span } from "@/lab/transition/timeline";
import controls from "../logo/logo.module.css";
import styles from "./transition.module.css";

gsap.registerPlugin(useGSAP);

type Info = Snapshot & {
  mode: "full" | "reduced";
  playing: boolean;
  duration: number;
  triangles: number;
  pieces: number;
  dims: { lengthMm: number; widthMm: number; heightMm: number; wheelbaseMm: number };
  checks: { name: string; worstMm: number; vertices: number }[];
  stats: { pieces: number; sections: number; segments: number; envelopeSegments: number; drawingMs: number };
  hero: { pos: number[]; target: number[]; fov: number };
};

declare global {
  interface Window {
    __apexTransition?: {
      ready: boolean;
      seek: (t: number) => void;
      play: () => void;
      info: () => Info;
    };
  }
}

const CHECK_LABELS: Record<string, string> = {
  body: "Nose and chassis",
  fw: "Front wing profiles",
  sidepod: "Sidepods and engine cover",
  airbox: "Engine cover spine",
  tail: "Tail",
  rw: "Rear wing profiles",
  "within-width": "Half-width 950 mm",
};

const fmt = (n: number) => Math.round(n).toLocaleString("en-GB");

/** A time at which every layer is visible at once (mid-sweep, scan plane and shadow on). */
const WARM_UP_T = 8.3;

export default function TransitionScene() {
  const [rig] = useState(createRig);
  const root = useRef<RootState | null>(null);
  const stage = useRef<HTMLDivElement>(null);
  const tRef = useRef(0);
  const snap = useRef<Snapshot | null>(null);
  const tlRef = useRef<gsap.core.Timeline | null>(null);
  const labels = useRef<(HTMLSpanElement | null)[]>([]);
  const bars = useRef<(HTMLSpanElement | null)[]>([]);
  const range = useRef<HTMLInputElement>(null);
  const clock = useRef<HTMLOutputElement>(null);
  const slug = useRef<HTMLDivElement>(null);
  const pendingPlay = useRef(false);
  const [ready, setReady] = useState(false);
  const [chapter, setChapter] = useState(0);
  const [docked, setDocked] = useState("");
  const [playing, setPlaying] = useState(false);
  const [mode, setMode] = useState<"full" | "reduced">("full");
  const [forceReduced, setForceReduced] = useState(false);
  const [speed, setSpeed] = useState(1);

  // Dispose GPU resources on a real unmount (not the Strict Mode test unmount).
  const alive = useRef(true);
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
      setTimeout(() => {
        if (!alive.current) rig.dispose();
      }, 0);
    };
  }, [rig]);

  const render = useCallback(
    (t: number) => {
      tRef.current = t;
      if (range.current) range.current.value = String(t / DURATION);
      if (clock.current) clock.current.textContent = `${t.toFixed(2)} s`;
      CHAPTERS.forEach((c, i) => {
        const end = CHAPTERS[i + 1]?.start ?? DURATION;
        const el = bars.current[i];
        if (el) el.style.transform = `scaleX(${span(t, c.start, end).toFixed(4)})`;
      });
      const s = root.current;
      if (!s) return;
      const camera = s.camera as THREE.PerspectiveCamera;
      const shot = rig.apply(t, camera, s.scene);
      snap.current = shot;
      const { width, height } = s.get().size;
      const ch = channelsAt(t);
      const opacity = ch.labels;
      if (slug.current) slug.current.style.opacity = ch.slug.toFixed(3);
      const v = new THREE.Vector3();
      rig.anchors.forEach((a, i) => {
        const el = labels.current[i];
        if (!el) return;
        v.copy(a.at).project(camera);
        const onScreen = v.z < 1 && Math.abs(v.x) < 1.1 && Math.abs(v.y) < 1.1;
        el.style.transform = `translate(${(((v.x + 1) / 2) * width).toFixed(1)}px, ${(((1 - v.y) / 2) * height).toFixed(1)}px) translate(-50%, -50%)`;
        // Never exactly 0 while on screen: a label kept painted at 0.001 is already
        // rasterised when it fades in (its first paint cost one 70-80 ms frame).
        el.style.opacity = onScreen ? Math.max(0.001, opacity).toFixed(3) : "0";
      });
      setChapter(shot.chapter);
      setDocked(
        Object.entries(rig.checkDockTimes)
          .filter(([, at]) => t >= at)
          .map(([k]) => k)
          .join(","),
      );
      s.invalidate();
    },
    [rig],
  );

  useGSAP(
    () => {
      const proxy = {
        get t() {
          return tRef.current;
        },
        set t(v: number) {
          render(v);
        },
      };
      const mm = gsap.matchMedia();
      mm.add(
        { reduce: "(prefers-reduced-motion: reduce)", full: "(prefers-reduced-motion: no-preference)" },
        (ctx) => {
          const reduced = forceReduced || Boolean(ctx.conditions?.reduce);
          setMode(reduced ? "reduced" : "full");
          const tl = gsap.timeline({ paused: true, onComplete: () => setPlaying(false) });
          tl.fromTo(proxy, { t: 0 }, { t: DURATION, duration: DURATION, ease: "none" });
          tl.timeScale(speed);
          tlRef.current = tl;
          if (reduced) {
            // Designed reduced-motion state: the finished car. Chapters jump between stills.
            tl.progress(1);
            setPlaying(false);
            pendingPlay.current = false;
          } else {
            tl.progress(0);
            pendingPlay.current = true;
            if (root.current) {
              pendingPlay.current = false;
              tl.play();
              setPlaying(true);
            }
          }
          return () => {
            tl.kill();
            tlRef.current = null;
          };
        },
      );
      return () => mm.revert();
    },
    { dependencies: [forceReduced, render], revertOnUpdate: true },
  );

  useEffect(() => {
    tlRef.current?.timeScale(speed);
  }, [speed]);

  useEffect(() => {
    const el = stage.current;
    if (!el) return;
    const ro = new ResizeObserver(() => requestAnimationFrame(() => render(tRef.current)));
    ro.observe(el);
    return () => ro.disconnect();
  }, [render]);

  const onCreated = useCallback(
    (state: RootState) => {
      root.current = state;
      const { gl, scene } = state;
      gl.localClippingEnabled = true;
      gl.toneMapping = THREE.ACESFilmicToneMapping;
      gl.toneMappingExposure = TONE_EXPOSURE;
      const pmrem = new THREE.PMREMGenerator(gl);
      scene.environment = pmrem.fromScene(studioEnvironment(), 0.02).texture;
      pmrem.dispose();
      // Warm-up: draw one frame with every layer visible (drawing, primer, carbon,
      // scan plane, shadows) so all shader programs compile now, not mid-sequence.
      // The browser presents only the last frame drawn in this task, so it is never seen.
      rig.apply(WARM_UP_T, state.camera as THREE.PerspectiveCamera, scene);
      gl.render(scene, state.camera);
      render(tRef.current);
      setReady(true);
      if (pendingPlay.current && tlRef.current) {
        pendingPlay.current = false;
        tlRef.current.play();
        setPlaying(true);
      }
    },
    [render, rig],
  );

  const pause = () => {
    tlRef.current?.pause();
    setPlaying(false);
  };
  const play = useCallback(() => {
    const tl = tlRef.current;
    if (!tl) return;
    if (tl.progress() >= 1) tl.restart();
    else tl.play();
    setPlaying(true);
  }, []);
  const seek = useCallback((t: number) => {
    const tl = tlRef.current;
    if (!tl) return;
    tl.pause();
    tl.seek(t);
    setPlaying(false);
  }, []);
  const goToChapter = (i: number) => {
    const tl = tlRef.current;
    if (!tl) return;
    if (mode === "reduced") {
      seek(CHAPTERS[i].still);
    } else {
      tl.seek(CHAPTERS[i].start);
      if (!tl.isActive()) play();
    }
  };

  useEffect(() => {
    window.__apexTransition = {
      ready,
      seek,
      play,
      info: () => {
        const tl = tlRef.current;
        return {
          ...(snap.current as Snapshot),
          mode,
          playing: Boolean(tl?.isActive()),
          duration: DURATION,
          triangles: rig.built.triangles,
          pieces: rig.pieces.length,
          dims: rig.built.dims,
          checks: rig.built.checks.map(({ name, worstMm, vertices }) => ({ name, worstMm, vertices })),
          stats: rig.stats,
          hero: { pos: [...HERO_VIEW.pos], target: [...HERO_VIEW.target], fov: HERO_VIEW.fov },
        };
      },
    };
  }, [mode, play, ready, rig, seek]);

  const dockedSet = useMemo(() => new Set(docked.split(",").filter(Boolean)), [docked]);
  const { lengthMm, widthMm, heightMm } = rig.built.dims;
  const panels: { lede: string; rows: [string, string][] }[] = [
    {
      lede: "The legal volumes of the FIA 2026 Technical Regulations, Section C, Issue 21. The rules define these volumes, not the car.",
      rows: [
        ["Wheelbase", "3,400 mm, C2.3.3"],
        ["Half-width", "950 mm, C2.3.1"],
        ["Volume edges", fmt(rig.stats.envelopeSegments)],
      ],
    },
    {
      lede: "Each component is drawn from its own surfaces: a section every 60 mm and every crease sharper than 40 degrees.",
      rows: [
        ["Components", fmt(rig.stats.pieces)],
        ["Line segments", fmt(rig.stats.segments)],
        ["Computed in", `${fmt(rig.stats.drawingMs)} ms`],
      ],
    },
    {
      lede: "Components dock into the volumes, largest structure first. Each check reports once its parts are in place.",
      rows: rig.built.checks.map((c) => [
        CHECK_LABELS[c.name] ?? c.name,
        dockedSet.has(c.name) ? `${c.worstMm.toFixed(1)} mm over` : "docking",
      ]),
    },
    {
      lede: "Drawing to primer to carbon, nose to tail. The studio light rises with the material.",
      rows: [
        ["Primer", "neutral grey satin"],
        ["Carbon", "procedural twill, 62.5 mm tile"],
        ["Bodywork", "graphite-navy satin"],
      ],
    },
    {
      lede: "One reflection pass, then the approved hero frame. Original and unbranded.",
      rows: [
        ["Triangles", fmt(rig.built.triangles)],
        ["Length, width, height", `${(lengthMm / 1000).toFixed(2)} x ${(widthMm / 1000).toFixed(2)} x ${(heightMm / 1000).toFixed(2)} m`],
        ["Livery", "none"],
      ],
    },
  ];
  const current = CHAPTERS[chapter];

  return (
    <div className={styles.transition}>
      <div className={styles.frame}>
        <div
          ref={stage}
          className={styles.stage}
          data-testid="transition-stage"
          data-chapter={current.id}
          role="img"
          aria-label={`Engineering-to-carbon transition of the original 2026 car. Chapter ${current.number}, ${current.title}. Press Escape to skip to the finished car, Space to play or pause.`}
          tabIndex={0}
          onKeyDown={(e) => {
            if (e.key === "Escape") seek(DURATION);
            if (e.key === " ") {
              e.preventDefault();
              if (playing) pause();
              else play();
            }
          }}
        >
          <Canvas
            frameloop="demand"
            dpr={[1, 2]}
            shadows="soft"
            camera={{ position: HERO_VIEW.pos, fov: HERO_VIEW.fov, near: 0.1, far: 60 }}
            gl={{ antialias: true, powerPreference: "high-performance" }}
            onCreated={onCreated}
          >
            <primitive object={rig.root} />
          </Canvas>
          <div className={styles.labels} aria-hidden="true">
            {rig.anchors.map((a, i) => (
              <span
                key={a.id}
                ref={(el) => {
                  labels.current[i] = el;
                }}
                className={styles.label}
                data-anchor={a.id}
              >
                {a.text}
              </span>
            ))}
          </div>
          <div ref={slug} className={styles.slugWrap} aria-hidden="true">
            <p className={styles.slug} key={current.id}>
              <span className={styles.number}>{current.number}</span>
              <span>{current.title}</span>
            </p>
          </div>
        </div>

        <div className={styles.caption} data-testid="transition-caption">
          <p className={styles.lede}>{panels[chapter].lede}</p>
          <dl className={styles.data}>
            {panels[chapter].rows.map(([k, v]) => (
              <div key={k} data-docked={chapter === 2 ? String(!v.startsWith("docking")) : undefined}>
                <dt>{k}</dt>
                <dd>{v}</dd>
              </div>
            ))}
          </dl>
        </div>
      </div>

      <ol className={styles.rail} aria-label="Chapters">
        {CHAPTERS.map((c, i) => (
          <li key={c.id}>
            <button
              type="button"
              aria-label={`Chapter ${c.number}, ${c.title}`}
              aria-current={i === chapter ? "step" : undefined}
              onClick={() => goToChapter(i)}
            >
              <span className={styles.railNumber}>{c.number}</span>
              <span>{c.title}</span>
              <span className={styles.track} aria-hidden="true">
                <span
                  ref={(el) => {
                    bars.current[i] = el;
                  }}
                  className={styles.bar}
                />
              </span>
            </button>
          </li>
        ))}
      </ol>

      <div className={controls.controls} role="group" aria-label="Playback">
        <button type="button" onClick={playing ? pause : play} disabled={!ready}>
          {playing ? "Pause" : "Play"}
        </button>
        <button
          type="button"
          onClick={() => {
            seek(0);
            play();
          }}
          disabled={!ready}
        >
          Replay
        </button>
        <label className={controls.scrub}>
          <span>Scrub</span>
          <input
            ref={range}
            type="range"
            min={0}
            max={1}
            step={0.0005}
            defaultValue={0}
            onInput={(e) => seek(Number((e.target as HTMLInputElement).value) * DURATION)}
          />
        </label>
        <output ref={clock} className={controls.clock} aria-live="off">
          0.00 s
        </output>
        <label className={controls.select}>
          <span>Speed</span>
          <select value={speed} onChange={(e) => setSpeed(Number(e.target.value))}>
            <option value={1}>1×</option>
            <option value={0.5}>0.5×</option>
            <option value={0.25}>0.25×</option>
          </select>
        </label>
        <label className={controls.check}>
          <input type="checkbox" checked={forceReduced} onChange={(e) => setForceReduced(e.target.checked)} />
          <span>Preview reduced motion</span>
        </label>
        <p className={controls.mode} data-testid="transition-mode">
          Mode:{" "}
          {mode === "reduced"
            ? "reduced motion (finished car; chapters jump between stills)"
            : `full sequence, ${DURATION} s`}
        </p>
      </div>
    </div>
  );
}
