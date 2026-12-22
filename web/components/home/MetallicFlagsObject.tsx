"use client";

import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import {
  FLAGS_ASSETS,
  resolveRenderBudget,
  supportsVp9AlphaVideo,
  useAssetVariant,
  useFlagsAssetVariant,
  useMediaQuery,
} from "./assetManifest";
import { drawContainFrame, FrameSequenceLoader } from "./frameSequence";
import { warmTracksideTransitionFrames } from "@/components/trackside/TracksideTransition";
import s from "./destinations.module.css";

export type FlagObjectState = "rest" | "hover" | "go";
type FlagRendererMode = "pending" | "video-alpha" | "canvas-alpha";

const subscribeNoop = () => () => {};
const getClientRendererMode = (): FlagRendererMode =>
  supportsVp9AlphaVideo() ? "video-alpha" : "canvas-alpha";
const getServerRendererMode = (): FlagRendererMode => "pending";

/**
 * Metallic chequered flags destination object.
 *
 * Rendering strategy by engine capability:
 * - Reduced motion: static true-alpha RGBA WebP poster (zero video/canvas work).
 * - Native VP9-alpha engines (Blink/Gecko on non-iOS): hardware-decoded VP9-alpha
 *   <video> over the true-alpha poster, which hides once the first frame paints.
 * - WebKit / iOS / iPadOS (including Safari, Chrome CriOS, Firefox FxiOS, Edge
 *   EdgiOS and WebViews): DPR-aware true-alpha <canvas> playing the pre-extracted
 *   24 fps RGBA WebP sequences via bounded ImageBitmap caches — zero mix-blend-mode
 *   stacking-context issues, zero black rectangle, preserved dark metallic squares
 *   and crisp Retina rendering.
 */
