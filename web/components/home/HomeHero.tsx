"use client";

/**
 * Integrated cinematic homepage hero (M10 Stage 2d, revised in Stage 2e).
 *
 * Full screen, no navigation bar. Sequence, first visit in a browser session
 * (wall-clock seconds; H = end of the hold, c = car clock, played at 1/CAR_PACE):
 *   A  0.00-3.01  the approved corner-to-APEX reveal, large and centred (lab/mark/reveal),
 *                 at 1/LOGO_PACE of its lab speed, with no scene work running
 *      hold       the finished mark stays centred and still while the scene mounts and
 *                 compiles; after WAIT_LIMIT the poster takes the stage instead
 *   B  H+0-4.4    (c 0-3.7) the mark rises to its place at the top of the screen (the
 *                 brand anchor); blueprint grid, exploded section drawing, docking,
 *                 drawing to primer to carbon, inside an inset drawing sheet that opens
 *   C  H+3.6-8.4  (c 3.0-7.0) one slow push-in that comes to rest on a low side
 *                 close-up of the cockpit, sidepod and engine cover; one reflection
 *                 pass crosses the carbon
 *   D             rest: "Scroll to continue"; the car breathes in a slow light drift
 *                 (none under reduced motion). Scrolling brings the two destination panels up over the pinned
 *                 scene while the camera eases a little back (ZRK: the object stays alive
 *                 while the information arrives; under reduced motion it holds its frame).
 *   E             (Stage 2f) the research statement takes the full screen: the panels
 *                 leave upwards, the car settles further back under a deeper veil, its
 *                 blueprint floor returns and a drafting sheet draws over it (Pragen
 *                 Hatlen's drawing and material, in reverse); the attribution line ends
 *                 the page inside the same pinned scene.
 *
 * Rules (docs/m10/stage-2-homepage-plan.md, section 2):
 * - The destination links are server-rendered and usable from the first frame.
 * - Any key, a click on the stage, a wheel or a touch scroll resolves the intro at once;
 *   the page always scrolls normally.
 * - It plays once per browser session; later visits and reduced motion open settled.
 * - Without WebGL, or if the scene is not ready in time, the stage shows a poster
 *   rendered from this scene's own resting frame.
 */
import { useGSAP } from "@gsap/react";
import gsap from "gsap";
import dynamic from "next/dynamic";
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, type MouseEvent, type ReactNode } from "react";
import { addReveal, REVEAL_DURATION, RevealArt, setRevealFinal } from "@/lab/mark/reveal";
import {
  blendScript,
  fitScript,
  HOME_CHAPTERS,
  HOME_DURATION,
  homeScript,
  type Composition,
} from "@/lab/transition/homeScript";
// Types only: three.js and the car arrive with the lazily loaded scene chunk, never in the page bundle.
import type { RigData, Script, Snapshot } from "@/lab/transition/rig";
import { CHAPTERS as LAB_CHAPTERS, DURATION as LAB_DURATION } from "@/lab/transition/timeline";
import { Blueprint } from "./Blueprint";
import type { SceneApi } from "./HomeScene";
import styles from "./home.module.css";
import { INTRO_SESSION_KEY } from "./session";
import { attachSmoothWheel, type SmoothWheel } from "./smoothWheel";

gsap.registerPlugin(useGSAP);

const HomeScene = dynamic(() => import("./HomeScene"), { ssr: false });

/** Wall seconds per second of the approved reveal on this page (the lab page keeps 1). */
const LOGO_PACE = 1.18;
/** Wall seconds per second of car clock. */
const CAR_PACE = 1.2;
/**
 * The approved reveal plays first and alone: no scene work runs during it. The
 * finished mark then holds, centred and still, while the scene mounts and
 * compiles (the main-thread and GPU stalls land in a frame where nothing
 * moves); the handoff and the car start together as soon as it is ready.
 */
const HANDOFF_AT = REVEAL_DURATION * LOGO_PACE;
const CAR_AT = HANDOFF_AT;
/** The mark's rise from the centre to the top of the screen (wall seconds). */
const HANDOFF = 1.25;
/** Seconds to hold the finished mark for the scene before the poster takes the stage. */
const WAIT_LIMIT = 3.5;
/** A car-clock moment with every layer visible, for shader warm-up. */
const WARM_UP_C = 2.7;
const BLEND = 1.8;

type Phase = "intro" | "build" | "settled";
type Motion = "running" | "reduced";

type HomeInfo = {
  phase: Phase;
  mode: "play" | "settled";
  use3D: boolean;
  ready: boolean;
  poster: boolean;
  carClock: number;
  chapter: string;
  motion: Motion;
  /** The idle light drift is rendering frames. */
  drifting: boolean;
  /** A sidepod wordmark decal exists (it must not, since Stage 2e). */
  decal: boolean;
  snapshot: Snapshot | null;
  timings: SceneApi["timings"] | null;
  workerMs: number | null;
  composition: Composition;
  marks: Record<string, number>;
  /** Master time (seconds from the intro start) at which the car clock starts. */
  carAt: number;
  /** Wall seconds per car-clock second: master time T = carAt + c * carPace. */
  carPace: number;
};

