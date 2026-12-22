"use client";

/**
 * Integrated cinematic homepage hero (Blender Production Assets).
 *
 * Sequence on first visit in a browser session (non-reduced-motion):
 *   A  0.00-3.01s  Approved corner-to-APEX logo reveal, centred.
 *   B  3.01s+      Mark rises to the header slot while the 2.25 s technical
 *                  blueprint opening <video> autoplays (muted, playsInline) and
 *                  the first 24 scroll-sequence frames preload.
 *   C  Handoff     Final video frame (Blender Frame 54) is pixel-identical to
 *                  scrollSequence frame_0001.webp: <canvas> reveals underneath
 *                  before <video> hides for a zero-flash handoff.
 *   D  Settled     Scroll-controlled 154-frame sequence (blueprint -> exploded
 *                  3D -> mechanical convergence -> unmaterialised wireframe ->
 *                  satin-silver carbon scan plane -> studio hero reveal),
 *                  smoothly reversible in both scroll directions.
 *
 * Preserves:
 * - Immediate accessibility of Trackside & Research Lab destinations
 * - Keyboard/pointer/scroll skip at any time
 * - Reduced-motion static final hero fallback
 * - Transparent compositing (mix-blend-mode: lighten) over #0B0B0B grain
 */
import { useGSAP } from "@gsap/react";
import gsap from "gsap";
import { useCallback, useEffect, useLayoutEffect, useRef, useState, type MouseEvent, type ReactNode } from "react";
import { addReveal, REVEAL_DURATION, RevealArt, setRevealFinal } from "@/lab/mark/reveal";
import { Blueprint } from "./Blueprint";
import {
  CAR_ASSETS,
  carStageForProgress,
  MOBILE_MEDIA_QUERY,
  resolveRenderBudget,
  useAssetVariant,
  type AssetVariant,
} from "./assetManifest";
import { drawCoverFrame, FrameSequenceLoader, type FrameSequenceStats } from "./frameSequence";
import styles from "./home.module.css";
import { INTRO_SESSION_KEY } from "./session";
import { attachSmoothWheel, type SmoothWheel } from "./smoothWheel";

gsap.registerPlugin(useGSAP);

/** Wall seconds per second of the approved reveal on this page. */
const LOGO_PACE = 1.18;
const HANDOFF_AT = REVEAL_DURATION * LOGO_PACE;
const CAR_AT = HANDOFF_AT;
/** The mark's rise from the centre to the top of the screen (wall seconds). */
const HANDOFF = 1.25;
/** Full build playback duration (154 frames @ 24 fps). */
const FULL_BUILD_DURATION = CAR_ASSETS.scrollFrameCount / CAR_ASSETS.introFps;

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
  drifting: boolean;
  decal: boolean;
  variant: AssetVariant;
  frameIndex: number;
  frameStats: FrameSequenceStats | null;
  composition: { shiftY: number; scroll: number; statement: number };
  marks: Record<string, number>;
  carAt: number;
  carPace: number;
};

declare global {
  interface Window {
    __apexHome?: {
      info: () => HomeInfo;
      seek: (T: number) => void;
      skip: () => void;
      fullBuild: () => void;
      replay: () => void;
    };
  }
}