export function MetallicFlagsObject({ state }: { state: FlagObjectState }) {
  const rootRef = useRef<HTMLSpanElement>(null);
  const idleVideoRef = useRef<HTMLVideoElement>(null);
  const hoverVideoRef = useRef<HTMLVideoElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const inViewRef = useRef(false);
  const stateRef = useRef<FlagObjectState>(state);
  const [surfaceReady, setSurfaceReady] = useState(false);

  const transitionVariant = useAssetVariant();
  const variant = useFlagsAssetVariant();
  const reduced = useMediaQuery("(prefers-reduced-motion: reduce)");
  // SSR renders only the true-alpha poster ("pending") so WebKit / iOS browsers never
  // parse or preload a VP9 WebM <video> before client capability detection runs.
  const rendererMode = useSyncExternalStore(subscribeNoop, getClientRendererMode, getServerRendererMode);
  const useAlphaWebm = rendererMode === "video-alpha";
  const useAlphaCanvas = rendererMode === "canvas-alpha";

  useEffect(() => {
    stateRef.current = state;
  }, [state]);

  // ------------------------------------------------------------------ VP9-alpha <video> path (Blink/Gecko)
  useEffect(() => {
    if (reduced || !useAlphaWebm) return;
    const el = rootRef.current;
    if (!el) return;
    let playTimer = 0;

    const clearPlayTimer = () => {
      if (playTimer) {
        window.clearTimeout(playTimer);
        playTimer = 0;
      }
    };

    const scheduleIdlePlay = () => {
      clearPlayTimer();
      playTimer = window.setTimeout(() => {
        playTimer = 0;
        const idleEl = idleVideoRef.current;
        if (idleEl && inViewRef.current && !document.hidden && stateRef.current === "rest" && idleEl.paused) {
          idleEl.play().catch(() => {});
        }
      }, 140);
    };

    const onScroll = () => {
      if (!inViewRef.current || document.hidden || stateRef.current !== "rest") return;
      const idleEl = idleVideoRef.current;
      if (idleEl && idleEl.paused) {
        scheduleIdlePlay();
      }
    };

    const onVisibility = () => {
      const idleEl = idleVideoRef.current;
      const hoverEl = hoverVideoRef.current;
      if (document.hidden) {
        clearPlayTimer();
        if (idleEl && !idleEl.paused) idleEl.pause();
        if (hoverEl && !hoverEl.paused) hoverEl.pause();
      } else if (inViewRef.current && stateRef.current === "rest") {
        scheduleIdlePlay();
      }
    };

    const io = new IntersectionObserver(
      ([entry]) => {
        inViewRef.current = entry.isIntersecting;
        const idleEl = idleVideoRef.current;
        if (!idleEl) return;
        if (entry.isIntersecting && !document.hidden && stateRef.current === "rest") {
          scheduleIdlePlay();
        } else if (!entry.isIntersecting) {
          clearPlayTimer();
          if (!idleEl.paused) idleEl.pause();
        }
      },
      { threshold: 0.05 },
    );
    io.observe(el);
    window.addEventListener("scroll", onScroll, { passive: true });
    document.addEventListener("visibilitychange", onVisibility);
    return () => {
      clearPlayTimer();
      io.disconnect();
      window.removeEventListener("scroll", onScroll);
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, [reduced, useAlphaWebm]);

  useEffect(() => {
    if (reduced || !useAlphaWebm) return;
    const idleEl = idleVideoRef.current;
    const hoverEl = hoverVideoRef.current;

    if (state === "hover") {
      warmTracksideTransitionFrames(transitionVariant);
      if (idleEl && !idleEl.paused) idleEl.pause();
      if (hoverEl) {
        hoverEl.currentTime = 0;
        hoverEl.play().catch(() => {});
      }
    } else if (state === "go") {
      if (idleEl && !idleEl.paused) idleEl.pause();
      if (hoverEl && !hoverEl.paused) hoverEl.pause();
    } else if (state === "rest") {
      if (hoverEl && !hoverEl.paused) {
        hoverEl.pause();
      }
      if (idleEl && idleEl.paused && inViewRef.current && !document.hidden) {
        idleEl.play().catch(() => {});
      }
    }
  }, [state, reduced, useAlphaWebm, variant, transitionVariant]);

  // ------------------------------------------------------------------ True-alpha RGBA <canvas> path (WebKit / iOS / iPadOS)
  useEffect(() => {
    if (reduced || !useAlphaCanvas) return;
    const el = rootRef.current;
    const canvas = canvasRef.current;
    if (!el || !canvas) return;

    const budget = resolveRenderBudget();
    const idleSpec = FLAGS_ASSETS.idle[variant];
    const idleCount = FLAGS_ASSETS.idleFrameCount;
    const hoverCount = FLAGS_ASSETS.hoverFrameCount;
    const frameDur = 1 / FLAGS_ASSETS.fps;

    let disposed = false;
    let raf = 0;
    let hoverWarmed = false;
    let paintedOnce = false;
    let idleElapsed = 0;
    let hoverElapsed = 0;
    let lastTime = 0;
    let lastDrawnRole: "idle" | "hover" | null = null;
    let lastDrawnIdx = -1;
    let lastTargetRole: "idle" | "hover" | null = null;
    let lastTargetIdx = -1;
    let cw = 0;
    let ch = 0;
    let ctx: CanvasRenderingContext2D | null = null;

    const idleLoader = new FrameSequenceLoader({
      frameCount: idleCount,
      urlForIndex: (idx) => FLAGS_ASSETS.idle.frameUrl(variant, idx),
      maxCached: budget.flagsMaxCached,
      concurrency: budget.concurrency,
      anchorCount: 4,
      prefetchBlobs: false,
      onFrameReady: () => {
        if (!disposed && inViewRef.current && !paintedOnce) {
          drawNow(true);
        }
      },
    });

    let hoverLoader: FrameSequenceLoader | null = null;
    const ensureHoverLoader = () => {
      if (hoverLoader) return hoverLoader;
      hoverLoader = new FrameSequenceLoader({
        frameCount: hoverCount,
        urlForIndex: (idx) => FLAGS_ASSETS.hover.frameUrl(variant, idx),
        maxCached: Math.max(8, budget.flagsMaxCached - 2),
        concurrency: budget.concurrency,
        anchorCount: 2,
        prefetchBlobs: false,
      });
      return hoverLoader;
    };

    const syncSize = () => {
      const rect = el.getBoundingClientRect();
      if (rect.width <= 0 || rect.height <= 0) return false;
      const dpr = Math.min(window.devicePixelRatio || 1, budget.objectDprCap);
      const nextW = Math.min(idleSpec.frameWidth, Math.max(1, Math.round(rect.width * dpr)));
      const nextH = Math.min(idleSpec.frameHeight, Math.max(1, Math.round(rect.height * dpr)));
      if (nextW !== cw || nextH !== ch) {
        cw = nextW;
        ch = nextH;
        canvas.width = cw;
        canvas.height = ch;
        lastDrawnIdx = -1;
        lastDrawnRole = null;
      }
      return true;
    };

    const drawNow = (force = false) => {
      if (disposed || (!cw && !syncSize())) return;
      ctx ??= canvas.getContext("2d", { alpha: true }) ?? canvas.getContext("2d");
      if (!ctx) return;

      const curState = stateRef.current;
      const role: "idle" | "hover" = curState === "hover" ? "hover" : "idle";
      const loader = role === "hover" ? ensureHoverLoader() : idleLoader;
      const targetIdx =
        role === "hover"
          ? Math.min(hoverCount - 1, Math.floor(hoverElapsed / frameDur))
          : Math.floor(idleElapsed / frameDur) % idleCount;

      if (force || lastTargetRole !== role || lastTargetIdx !== targetIdx) {
        lastTargetRole = role;
        lastTargetIdx = targetIdx;
        loader.setTarget(targetIdx);
      }
      const best = loader.getBestFrame(targetIdx) ?? (role === "hover" ? idleLoader.getBestFrame(0) : null);
      if (!best) return;

      if (!force && lastDrawnRole === role && lastDrawnIdx === best.index) return;
      drawContainFrame(ctx, cw, ch, best.frame, true);
      lastDrawnRole = role;
      lastDrawnIdx = best.index;
      if (!paintedOnce) {
        paintedOnce = true;
        setSurfaceReady(true);
      }
    };

    const stopLoop = () => {
      if (raf) {
        cancelAnimationFrame(raf);
        raf = 0;
      }
      lastTime = 0;
    };

    const step = (now: number) => {
      if (disposed || !inViewRef.current || document.hidden || stateRef.current === "go") {
        stopLoop();
        return;
      }
      const dt = lastTime ? Math.min(now - lastTime, 50) / 1000 : 0;
      lastTime = now;

      if (stateRef.current === "hover") {
        hoverElapsed = Math.min(FLAGS_ASSETS.hoverDurationSec, hoverElapsed + dt);
      } else {
        idleElapsed = (idleElapsed + dt) % FLAGS_ASSETS.idleDurationSec;
      }

      drawNow(false);
      raf = requestAnimationFrame(step);
    };

    const startLoop = () => {
      if (disposed || raf || !inViewRef.current || document.hidden || stateRef.current === "go") return;
      lastTime = 0;
      raf = requestAnimationFrame(step);
    };

    const onStateKick = () => {
      if (stateRef.current === "hover") {
        hoverElapsed = 0;
        warmTracksideTransitionFrames(transitionVariant);
        const hl = ensureHoverLoader();
        if (!hoverWarmed) {
          hoverWarmed = true;
          hl.preloadRange(0, Math.min(hoverCount - 1, 16));
          if (budget.prefetchBlobs) hl.startBackgroundBlobPrefetch(120);
        }
        startLoop();
      } else if (stateRef.current === "go") {
        stopLoop();
      } else {
        startLoop();
      }
    };

    const onVisibility = () => {
      if (document.hidden) {
        stopLoop();
      } else if (inViewRef.current && stateRef.current !== "go") {
        startLoop();
      }
    };

    const onResize = () => {
      if (syncSize()) drawNow(true);
    };

    const ro = new ResizeObserver(onResize);
    ro.observe(el);

    const io = new IntersectionObserver(
      ([entry]) => {
        inViewRef.current = entry.isIntersecting;
        if (entry.isIntersecting) {
          syncSize();
          idleLoader.preloadRange(0, Math.min(idleCount - 1, Math.max(4, budget.flagsMaxCached - 4)));
          idleLoader.preloadAnchors();
          if (budget.prefetchBlobs) idleLoader.startBackgroundBlobPrefetch(200);
          drawNow(true);
          if (!document.hidden && stateRef.current !== "go") startLoop();
        } else {
          stopLoop();
        }
      },
      { threshold: 0.05 },
    );
    io.observe(el);

    // Custom event lets state changes nudge the running effect without rebuilding loaders.
    el.addEventListener("apex:flag-state", onStateKick);
    document.addEventListener("visibilitychange", onVisibility);
    window.addEventListener("orientationchange", onResize, { passive: true });

    return () => {
      disposed = true;
      stopLoop();
      ro.disconnect();
      io.disconnect();
      el.removeEventListener("apex:flag-state", onStateKick);
      document.removeEventListener("visibilitychange", onVisibility);
      window.removeEventListener("orientationchange", onResize);
      idleLoader.dispose();
      hoverLoader?.dispose();
    };
  }, [reduced, useAlphaCanvas, variant, transitionVariant]);

  useEffect(() => {
    if (reduced || !useAlphaCanvas) return;
    rootRef.current?.dispatchEvent(new Event("apex:flag-state"));
  }, [state, reduced, useAlphaCanvas]);

  const idleAssets = FLAGS_ASSETS.idle[variant];
  const hoverAssets = FLAGS_ASSETS.hover[variant];

  if (reduced || rendererMode === "pending") {
    return (
      <span ref={rootRef} className={s.flags} data-state={state} data-renderer="static">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={idleAssets.posterAlpha}
          alt=""
          className={s.flagsPoster}
          decoding="async"
        />
      </span>
    );
  }

  if (useAlphaCanvas) {
    return (
      <span ref={rootRef} className={s.flags} data-state={state} data-renderer="canvas-alpha">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={idleAssets.posterAlpha}
          alt=""
          className={s.flagsPoster}
          data-ready={surfaceReady ? "true" : undefined}
          decoding="async"
        />
        <canvas
          ref={canvasRef}
          className={s.flagsCanvas}
          data-ready={surfaceReady ? "true" : undefined}
          aria-hidden="true"
        />
      </span>
    );
  }

  return (
    <span ref={rootRef} className={s.flags} data-state={state} data-renderer="video-alpha">
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        src={idleAssets.posterAlpha}
        alt=""
        className={s.flagsPoster}
        data-ready={surfaceReady ? "true" : undefined}
        decoding="async"
      />
      <video
        ref={idleVideoRef}
        className={s.flagsVideo}
        data-role="idle"
        src={idleAssets.alphaWebm}
        poster={idleAssets.posterAlpha}
        onLoadedData={() => setSurfaceReady(true)}
        onPlaying={() => setSurfaceReady(true)}
        loop
        muted
        playsInline
        preload="metadata"
        aria-hidden="true"
      />
      <video
        ref={hoverVideoRef}
        className={s.flagsVideo}
        data-role="hover"
        src={hoverAssets.alphaWebm}
        muted
        playsInline
        preload="metadata"
        aria-hidden="true"
      />
    </span>
  );
}