declare global {
  interface Window {
    __apexHome?: {
      info: () => HomeInfo;
      /** Evidence capture: pause everything and show master time T (seconds from the start). */
      seek: (T: number) => void;
      skip: () => void;
      fullBuild: () => void;
      replay: () => void;
    };
  }
}

/**
 * A cheap capability check. Creating a probe context costs about 0.65 s of
 * main-thread wait on the GPU process (measured), inside hydration, just as the
 * reveal starts; the real context is created later, during the hold, and a
 * failure there falls back to the poster (HomeScene's boundary calls onError).
 */
function webgl2(): boolean {
  return typeof window.WebGL2RenderingContext === "function";
}

/** The car's light answering a woken destination: machined silver for Trackside, porcelain for the Research Lab. */
const TONES: Record<string, string> = { trackside: "#c6c9cf", research: "#f5f1eb" };

export function HomeHero({ children }: { children: ReactNode }) {
  const home = useRef<HTMLDivElement>(null);
  const hero = useRef<HTMLElement>(null);
  const stage = useRef<HTMLDivElement>(null);
  const canvasWrap = useRef<HTMLDivElement>(null);
  const poster = useRef<HTMLImageElement>(null);
  const frame = useRef<HTMLDivElement>(null);
  const titleBlock = useRef<HTMLDivElement>(null);
  const markWrap = useRef<HTMLSpanElement>(null);

  const [phase, setPhase] = useState<Phase>("settled");
  const [data, setData] = useState<RigData | null>(null);
  const [use3D, setUse3D] = useState(false);
  /** Opens once the reveal has played (or at once when there is no intro): the scene mounts only then. */
  const [mountGate, setMountGate] = useState(false);

  // Mutable sequence state shared by the timeline callbacks (no React re-renders per frame).
  const s = useRef({
    mode: "settled" as "play" | "settled",
    decided: false,
    /** Set by the mount cleanup; cleared by a remount in the same commit (Strict Mode). */
    leaving: false,
    /** The page was hidden and shown again (the route is kept in an <Activity>, see mount). */
    returned: false,
    phase: "settled" as Phase,
    reduced: false,
    api: null as SceneApi | null,
    intro: null as gsap.core.Timeline | null,
    car: null as gsap.core.Timeline | null,
    build: null as gsap.core.Timeline | null,
    reachedCar: false,
    carStarted: false,
    poster: false,
    carClock: 0,
    chapter: "",
    rest: null as { script: Script; t: number } | null,
    drift: 0,
    /** performance.now() of the last car frame: the drift skips a tick that scrolling already drew. */
    drawnAt: 0,
    /** A scroll frame is queued: it draws the car, so the drift does not draw that frame too. */
    scrollPending: false,
    driftOn: false,
    visible: true,
    waitCall: null as gsap.core.Tween | null,
    snapshot: null as Snapshot | null,
    workerMs: null as number | null,
    /** performance.now() marks for the evidence record. */
    marks: {} as Record<string, number>,
  });
  const compRef = useRef<Composition>({ shiftY: 0, scroll: 0, statement: 0 });
  const use3DRef = useRef(false);
  const wheel = useRef<SmoothWheel | null>(null);
  const homeSeq = useRef<Script | null>(null);
  /** The content that scrolls up over the pinned scene (destinations, statement, footer). */
  const after = useRef<HTMLDivElement>(null);

  /* ------------------------------------------------------------ helpers --- */

  const setIntroAttr = (v: "play" | "settled") => {
    document.documentElement.dataset.intro = v;
  };

  // Route marker for page-level rules (app/globals.css: the scene runs under the fixed header).
  // Set before paint, on client navigations too; removed when Next hides the page after a
  // navigation, which a :has() rule on main could not see.
  useLayoutEffect(() => {
    const html = document.documentElement;
    html.dataset.homePage = "";
    return () => {
      delete html.dataset.homePage;
    };
  }, []);

  /**
   * The sequence's current chapter, kept for the test and evidence hooks only. Since the
   * owner's corrections of 10 December 2026 no phase label is drawn on the stage.
   */
  const setReadout = useCallback((text: string) => {
    s.current.chapter = text;
  }, []);

  const renderCar = useCallback((script: Script, t: number) => {
    const st = s.current;
    if (!st.api) return;
    st.snapshot = st.api.render(script, t);
    st.drawnAt = performance.now();
  }, []);

  /** The car sits in the band between the settled mark and the bottom of the screen. */
  const measure = useCallback(() => {
    const st = stage.current?.getBoundingClientRect();
    const tb = titleBlock.current?.getBoundingClientRect();
    if (!st || !tb || st.height === 0) return;
    const top = tb.bottom - st.top;
    compRef.current.shiftY = (top + st.height) / 2 / st.height - 0.5;
  }, []);

  /* --------------------------------------------------------------- drift --- */

  const stopDrift = useCallback(() => {
    const st = s.current;
    if (st.drift) cancelAnimationFrame(st.drift);
    st.drift = 0;
  }, []);

  const startDrift = useCallback(() => {
    const st = s.current;
    if (st.drift || !st.driftOn || st.reduced || !st.visible || document.hidden) return;
    if (!st.api || !st.rest) return;
    const mood = st.api.rig.mood;
    const start = performance.now();
    const loop = (now: number) => {
      st.drift = requestAnimationFrame(loop);
      // About 30 fps (every other frame at 60 Hz), one cadence shared with the scroll handler's
      // car frames (drawnAt), so scrolling never adds frames to it.
      if (st.scrollPending || performance.now() - st.drawnAt < 28) return;
      const sec = (now - start) / 1000;
      const w = (2 * Math.PI) / 24; // one 24 s cycle
      mood.keyAz = 0.22 * Math.sin(w * sec);
      mood.envOffset = 0.07 * Math.sin(w * sec * 0.5);
      if (st.rest) renderCar(st.rest.script, st.rest.t);
    };
    st.drift = requestAnimationFrame(loop);
  }, [renderCar]);

  /* ------------------------------------------------------------ settling --- */

  const showCanvas = useCallback((duration: number) => {
    gsap.to(canvasWrap.current, { opacity: 1, duration, ease: "none", overwrite: true });
    gsap.to(poster.current, { opacity: 0, duration, ease: "none", overwrite: true });
  }, []);

  /**
   * Open the scene's mount gate after the next paint. Mounting assembles the rig and
   * creates the WebGL context on the main thread (about 0.3 s); opened in the same update
   * as a skip, it held back the frame that answers the key or click (Event Timing,
   * Stage 2f: 300 to 390 ms from input to paint, nearly all presentation delay).
   */
  const openGateAfterPaint = useCallback(() => {
    requestAnimationFrame(() => setTimeout(() => setMountGate(true), 0));
  }, []);

  const settle = useCallback(() => {
    const st = s.current;
    st.phase = "settled";
    st.marks.settled ??= performance.now();
    openGateAfterPaint();
    setPhase("settled");
    setIntroAttr("settled");
    setReadout("");
    gsap.set(stage.current, { "--inset": 0 });
    gsap.set(frame.current, { opacity: 0 });
    if (st.api && homeSeq.current) {
      st.rest = { script: homeSeq.current, t: HOME_DURATION };
      if (!st.build) renderCar(st.rest.script, st.rest.t);
      showCanvas(st.poster ? 0.6 : 0.2);
    } else {
      // Poster stays until (if ever) the scene is ready.
      gsap.to(poster.current, { opacity: 1, duration: 0.6, ease: "none", overwrite: true });
    }
    st.driftOn = true;
    startDrift();
  }, [openGateAfterPaint, renderCar, setReadout, showCanvas, startDrift]);

  const posterPath = useCallback(() => {
    const st = s.current;
    st.poster = true;
    gsap.to(poster.current, { opacity: 1, duration: 0.8, ease: "none", overwrite: true });
    gsap.to(frame.current, { opacity: 0, duration: 0.4, ease: "none" });
    gsap.to(stage.current, { "--inset": 0, duration: 0.8, ease: "power2.inOut" });
    setReadout("");
    if (st.phase === "intro") settle();
  }, [setReadout, settle]);

  /* ------------------------------------------------------------ car clock --- */

  const startCar = useCallback(() => {
    const st = s.current;
    if (st.carStarted || !st.api || !homeSeq.current) return;
    st.carStarted = true;
    st.marks.carStart ??= performance.now();
    st.waitCall?.kill();
    if (st.intro?.paused() && st.phase === "intro") st.intro.play();
    const seq = homeSeq.current;
    const proxy = {
      get c() {
        return st.carClock;
      },
      set c(v: number) {
        st.carClock = v;
        renderCar(seq, v);
        const ch = HOME_CHAPTERS[seq.channels(v).chapter];
        setReadout(v >= HOME_DURATION ? "" : `${ch.number}  ${ch.title}`);
      },
    };
    // Authored in car-clock seconds and played at 1/CAR_PACE: one more deliberate tempo
    // for the whole choreography, with every relationship inside it unchanged.
    const car = gsap.timeline({ onComplete: settle });
    car.fromTo(proxy, { c: 0 }, { c: HOME_DURATION, duration: HOME_DURATION, ease: "none" }, 0);
    car.fromTo(canvasWrap.current, { opacity: 0 }, { opacity: 1, duration: 0.3, ease: "none" }, 0);
    // The drawing sheet (Forge's inset frame) opens to full bleed as the carbon arrives.
    car.fromTo(frame.current, { opacity: 0 }, { opacity: 1, duration: 0.35, ease: "none" }, 0);
    car.fromTo(stage.current, { "--inset": 1 }, { "--inset": 0, duration: 1.3, ease: "power2.inOut" }, 2.4);
    car.to(frame.current, { opacity: 0, duration: 1.1, ease: "power1.in" }, 2.6);
    car.timeScale(1 / CAR_PACE);
    st.car = car;
  }, [renderCar, setReadout, settle]);

  /* --------------------------------------------------------------- intro --- */

  const placeMarkCentre = useCallback(() => {
    const wrap = markWrap.current;
    const st = stage.current;
    if (!wrap || !st) return;
    gsap.set(wrap, { clearProps: "transform" });
    const m = wrap.getBoundingClientRect();
    const r = st.getBoundingClientRect();
    // The approved centred size gives the 540-unit reveal frame 62 % of the stage (at most 940 px).
    // Since the M10 visual refinement the wrap is the 500-unit mark itself (home.module.css), so
    // the mark is sized as 500/540 of that, which keeps the approved size exactly.
    const targetW = Math.min(r.width * 0.62, 940) * (500 / 540);
    const scale = targetW / m.width;
    gsap.set(wrap, {
      x: r.left + r.width / 2 - (m.left + m.width / 2),
      y: r.top + r.height * 0.47 - (m.top + m.height / 2),
      scale,
      transformOrigin: "50% 50%",
    });
  }, []);

  const startIntro = useCallback(() => {
    const st = s.current;
    const scope = markWrap.current;
    if (!scope) return;
    stopDrift();
    st.intro?.kill();
    st.car?.kill();
    st.build?.kill();
    st.build = null;
    st.phase = "intro";
    st.reachedCar = false;
    st.carStarted = false;
    st.carClock = 0;
    setPhase("intro");
    setIntroAttr("play");
    if (st.api) {
      st.api.rig.mood.keyAz = 0;
      st.api.rig.mood.envOffset = 0;
    }
    gsap.set(canvasWrap.current, { opacity: 0 });
    gsap.set(poster.current, { opacity: 0 });
    gsap.set(stage.current, { "--inset": 1 });
    gsap.set(frame.current, { opacity: 0 });
    placeMarkCentre();

    const intro = gsap.timeline();
    // The approved reveal, unchanged inside, at a slightly slower tempo on this page.
    const reveal = gsap.timeline();
    addReveal(scope, reveal, 0);
    reveal.timeScale(1 / LOGO_PACE);
    intro.add(reveal, 0);
    // Added before the handoff so a hold pauses the timeline before the mark moves.
    intro.call(
      () => {
        st.reachedCar = true;
        if (!use3DRef.current) {
          posterPath();
          return;
        }
        if (st.api) {
          startCar();
          return;
        }
        intro.pause();
        st.marks.hold ??= performance.now();
        setMountGate(true);
        st.waitCall = gsap.delayedCall(WAIT_LIMIT, () => {
          if (st.carStarted) return;
          posterPath();
          if (st.phase === "intro") intro.play();
        });
      },
      [],
      CAR_AT,
    );
    intro.to(markWrap.current, { x: 0, y: 0, scale: 1, duration: HANDOFF, ease: "power3.inOut" }, HANDOFF_AT);
    st.intro = intro;
    st.marks.introStart ??= performance.now();
    home.current?.removeAttribute("data-pending");
  }, [placeMarkCentre, posterPath, startCar, stopDrift]);

  const skip = useCallback(() => {
    const st = s.current;
    if (st.phase === "settled") return;
    if (st.phase === "build") {
      st.build?.progress(1);
      return;
    }
    st.waitCall?.kill();
    // Jump to the end without firing the hold callback (it would pause the timeline
    // before the handoff renders); the car or the poster is started here instead.
    st.intro?.progress(1, true);
    if (!st.carStarted) {
      if (st.api) startCar();
      else posterPath();
    }
    st.car?.progress(1);
    if ((st.phase as Phase) !== "settled") settle();
    // Soften the cut: the stage comes back up over 250 ms.
    gsap.fromTo(stage.current, { opacity: 0.35 }, { opacity: 1, duration: 0.25, ease: "power1.out" });
  }, [posterPath, settle, startCar]);

  const fullBuild = useCallback(() => {
    const st = s.current;
    if (!st.api || !homeSeq.current) return;
    stopDrift();
    st.intro?.progress(1, true);
    st.car?.progress(1);
    st.phase = "build";
    setPhase("build");
    const mood = st.api.rig.mood;
    mood.keyAz = 0;
    mood.envOffset = 0;
    const lab = fitScript(st.api.labScript);
    const blend = blendScript(lab, LAB_DURATION, homeSeq.current, HOME_DURATION, BLEND);
    const clock = { t: 0 };
    const proxyLab = {
      get t() {
        return clock.t;
      },
      set t(v: number) {
        clock.t = v;
        renderCar(lab, v);
        const ch = LAB_CHAPTERS[lab.channels(v).chapter];
        setReadout(`${ch.number}  ${ch.title}`);
      },
    };
    const proxyBlend = {
      get t() {
        return clock.t;
      },
      set t(v: number) {
        clock.t = v;
        renderCar(blend, v);
      },
    };
    const tl = gsap.timeline({
      onComplete: () => {
        st.build = null;
        settle();
      },
    });
    tl.fromTo(stage.current, { opacity: 0.35 }, { opacity: 1, duration: 0.3, ease: "power1.out" }, 0);
    tl.fromTo(proxyLab, { t: 0 }, { t: LAB_DURATION, duration: LAB_DURATION, ease: "none" }, 0);
    tl.call(() => setReadout(""), [], LAB_DURATION);
    tl.fromTo(proxyBlend, { t: 0 }, { t: BLEND, duration: BLEND, ease: "none" }, LAB_DURATION);
    st.build = tl;
  }, [renderCar, setReadout, settle, stopDrift]);

  /** "Scroll to continue": the destinations, smoothly unless motion is reduced. */
  const toDestinations = useCallback((e: MouseEvent<HTMLAnchorElement>) => {
    const target = document.getElementById("destinations");
    if (!target) return;
    e.preventDefault();
    const top = target.getBoundingClientRect().top + window.scrollY;
    if (wheel.current) wheel.current.glideTo(top);
    else window.scrollTo({ top, behavior: s.current.reduced ? "auto" : "smooth" });
    target.querySelector<HTMLAnchorElement>("a[href]")?.focus({ preventScroll: true });
  }, []);

  /* -------------------------------------------------------- scene ready --- */

  const onSceneReady = useCallback(
    (api: SceneApi) => {
      const st = s.current;
      st.api = api;
      st.marks.sceneReady ??= performance.now();
      homeSeq.current = homeScript(api.rig.decal, compRef.current);
      measure();
      if (st.phase === "intro") {
        if (st.reachedCar && !st.carStarted && !st.poster) startCar();
        else if (st.poster) {
          renderCar(homeSeq.current, HOME_DURATION);
        }
      } else if (st.phase === "settled") {
        st.rest = { script: homeSeq.current, t: HOME_DURATION };
        renderCar(st.rest.script, st.rest.t);
        showCanvas(st.poster || st.mode === "settled" ? 0.2 : 0.4);
        startDrift();
      }
    },
    [measure, renderCar, showCanvas, startCar, startDrift],
  );

  /**
   * The scene could not start, or its context was lost later. Either way the poster
   * takes the stage for the rest of the visit, in whatever phase the page is in.
   */
  const onSceneError = useCallback(
    (message: string) => {
      console.warn("APEX home scene unavailable:", message);
      use3DRef.current = false;
      setUse3D(false);
      const st = s.current;
      const hadScene = Boolean(st.api);
      st.api = null;
      st.rest = null;
      stopDrift();
      if (st.phase === "intro" && st.reachedCar && !st.carStarted) {
        posterPath();
        return;
      }
      if (!hadScene) return; // still in the logo reveal: the hold falls back to the poster
      st.car?.kill();
      st.build?.kill();
      st.build = null;
      st.intro?.progress(1, true);
      posterPath();
      if (st.phase !== "settled") settle();
    },
    [posterPath, settle, stopDrift],
  );

  /* ------------------------------------------------------------- mount --- */

  useGSAP(
    () => {
      const st = s.current;
      const html = document.documentElement;
      st.leaving = false;
      st.reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      // Reduced motion: scrolling fades the page's veils and the floor grid but never moves the camera.
      compRef.current.still = st.reduced;
      // With cacheComponents, Next keeps this route in a hidden <Activity> while the visitor
      // is elsewhere: effects are cleaned up on hide and run again on return, with refs (and
      // the live scene) intact. A return is always settled; the intro played already.
      if (st.returned) st.mode = "settled";
      // Decided once: Strict Mode remounts must not re-read an attribute the intro itself changes.
      // The session flag is read as well: a client-side return to "/" (browser back) does not
      // run the pre-paint script again, so the attribute alone could still say "play".
      if (!st.decided) {
        st.decided = true;
        let seen = false;
        try {
          seen = sessionStorage.getItem(INTRO_SESSION_KEY) !== null;
        } catch {
          /* storage unavailable: the attribute decides */
        }
        st.mode = html.dataset.intro === "play" && !st.reduced && !seen ? "play" : "settled";
      }
      // The poster is hidden during the intro, so the browser would decode it only when a skip
      // or a fallback first shows it, inside that frame. Decode it now, off the main thread.
      poster.current?.decode().catch(() => {
        /* not loaded yet or not decodable: it decodes when shown */
      });
      const nav = navigator as Navigator & { deviceMemory?: number; connection?: { saveData?: boolean } };
      const capable =
        webgl2() && !nav.connection?.saveData && (nav.deviceMemory === undefined || nav.deviceMemory >= 4);
      use3DRef.current = capable;
      setUse3D(capable);
      measure();

      if (st.mode === "play") {
        try {
          sessionStorage.setItem(INTRO_SESSION_KEY, "seen");
        } catch {
          /* private mode: the intro may play again, which is harmless */
        }
        startIntro();
      } else {
        setRevealFinal(markWrap.current!);
        gsap.set(markWrap.current, { clearProps: "transform" });
        home.current?.removeAttribute("data-pending");
        if (st.api && homeSeq.current) {
          // A return to a live scene: settle onto the resting frame (the intro may have been
          // left mid-flight), with the canvas over the poster.
          settle();
        } else {
          setIntroAttr("settled");
          gsap.set(stage.current, { "--inset": 0 });
          gsap.set(poster.current, { opacity: 1 });
          st.phase = "settled";
          st.driftOn = true;
          setMountGate(true);
        }
      }
      return () => {
        st.intro?.kill();
        st.car?.kill();
        st.build?.kill();
        st.waitCall?.kill();
        stopDrift();
        // Leaving mid-intro must not leave "play" behind for the next client-side visit.
        setIntroAttr("settled");
        // A remount in the same commit (Strict Mode) clears this before the microtask runs.
        st.leaving = true;
        queueMicrotask(() => {
          if (st.leaving) st.returned = true;
        });
      };
    },
    { scope: home },
  );

  // Rig data from the worker (main-thread fallback if a worker cannot start). No
  // branding: since Stage 2e the car carries no wordmark; the mark lives at the top.
  useEffect(() => {
    if (!use3D || data) return;
    let cancelled = false;
    let worker: Worker | null = null;
    const fallback = () => {
      // Off the critical path: after the logo has played.
      setTimeout(async () => {
        if (cancelled) return;
        const { computeRigData } = await import("@/lab/transition/rig");
        const t0 = performance.now();
        const d = computeRigData({ branding: false });
        s.current.workerMs = performance.now() - t0;
        if (!cancelled) setData(d);
      }, 3000);
    };
    try {
      worker = new Worker(new URL("../../lab/transition/rig.worker.ts", import.meta.url), { type: "module" });
      worker.onmessage = (e: MessageEvent<{ data?: RigData; ms?: number; error?: string }>) => {
        if (cancelled) return;
        if (e.data.data) {
          s.current.workerMs = e.data.ms ?? null;
          performance.mark("apex:data");
          setData(e.data.data);
        } else fallback();
        worker?.terminate();
      };
      worker.onerror = () => {
        worker?.terminate();
        fallback();
      };
      worker.postMessage({ branding: false });
    } catch {
      fallback();
    }
    return () => {
      cancelled = true;
      worker?.terminate();
    };
  }, [use3D, data]);

  // Layout, scroll and visibility: the composition band, the scroll-linked rest frame,
  // the destination panels' entrance, and pausing whatever cannot be seen.
  useEffect(() => {
    const st = s.current;
    const root = home.current;
    if (!root) return;
    const statement = root.querySelector<HTMLElement>("[data-statement]");
    const ro = new ResizeObserver(() => {
      measure();
      if (st.phase === "settled" && st.rest && !st.drift) renderCar(st.rest.script, st.rest.t);
    });
    if (hero.current) ro.observe(hero.current);

    let raf = 0;
    /**
     * Car frames while scrolling share the drift's cadence (about 30 fps). The page itself
     * scrolls on the compositor over the pinned scene at the display rate; redrawing the car on
     * every scrolled frame was measured to halve that rate (a full-screen PBR frame costs more
     * than one 60 Hz frame of GPU time). A frame skipped by the cadence is drawn as soon as the
     * cadence allows (by the drift if it runs, otherwise here), so the last position is always drawn.
     */
    let owed = 0;
    const canDraw = () => st.visible && st.phase === "settled" && Boolean(st.rest);
    const drawCar = () => {
      owed = 0;
      if (!canDraw() || !st.rest) return;
      if (performance.now() - st.drawnAt < 28) {
        if (!st.drift) owed = requestAnimationFrame(drawCar);
        return;
      }
      renderCar(st.rest.script, st.rest.t);
    };
    const onScroll = () => {
      if (raf) return;
      st.scrollPending = true;
      raf = requestAnimationFrame(() => {
        raf = 0;
        st.scrollPending = false;
        // Hidden (the route is kept in an <Activity> while the visitor is elsewhere): no layout.
        if (root.offsetParent === null && getComputedStyle(root).display === "none") return;
        const p = Math.min(1, Math.max(0, window.scrollY / Math.max(1, window.innerHeight)));
        root.style.setProperty("--scroll", p.toFixed(4));
        // Faded scene chrome stops taking clicks (it stays focusable and reappears when focused).
        root.toggleAttribute("data-scrolled", p > 0.15);
        // Statement progress: 0 while its top is below the fold, 1 once it fills the screen
        // (or, if it is shorter than the window, as on phones where svh < innerHeight, at the end).
        const vh = Math.max(1, window.innerHeight);
        let q = 0;
        if (statement) {
          const r = statement.getBoundingClientRect();
          q = Math.min(1, Math.max(0, (vh - r.top) / Math.max(1, Math.min(vh, r.height))));
        }
        root.style.setProperty("--q", q.toFixed(4));
        const comp = compRef.current;
        // Held still (reduced motion), the frame changes with the statement's floor grid only.
        const changed = (!comp.still && Math.abs(p - comp.scroll) > 1e-4) || Math.abs(q - comp.statement) > 1e-4;
        comp.scroll = p;
        comp.statement = q;
        if (changed && !owed) drawCar();
      });
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    // Damped wheel scrolling (smoothWheel.ts); reduced motion keeps the browser's own.
    if (!st.reduced) wheel.current = attachSmoothWheel();
    // A resize moves the statement relative to the fold without a scroll event.
    window.addEventListener("resize", onScroll, { passive: true });

    // The pinned scene stays in view for the whole page; render only while any of it shows.
    const seen = new IntersectionObserver(([e]) => {
      if (st.visible === e.isIntersecting) return;
      st.visible = e.isIntersecting;
      if (st.visible) startDrift();
      else stopDrift();
    });
    if (hero.current) seen.observe(hero.current);

    // The destinations enter once, as they come into view.
    const panels = root.querySelectorAll<HTMLElement>("[data-panel]");
    const io = new IntersectionObserver(
      (entries) => {
        for (const e of entries) {
          if (e.isIntersecting) {
            e.target.setAttribute("data-in", "");
            io.unobserve(e.target);
          }
        }
      },
      // Bounds include the lowered entry offset, so trigger on the top edge, not an area fraction.
      { rootMargin: "0px 0px -8% 0px", threshold: 0 },
    );
    panels.forEach((p) => io.observe(p));

    const onVisibility = () => {
      if (document.hidden) stopDrift();
      else startDrift();
    };
    document.addEventListener("visibilitychange", onVisibility);
    return () => {
      ro.disconnect();
      io.disconnect();
      seen.disconnect();
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
      wheel.current?.destroy();
      wheel.current = null;
      if (raf) cancelAnimationFrame(raf);
      if (owed) cancelAnimationFrame(owed);
      document.removeEventListener("visibilitychange", onVisibility);
      stopDrift();
    };
  }, [measure, renderCar, startDrift, stopDrift]);

  /*
   * Keyboard focus is never hidden (WCAG 2.4.11). The prompt and the controls are pinned with the
   * scene, under the content that scrolls up over it, and to the browser a pinned element is always
   * on screen, so focus reaching one (Shift+Tab back from the destinations) never scrolled it into
   * view: it stayed under the panels, the statement or the footer. When that content covers the
   * focused control, the page scrolls back just far enough for it to clear the control and its
   * focus ring, as the browser does for any element out of view. Pointer focus is left alone.
   * On phones the control sits closer than RING to the scene's foot, so that is the very top of
   * the page (the target is clamped to 0, which at the top is no scroll at all).
   */
  useEffect(() => {
    const scene = hero.current;
    if (!scene) return;
    const RING = 8; // the 2 px focus ring, its 2 px offset, and a little air
    const onFocus = (e: FocusEvent) => {
      const el = e.target;
      const content = after.current;
      if (!(el instanceof HTMLElement) || !content || !el.matches(":focus-visible")) return;
      const over = el.getBoundingClientRect().bottom + RING - content.getBoundingClientRect().top;
      if (over <= 0) return;
      const top = Math.max(0, window.scrollY - over);
      if (wheel.current) wheel.current.glideTo(top);
      else window.scrollTo({ top, behavior: s.current.reduced ? "auto" : "smooth" });
    };
    scene.addEventListener("focusin", onFocus);
    return () => scene.removeEventListener("focusin", onFocus);
  }, []);

  // Interruption: any key, a click on the stage, a wheel or a touch scroll resolves the intro.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (["Shift", "Control", "Alt", "Meta"].includes(e.key)) return;
      if (s.current.phase !== "settled") skip();
    };
    const onScroll = () => {
      if (s.current.phase === "intro") skip();
    };
    window.addEventListener("keydown", onKey);
    window.addEventListener("wheel", onScroll, { passive: true });
    window.addEventListener("touchmove", onScroll, { passive: true });
    return () => {
      window.removeEventListener("keydown", onKey);
      window.removeEventListener("wheel", onScroll);
      window.removeEventListener("touchmove", onScroll);
    };
  }, [skip]);

  // Destination tactility (Huyml): the car's light answers the hovered or focused destination.
  useEffect(() => {
    const root = home.current;
    if (!root) return;
    const tint = (tone: string | null) => {
      const api = s.current.api;
      if (!api) return;
      const mood = api.rig.mood;
      if (tone) mood.tint.set(TONES[tone] ?? "#ffffff");
      gsap.to(mood, {
        tintAmount: tone ? 0.55 : 0,
        duration: 0.35,
        ease: "power2.out",
        overwrite: true,
        onUpdate: () => {
          if (!s.current.drift) api.rerender();
        },
      });
    };
    const toneOf = (t: EventTarget | null) =>
      (t instanceof Element ? t.closest("a[data-tone]")?.getAttribute("data-tone") : null) ?? null;
    let current: string | null = null;
    const over = (e: Event) => {
      const tone = toneOf(e.target);
      if (tone !== current) {
        current = tone;
        tint(tone);
      }
    };
    root.addEventListener("pointerover", over);
    root.addEventListener("focusin", over);
    root.addEventListener("pointerleave", over);
    return () => {
      root.removeEventListener("pointerover", over);
      root.removeEventListener("focusin", over);
      root.removeEventListener("pointerleave", over);
    };
  }, []);

  // Test and evidence hooks.
  useEffect(() => {
    window.__apexHome = {
      info: () => {
        const st = s.current;
        return {
          phase: st.phase,
          mode: st.mode,
          use3D: use3DRef.current,
          ready: Boolean(st.api),
          poster: st.poster,
          carClock: st.carClock,
          chapter: st.chapter,
          motion: st.reduced ? "reduced" : "running",
          drifting: Boolean(st.drift),
          decal: Boolean(st.api?.rig.decal),
          snapshot: st.snapshot,
          timings: st.api?.timings ?? null,
          workerMs: st.workerMs,
          composition: { ...compRef.current },
          marks: { ...st.marks },
          carAt: CAR_AT,
          carPace: CAR_PACE,
        };
      },
      seek: (T: number) => {
        const st = s.current;
        stopDrift();
        st.driftOn = false;
        if (st.phase === "settled" || !st.intro) startIntro();
        st.waitCall?.kill();
        st.intro?.pause().seek(Math.min(T, st.intro.duration()));
        if (T >= CAR_AT) {
          if (!st.carStarted) startCar();
          st.car?.pause().seek((T - CAR_AT) / CAR_PACE);
        } else {
          st.car?.pause().seek(0);
          gsap.set(canvasWrap.current, { opacity: 0 });
          setReadout("");
        }
        setIntroAttr((T - CAR_AT) / CAR_PACE >= HOME_DURATION ? "settled" : "play");
      },
      skip,
      fullBuild,
      replay: startIntro,
    };
    return () => {
      delete window.__apexHome;
    };
  }, [fullBuild, setReadout, skip, startCar, startIntro, stopDrift]);

  const warmUp = useMemo(
    () => ({ script: homeScript(data?.decal ?? null, { shiftY: 0, scroll: 0, statement: 0 }), t: WARM_UP_C }),
    [data],
  );
  const sceneReadyToMount = use3D && data && mountGate;

  return (
    <div ref={home} className={styles.home} data-home="" data-pending="">
      {/*
       * The settled mark lives in its own pinned layer, above the content that scrolls over
       * the scene: a sticky element is always a stacking context, so nothing inside the
       * pinned scene below can rise above the panels or the statement.
       */}
      <div className={styles.markLayer}>
        <div ref={titleBlock} className={styles.titleBlock}>
          <h1 id="landing-title" className={styles.title}>
            <span ref={markWrap} className={styles.markWrap}>
              <RevealArt id="home-mark" className={styles.mark} title="APEX" />
            </span>
          </h1>
        </div>
      </div>

      <section ref={hero} className={styles.hero} aria-labelledby="landing-title">
        <div
          ref={stage}
          className={styles.stage}
          role="img"
          aria-label="An original, illustrative 2026-regulation Formula 1 car, assembled from its engineering drawing into carbon fibre, seen in a low side close-up of its cockpit, sidepod and engine cover."
          data-testid="home-stage"
          onPointerDown={() => {
            if (s.current.phase !== "settled") skip();
          }}
        >
          {/* A pre-rendered frame of this scene, swapped per layout. */}
          <picture>
            <source media="(max-width: 52rem)" srcSet="/home/poster-tall.webp" />
            <img ref={poster} className={styles.poster} src="/home/poster-wide.webp" alt="" decoding="async" />
          </picture>
          <div ref={canvasWrap} className={styles.canvas}>
            {sceneReadyToMount ? (
              <HomeScene data={data} warmUp={warmUp} maxDpr={1.75} onReady={onSceneReady} onError={onSceneError} />
            ) : null}
          </div>
          <div ref={frame} className={styles.frame} aria-hidden="true">
            <span className={styles.tick} data-c="tl" />
            <span className={styles.tick} data-c="tr" />
            <span className={styles.tick} data-c="bl" />
            <span className={styles.tick} data-c="br" />
          </div>
          <div className={styles.scrim} aria-hidden="true" />
          <Blueprint />
        </div>

        <a href="#destinations" className={styles.prompt} onClick={toDestinations} data-testid="home-prompt">
          <span>Scroll to continue</span>
          <span className={styles.promptLine} aria-hidden="true" />
        </a>

        {/* Server-rendered settled; on a first visit data-intro="play" hides them until hydration. */}
        <div className={styles.controls} role="group" aria-label="Homepage animation">
          {phase === "settled" ? (
            use3D ? (
              <button type="button" onClick={fullBuild} data-when="settled">
                Watch the full build
              </button>
            ) : null
          ) : (
            <button type="button" onClick={skip}>
              {phase === "build" ? "Skip build" : "Skip intro"}
            </button>
          )}
        </div>
      </section>

      <div ref={after} className={styles.after}>
        {children}
      </div>
    </div>
  );
}