export function HomeHero({ children }: { children: ReactNode }) {
  const home = useRef<HTMLDivElement>(null);
  const hero = useRef<HTMLElement>(null);
  const stage = useRef<HTMLDivElement>(null);
  const canvasWrap = useRef<HTMLDivElement>(null);
  const canvasEl = useRef<HTMLCanvasElement>(null);
  const introVideo = useRef<HTMLVideoElement>(null);
  const poster = useRef<HTMLImageElement>(null);
  const frame = useRef<HTMLDivElement>(null);
  const markWrap = useRef<SpanElementOrNull>(null);
  const after = useRef<HTMLDivElement>(null);

  const [phase, setPhase] = useState<Phase>("settled");
  const variant = useAssetVariant();

  const s = useRef({
    mode: "settled" as "play" | "settled",
    decided: false,
    leaving: false,
    returned: false,
    phase: "settled" as Phase,
    reduced: false,
    variant: "desktop" as AssetVariant,
    intro: null as gsap.core.Timeline | null,
    build: null as gsap.core.Timeline | null,
    waitCall: null as gsap.core.Tween | null,
    carStarted: false,
    ready: false,
    poster: false,
    carClock: 0,
    frameIndex: 0,
    lastDrawnIndex: -1,
    chapter: "",
    visible: true,
    loader: null as FrameSequenceLoader | null,
    handoffImg: null as HTMLImageElement | null,
    marks: {} as Record<string, number>,
  });

  const compRef = useRef({ shiftY: 0, scroll: 0, statement: 0 });
  const wheel = useRef<SmoothWheel | null>(null);
  const redrawRaf = useRef(0);
  const ctxRef = useRef<{ canvas: HTMLCanvasElement; ctx: CanvasRenderingContext2D } | null>(null);

  const setIntroAttr = (v: "play" | "settled") => {
    document.documentElement.dataset.intro = v;
  };

  useLayoutEffect(() => {
    const html = document.documentElement;
    html.dataset.homePage = "";
    return () => {
      delete html.dataset.homePage;
    };
  }, []);

  const syncCanvasSize = useCallback(() => {
    const canvas = canvasEl.current;
    const wrap = canvasWrap.current;
    if (!canvas || !wrap) return false;
    const rect = wrap.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) return false;
    const srcMax = CAR_ASSETS.intro[s.current.variant];
    const budget = resolveRenderBudget();
    const dpr = Math.min(window.devicePixelRatio || 1, budget.sceneDprCap);
    const w = Math.min(srcMax.width, Math.round(rect.width * dpr));
    const h = Math.min(srcMax.height, Math.round(rect.height * dpr));
    if (canvas.width !== w || canvas.height !== h) {
      canvas.width = w;
      canvas.height = h;
      s.current.lastDrawnIndex = -1;
    }
    return true;
  }, []);

  const drawFrameIndex = useCallback(
    (index0: number, force = false) => {
      const st = s.current;
      const canvas = canvasEl.current;
      if (!canvas) return;
      if (canvas.width === 0 || canvas.height === 0) {
        if (!syncCanvasSize()) return;
      }
      let cachedCtx = ctxRef.current;
      if (!cachedCtx || cachedCtx.canvas !== canvas) {
        const created = canvas.getContext("2d", { alpha: false }) ?? canvas.getContext("2d");
        if (!created) return;
        cachedCtx = { canvas, ctx: created };
        ctxRef.current = cachedCtx;
      }
      const ctx = cachedCtx.ctx;

      const clamped = Math.min(CAR_ASSETS.scrollFrameCount - 1, Math.max(0, Math.round(index0)));
      const best = st.loader?.getBestFrame(clamped);

      if (best) {
        if (!force && st.lastDrawnIndex === best.index) return;
        drawCoverFrame(ctx, canvas.width, canvas.height, best.frame, false);
        st.lastDrawnIndex = best.index;
        st.ready = true;
        return;
      }

      // Fallback to handoff poster while frame_0001 finishes decoding (zero blank frame)
      if (st.handoffImg && st.handoffImg.complete && st.handoffImg.naturalWidth > 0) {
        drawCoverFrame(ctx, canvas.width, canvas.height, st.handoffImg, false);
        st.ready = true;
      }
    },
    [syncCanvasSize],
  );

  const scheduleDraw = useCallback(
    (index0: number) => {
      if (redrawRaf.current) return;
      redrawRaf.current = requestAnimationFrame(() => {
        redrawRaf.current = 0;
        drawFrameIndex(index0, true);
      });
    },
    [drawFrameIndex],
  );

  const currentScrollProgress = useCallback(() => {
    const maxScroll = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
    return Math.min(1, Math.max(0, window.scrollY / maxScroll));
  }, []);

  const showCanvasOverVideo = useCallback(
    (fadeSec = 0.25) => {
      const st = s.current;
      const p = st.phase === "build" ? st.carClock / FULL_BUILD_DURATION : currentScrollProgress();
      const idx = Math.min(153, Math.max(0, Math.round(p * 153)));
      st.frameIndex = idx;
      st.loader?.setTarget(idx);
      drawFrameIndex(idx, true);

      gsap.set(canvasWrap.current, { opacity: 1 });
      if (introVideo.current) {
        introVideo.current.pause();
        gsap.to(introVideo.current, { opacity: 0, duration: fadeSec, ease: "none", overwrite: true });
      }
      gsap.to(poster.current, { opacity: 0, duration: fadeSec, ease: "none", overwrite: true });
    },
    [currentScrollProgress, drawFrameIndex],
  );

  const settle = useCallback(() => {
    const st = s.current;
    st.phase = "settled";
    st.marks.settled ??= performance.now();
    st.waitCall?.kill();
    setPhase("settled");
    setIntroAttr("settled");
    gsap.set(stage.current, { "--inset": 0 });
    gsap.set(frame.current, { opacity: 0 });

    if (st.reduced) {
      st.poster = true;
      gsap.set(poster.current, { opacity: 1 });
      gsap.set(canvasWrap.current, { opacity: 0 });
      if (introVideo.current) gsap.set(introVideo.current, { opacity: 0 });
      st.chapter = "";
    } else {
      st.poster = false;
      showCanvasOverVideo(0.2);
      st.chapter = carStageForProgress(currentScrollProgress());
    }
  }, [currentScrollProgress, showCanvasOverVideo]);

  const startCarIntroVideo = useCallback(() => {
    const st = s.current;
    if (st.carStarted || st.reduced) return;
    st.carStarted = true;
    st.marks.carStart ??= performance.now();
    st.waitCall?.kill();

    // Preload the first 24 scroll-sequence frames during the 2.25s blueprint intro
    st.loader?.preloadRange(0, CAR_ASSETS.introPreloadCount - 1);

    const video = introVideo.current;
    if (!video) {
      settle();
      return;
    }

    gsap.set(stage.current, { "--inset": 0 });
    gsap.to(frame.current, { opacity: 0, duration: 0.4, ease: "none" });
    gsap.set(video, { opacity: 1 });
    video.currentTime = 0;

    // Failsafe in case autoplay is blocked or video stalls
    st.waitCall = gsap.delayedCall(CAR_ASSETS.introDurationSec + 0.6, () => {
      if (s.current.phase === "intro") settle();
    });

    const playPromise = video.play();
    if (playPromise && typeof playPromise.catch === "function") {
      playPromise.catch(() => {
        if (s.current.phase === "intro") settle();
      });
    }
  }, [settle]);

  const placeMarkCentre = useCallback(() => {
    const wrap = markWrap.current;
    const st = stage.current;
    if (!wrap || !st) return;
    gsap.set(wrap, { clearProps: "transform" });
    const m = wrap.getBoundingClientRect();
    const r = st.getBoundingClientRect();
    const targetW = Math.min(r.width * 0.62, 940) * (500 / 540);
    const scale = targetW / Math.max(1, m.width);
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
    st.intro?.kill();
    st.build?.kill();
    st.waitCall?.kill();
    st.build = null;
    st.phase = "intro";
    st.carStarted = false;
    st.carClock = 0;
    st.frameIndex = 0;
    setPhase("intro");
    setIntroAttr("play");

    gsap.set(canvasWrap.current, { opacity: 0 });
    gsap.set(poster.current, { opacity: 0 });
    if (introVideo.current) {
      introVideo.current.pause();
      if (introVideo.current.preload !== "auto") {
        introVideo.current.preload = "auto";
        introVideo.current.load();
      }
      gsap.set(introVideo.current, { opacity: 0 });
    }
    gsap.set(stage.current, { "--inset": 1 });
    gsap.set(frame.current, { opacity: 0 });
    placeMarkCentre();

    // Warm frame 0 + handoff poster immediately
    st.loader?.setTarget(0);

    const intro = gsap.timeline();
    const reveal = gsap.timeline();
    addReveal(scope, reveal, 0);
    reveal.timeScale(1 / LOGO_PACE);
    intro.add(reveal, 0);
    intro.call(() => startCarIntroVideo(), [], CAR_AT);
    intro.to(markWrap.current, { x: 0, y: 0, scale: 1, duration: HANDOFF, ease: "power3.inOut" }, HANDOFF_AT);
    st.intro = intro;
    st.marks.introStart ??= performance.now();
    home.current?.removeAttribute("data-pending");
  }, [placeMarkCentre, startCarIntroVideo]);

  const skip = useCallback(() => {
    const st = s.current;
    if (st.phase === "settled") return;
    if (st.phase === "build") {
      st.build?.progress(1);
      return;
    }
    st.waitCall?.kill();
    st.intro?.progress(1, true);
    if ((st.phase as Phase) !== "settled") settle();
    gsap.fromTo(stage.current, { opacity: 0.35 }, { opacity: 1, duration: 0.25, ease: "power1.out" });
  }, [settle]);

  const fullBuild = useCallback(() => {
    const st = s.current;
    if (st.reduced) return;
    st.intro?.progress(1, true);
    st.build?.kill();
    st.phase = "build";
    setPhase("build");
    gsap.set(canvasWrap.current, { opacity: 1 });
    if (introVideo.current) gsap.set(introVideo.current, { opacity: 0 });

    const clock = { p: 0 };
    const tl = gsap.timeline({
      onComplete: () => {
        st.build = null;
        settle();
      },
    });
    tl.fromTo(
      clock,
      { p: 0 },
      {
        p: 1,
        duration: FULL_BUILD_DURATION,
        ease: "none",
        onUpdate: () => {
          st.carClock = clock.p * FULL_BUILD_DURATION;
          const idx = Math.min(153, Math.max(0, Math.round(clock.p * 153)));
          st.frameIndex = idx;
          st.chapter = carStageForProgress(clock.p);
          st.loader?.setTarget(idx);
          drawFrameIndex(idx);
        },
      },
      0,
    );
    st.build = tl;
  }, [drawFrameIndex, settle]);

  const toDestinations = useCallback((e: MouseEvent<HTMLAnchorElement>) => {
    const target = document.getElementById("destinations");
    if (!target) return;
    e.preventDefault();
    const top = target.getBoundingClientRect().top + window.scrollY;
    if (wheel.current) wheel.current.glideTo(top);
    else window.scrollTo({ top, behavior: s.current.reduced ? "auto" : "smooth" });
    target.querySelector<HTMLAnchorElement>("a[href]")?.focus({ preventScroll: true });
  }, []);

  // Keep mutable variant ref synced and re-draw when viewport switches desktop <-> mobile
  useEffect(() => {
    const st = s.current;
    if (st.variant !== variant) {
      st.variant = variant;
      if (st.handoffImg) {
        st.handoffImg.src = CAR_ASSETS.intro[variant].handoffPoster;
      }
      syncCanvasSize();
      if (!st.reduced && st.phase === "settled") {
        st.loader?.setTarget(st.frameIndex);
        drawFrameIndex(st.frameIndex, true);
      }
    }
  }, [variant, drawFrameIndex, syncCanvasSize]);

  // Initialize progressive FrameSequenceLoader & handoff poster
  useEffect(() => {
    const st = s.current;
    const budget = resolveRenderBudget();
    const activeVariant = st.variant;

    const handoffImg = new Image();
    handoffImg.decoding = "async";
    handoffImg.src = CAR_ASSETS.intro[activeVariant].handoffPoster;
    st.handoffImg = handoffImg;

    const loader = new FrameSequenceLoader({
      frameCount: CAR_ASSETS.scrollFrameCount,
      urlForIndex: (idx) => CAR_ASSETS.scrollFrameUrl(st.variant, idx),
      maxCached: budget.carMaxCached,
      concurrency: budget.concurrency,
      anchorCount: activeVariant === "mobile" ? 8 : 10,
      prefetchBlobs: !st.reduced && budget.prefetchBlobs,
      onFrameReady: (readyIdx) => {
        if (st.phase === "settled" || st.phase === "build") {
          const curDist = st.lastDrawnIndex < 0 ? Infinity : Math.abs(st.lastDrawnIndex - st.frameIndex);
          if (Math.abs(readyIdx - st.frameIndex) < curDist) {
            scheduleDraw(st.frameIndex);
          }
        }
      },
    });
    st.loader = loader;

    if (!st.reduced) {
      const p = currentScrollProgress();
      const idx = Math.min(153, Math.max(0, Math.round(p * 153)));
      loader.setTarget(idx);
      if (st.mode === "settled") {
        loader.preloadRange(0, Math.min(12, Math.max(4, budget.carMaxCached - 10)));
        loader.preloadAnchors();
        drawFrameIndex(idx, true);
      }
    }

    return () => {
      if (redrawRaf.current) cancelAnimationFrame(redrawRaf.current);
      loader.dispose();
      st.loader = null;
    };
  }, [currentScrollProgress, drawFrameIndex, scheduleDraw]);

  // Mount & intro lifecycle
  useGSAP(
    () => {
      const st = s.current;
      const html = document.documentElement;
      st.leaving = false;
      st.reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      if (st.returned) st.mode = "settled";

      if (!st.decided) {
        st.decided = true;
        let seen = false;
        try {
          seen = sessionStorage.getItem(INTRO_SESSION_KEY) !== null;
        } catch {
          /* storage unavailable */
        }
        st.mode = html.dataset.intro === "play" && !st.reduced && !seen ? "play" : "settled";
      }

      poster.current?.decode().catch(() => {});

      if (st.mode === "play") {
        try {
          sessionStorage.setItem(INTRO_SESSION_KEY, "seen");
        } catch {
          /* private mode */
        }
        startIntro();
      } else {
        setRevealFinal(markWrap.current!);
        gsap.set(markWrap.current, { clearProps: "transform" });
        home.current?.removeAttribute("data-pending");
        settle();
      }

      return () => {
        st.intro?.kill();
        st.build?.kill();
        st.waitCall?.kill();
        setIntroAttr("settled");
        st.leaving = true;
        queueMicrotask(() => {
          if (st.leaving) st.returned = true;
        });
      };
    },
    { scope: home },
  );

  // Scroll, resize, destination intersection & visibility handling
  useEffect(() => {
    const st = s.current;
    const root = home.current;
    if (!root) return;
    st.visible = true;
    const statement = root.querySelector<HTMLElement>("[data-statement]");

    // Cache layout geometry outside the scroll hot path to avoid layout thrashing per frame.
    let vh = Math.max(1, window.innerHeight);
    let maxScroll = Math.max(1, document.documentElement.scrollHeight - vh);
    let statementDocTop = 0;
    let statementSpan = vh;
    let prevScrollStr = "";
    let prevQStr = "";
    let prevScrolled: boolean | null = null;
    let lastAppliedY = -1;

    const measureLayout = () => {
      vh = Math.max(1, window.innerHeight);
      maxScroll = Math.max(1, document.documentElement.scrollHeight - vh);
      if (statement) {
        const r = statement.getBoundingClientRect();
        statementDocTop = r.top + window.scrollY;
        statementSpan = Math.max(1, Math.min(vh, r.height));
      }
    };

    const applyScrollAt = (scrollY: number, force = false) => {
      if (!st.visible) return;
      if (!force && Math.abs(scrollY - lastAppliedY) < 0.05) return;
      lastAppliedY = scrollY;

      const heroP = Math.min(1, Math.max(0, scrollY / vh));
      let q = 0;
      if (statement) {
        const statementViewportTop = statementDocTop - scrollY;
        q = Math.min(1, Math.max(0, (vh - statementViewportTop) / statementSpan));
      }
      const fullP = Math.min(1, Math.max(0, scrollY / maxScroll));

      // All DOM writes happen together with zero interleaved layout reads, and only when changed.
      const scrollStr = heroP.toFixed(4);
      if (scrollStr !== prevScrollStr) {
        prevScrollStr = scrollStr;
        root.style.setProperty("--scroll", scrollStr);
      }
      const scrolled = heroP > 0.15;
      if (scrolled !== prevScrolled) {
        prevScrolled = scrolled;
        root.toggleAttribute("data-scrolled", scrolled);
      }
      const qStr = q.toFixed(4);
      if (qStr !== prevQStr) {
        prevQStr = qStr;
        root.style.setProperty("--q", qStr);
      }

      compRef.current.scroll = heroP;
      compRef.current.statement = q;

      if (!st.reduced && st.phase === "settled") {
        const idx = Math.min(153, Math.max(0, Math.round(fullP * 153)));
        st.frameIndex = idx;
        st.chapter = carStageForProgress(fullP);
        st.loader?.setTarget(idx);
        drawFrameIndex(idx);
      }
    };

    let raf = 0;
    let syncHandledY = -1;
    const onScroll = () => {
      // If smoothWheel already applied this exact position synchronously in this frame, skip scheduling a duplicate rAF.
      if (Math.abs(window.scrollY - syncHandledY) < 0.5) return;
      if (raf) return;
      raf = requestAnimationFrame(() => {
        raf = 0;
        applyScrollAt(window.scrollY);
      });
    };

    const onResize = () => {
      measureLayout();
      syncCanvasSize();
      if (!st.reduced && st.phase === "settled") {
        drawFrameIndex(st.frameIndex, true);
      }
      applyScrollAt(window.scrollY, true);
    };

    const ro = new ResizeObserver(onResize);
    if (hero.current) ro.observe(hero.current);
    if (after.current) ro.observe(after.current);

    measureLayout();
    applyScrollAt(window.scrollY, true);
    window.addEventListener("scroll", onScroll, { passive: true });
    if (!st.reduced) {
      wheel.current = attachSmoothWheel((y) => {
        syncHandledY = y;
        applyScrollAt(y);
      });
    }
    window.addEventListener("resize", onResize, { passive: true });
    window.addEventListener("orientationchange", onResize, { passive: true });
    const onVisibility = () => {
      if (document.hidden && introVideo.current && !introVideo.current.paused) {
        introVideo.current.pause();
      }
    };
    document.addEventListener("visibilitychange", onVisibility);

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
      { rootMargin: "0px 0px -8% 0px", threshold: 0 },
    );
    panels.forEach((p) => io.observe(p));

    return () => {
      st.visible = false;
      ro.disconnect();
      io.disconnect();
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onResize);
      window.removeEventListener("orientationchange", onResize);
      document.removeEventListener("visibilitychange", onVisibility);
      wheel.current?.destroy();
      wheel.current = null;
      if (raf) cancelAnimationFrame(raf);
    };
  }, [drawFrameIndex, syncCanvasSize]);

  // Keep keyboard focus visible over pinned stage (WCAG 2.4.11)
  useEffect(() => {
    const scene = hero.current;
    if (!scene) return;
    const RING = 8;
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

  // Interruption: any key, wheel, or touchmove resolves the intro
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

  // Expose test & evidence hooks
  useEffect(() => {
    window.__apexHome = {
      info: () => {
        const st = s.current;
        return {
          phase: st.phase,
          mode: st.mode,
          use3D: !st.reduced,
          ready: st.ready,
          poster: st.poster,
          carClock: st.carClock,
          chapter: st.chapter,
          motion: st.reduced ? "reduced" : "running",
          drifting: false,
          decal: false,
          variant: st.variant,
          frameIndex: st.frameIndex,
          frameStats: st.loader?.stats() ?? null,
          composition: { ...compRef.current },
          marks: { ...st.marks },
          carAt: CAR_AT,
          carPace: 1,
        };
      },
      seek: (T: number) => {
        const st = s.current;
        if (st.phase === "settled" || !st.intro) startIntro();
        st.waitCall?.kill();
        st.intro?.pause().seek(Math.min(T, st.intro.duration()));
        if (T >= CAR_AT) {
          const elapsed = Math.min(CAR_ASSETS.introDurationSec, T - CAR_AT);
          if (introVideo.current) {
            gsap.set(introVideo.current, { opacity: 1 });
            introVideo.current.currentTime = elapsed;
          }
        }
        setIntroAttr(T >= CAR_AT + CAR_ASSETS.introDurationSec ? "settled" : "play");
      },
      skip,
      fullBuild,
      replay: startIntro,
    };
    return () => {
      delete window.__apexHome;
    };
  }, [fullBuild, skip, startIntro]);

  const introAssets = CAR_ASSETS.intro[variant];

  return (
    <div ref={home} className={styles.home} data-home="" data-pending="">
      <div className={styles.markLayer}>
        <div className={styles.titleBlock}>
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
          aria-label="An original, illustrative Formula 1 car: technical blueprint opening followed by scroll-controlled 3D exploded assembly, carbon fibre materialisation and studio hero reveal."
          data-testid="home-stage"
          onPointerDown={() => {
            if (s.current.phase !== "settled") skip();
          }}
        >
          <picture>
            <source media={MOBILE_MEDIA_QUERY} srcSet={CAR_ASSETS.intro.mobile.heroFinalPoster} />
            <img
              ref={poster}
              className={styles.poster}
              src={CAR_ASSETS.intro.desktop.heroFinalPoster}
              alt=""
              decoding="async"
            />
          </picture>

          <video
            ref={introVideo}
            className={styles.introVideo}
            muted
            playsInline
            preload="none"
            poster={introAssets.startPoster}
            onEnded={() => {
              if (s.current.phase === "intro") settle();
            }}
            onError={() => {
              if (s.current.phase === "intro") settle();
            }}
            aria-hidden="true"
          >
            <source src={introAssets.webm} type="video/webm" />
            <source src={introAssets.mp4} type="video/mp4" />
          </video>

          <div ref={canvasWrap} className={styles.canvas}>
            <canvas ref={canvasEl} className={styles.canvasEl} />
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

        <div className={styles.controls} role="group" aria-label="Homepage animation">
          {phase === "settled" ? (
            <button type="button" onClick={fullBuild} data-when="settled">
              Watch the full build
            </button>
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

type SpanElementOrNull = HTMLSpanElement | null;
