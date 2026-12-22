"use client";

import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { ApexMarkStatic } from "@/lab/mark/ApexMarkStatic";
import {
  FLAGS_ASSETS,
  getAssetVariant,
  resolveRenderBudget,
  type AssetVariant,
} from "@/components/home/assetManifest";
import { drawCoverFrame, FrameSequenceLoader } from "@/components/home/frameSequence";
import styles from "./tracksideTransition.module.css";

interface TransitionRequest {
  navigate: () => void;
  sourceRect: DOMRect | null;
}

type Listener = (req: TransitionRequest) => void;

let activeListener: Listener | null = null;
let sharedLoader: { variant: AssetVariant; loader: FrameSequenceLoader } | null = null;

function getSharedLoader(variant: AssetVariant): FrameSequenceLoader {
  if (sharedLoader && sharedLoader.variant === variant) {
    return sharedLoader.loader;
  }
  sharedLoader?.loader.dispose();
  const loader = new FrameSequenceLoader({
    frameCount: FLAGS_ASSETS.transitionFrameCount,
    urlForIndex: (idx) => FLAGS_ASSETS.transition.frameUrl(variant, idx),
    maxCached: FLAGS_ASSETS.transitionFrameCount,
    concurrency: 6,
  });
  sharedLoader = { variant, loader };
  return loader;
}

export function prefetchTracksideTransitionBlobs(variant?: AssetVariant): void {
  if (typeof window === "undefined") return;
  if (!resolveRenderBudget().prefetchBlobs) return;
  const v = variant ?? getAssetVariant();
  const loader = getSharedLoader(v);
  loader.startBackgroundBlobPrefetch(450);
}

export function warmTracksideTransitionFrames(variant?: AssetVariant): void {
  if (typeof window === "undefined") return;
  const v = variant ?? getAssetVariant();
  const loader = getSharedLoader(v);
  loader.preloadRange(0, 35);
}

export function startTracksideTransition(navigate: () => void): boolean {
  if (typeof window === "undefined") return false;
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return false;
  if (!activeListener) return false;

  const markEl = document.querySelector<HTMLElement>("h1#landing-title > span");
  const sourceRect = markEl ? markEl.getBoundingClientRect() : null;
  activeListener({ navigate, sourceRect });
  return true;
}

function clamp(v: number, min: number, max: number): number {
  return Math.min(max, Math.max(min, v));
}

function easeOutCubic(t: number): number {
  return 1 - Math.pow(1 - t, 3);
}

/**
 * Computes the Trackside header logo bounding box from the CSS tokens in
 * SiteHeader.module.css so the flying logo can begin moving before /trackside
 * mounts, then snap to the exact DOM rect once mounted.
 */
function estimateTracksideLogoRect(vw: number, aspect: number): { left: number; top: number; width: number; height: number } {
  const rem = 16;
  const frame = clamp(0.0084 * vw, 0.75 * rem, 0.875 * rem);
  const pad = clamp(0.009 * vw, 0.75 * rem, 0.875 * rem);
  const width = clamp(0.075 * vw, 6.25 * rem, 8 * rem);
  const height = width * aspect;
  return { left: frame, top: pad, width, height };
}

export function TracksideTransition() {
  const pathname = usePathname();
  const pathnameRef = useRef(pathname);
  useEffect(() => {
    pathnameRef.current = pathname;
  }, [pathname]);

  const [active, setActive] = useState(false);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const logoRef = useRef<HTMLDivElement>(null);
  const cancelRef = useRef<(() => void) | null>(null);

  useEffect(() => {
    const run = (req: TransitionRequest) => {
      cancelRef.current?.();

      const variant = getAssetVariant();
      const loader = getSharedLoader(variant);
      loader.preloadRange(0, FLAGS_ASSETS.transitionFrameCount - 1);

      const peakImg = new Image();
      peakImg.decoding = "async";
      peakImg.src = FLAGS_ASSETS.transition[variant].coveragePeakPoster;

      const html = document.documentElement;
      html.dataset.tracksideTransition = "running";
      try {
        window.sessionStorage.setItem("apex:trackside-flag-transition", String(Date.now()));
      } catch {
        /* ignore */
      }

      setActive(true);

      let raf = 0;
      let stopped = false;
      let navigated = false;
      let routeWaitStart: number | null = null;
      let mountedAt: number | null = null;
      let surfaceSettledFrames = 0;
      let lastTime = performance.now();
      let elapsedSec = 0;
      let lastDrawnIdx = -1;
      let cachedCtx: CanvasRenderingContext2D | null = null;
      let cachedLogoRect: { left: number; top: number; width: number; height: number } | null = null;
      let logoSized = false;

      const totalFrames = FLAGS_ASSETS.transitionFrameCount;
      const frameDur = 1 / FLAGS_ASSETS.fps;
      const covStart0 = FLAGS_ASSETS.fullCoverageFrames[0] - 1; // 55
      const covEnd0 = FLAGS_ASSETS.fullCoverageFrames[1] - 1; // 70

      const srcSpec = FLAGS_ASSETS.transition[variant];
      let cw = 0;
      let ch = 0;
      const syncViewport = () => {
        const dpr = Math.min(window.devicePixelRatio || 1, resolveRenderBudget().sceneDprCap);
        cw = Math.min(srcSpec.width, Math.round(window.innerWidth * dpr));
        ch = Math.min(srcSpec.height, Math.round(window.innerHeight * dpr));
        cachedLogoRect = null;
      };
      syncViewport();

      const cleanup = () => {
        if (stopped) return;
        stopped = true;
        cancelAnimationFrame(raf);
        delete html.dataset.tracksideTransition;
        setActive(false);
        window.removeEventListener("popstate", cleanup);
        window.removeEventListener("keydown", onKey);
        window.removeEventListener("resize", syncViewport);
        window.removeEventListener("orientationchange", syncViewport);
      };

      const onKey = (e: KeyboardEvent) => {
        if (e.key === "Escape") cleanup();
      };
      window.addEventListener("popstate", cleanup);
      window.addEventListener("keydown", onKey);
      window.addEventListener("resize", syncViewport, { passive: true });
      window.addEventListener("orientationchange", syncViewport, { passive: true });
      cancelRef.current = cleanup;

      const srcRect = req.sourceRect;
      const srcAspect = srcRect && srcRect.width > 0 ? srcRect.height / srcRect.width : 108 / 500;
      let prevStateAttr = "";

      const step = (now: number) => {
        if (stopped) return;
        const dt = Math.min(now - lastTime, 50) / 1000;
        lastTime = now;

        const provisionalIdx = Math.floor(elapsedSec / frameDur);
        const onTrackside = pathnameRef.current === "/trackside";

        if (onTrackside) {
          mountedAt ??= now;
        }

        // Hold inside the verified 100% full-coverage window until /trackside mounts and completes initial chart/surface layout
        let holdCoverage = false;
        if (navigated && provisionalIdx >= covEnd0 - 1) {
          if (!onTrackside) {
            routeWaitStart ??= now;
            if (now - routeWaitStart < 4000) holdCoverage = true;
          } else if (mountedAt !== null && surfaceSettledFrames < 2 && now - mountedAt < 850) {
            const surfaceReady = Boolean(
              document.querySelector(
                '[data-testid="telemetry-chart"][data-ready="true"], [data-testid="telemetry-empty"], [data-testid="pane-error"], [data-kind="notice"]',
              ),
            );
            if (surfaceReady) {
              surfaceSettledFrames++;
            }
            if (surfaceSettledFrames < 2) {
              holdCoverage = true;
            }
          }
        }

        if (holdCoverage) {
          elapsedSec = (covEnd0 - 1) * frameDur;
        } else {
          elapsedSec += dt;
        }

        const frameIdx0 = Math.min(totalFrames - 1, Math.floor(elapsedSec / frameDur));

        // Trigger route swap as soon as 100% full coverage begins (Local Frame 56, inside 56..71 coverage window)
        // so /trackside hydrates and initializes ECharts completely behind the opaque flag curtain.
        if (!navigated && frameIdx0 >= covStart0) {
          navigated = true;
          req.navigate();
        }

        const nextStateAttr = frameIdx0 >= covStart0 && frameIdx0 <= covEnd0 ? "covering" : "running";
        if (nextStateAttr !== prevStateAttr) {
          prevStateAttr = nextStateAttr;
          html.dataset.tracksideTransition = nextStateAttr;
        }

        // Draw current metallic flag frame onto full-viewport canvas only when size or 24fps frame changes
        const canvas = canvasRef.current;
        if (canvas) {
          let resized = false;
          if (canvas.width !== cw || canvas.height !== ch) {
            canvas.width = cw;
            canvas.height = ch;
            lastDrawnIdx = -1;
            resized = true;
          }
          cachedCtx ??= canvas.getContext("2d", { alpha: true }) ?? canvas.getContext("2d");
          if (cachedCtx) {
            loader.setTarget(frameIdx0);
            const best = loader.getBestFrame(frameIdx0);
            if (best) {
              if (resized || best.index !== lastDrawnIdx) {
                drawCoverFrame(cachedCtx, cw, ch, best.frame, true);
                lastDrawnIdx = best.index;
              }
            } else if (
              frameIdx0 >= covStart0 &&
              frameIdx0 <= covEnd0 &&
              peakImg.complete &&
              peakImg.naturalWidth > 0 &&
              (resized || lastDrawnIdx !== -2)
            ) {
              drawCoverFrame(cachedCtx, cw, ch, peakImg, true);
              lastDrawnIdx = -2;
            }
          }
        }

        // Synchronise APEX logo movement from central landing slot to left-aligned Trackside slot
        const logoEl = logoRef.current;
        if (logoEl && srcRect && srcRect.width > 0) {
          if (!logoSized) {
            logoSized = true;
            logoEl.style.width = `${srcRect.width}px`;
            logoEl.style.opacity = "1";
          }
          if (onTrackside && !cachedLogoRect) {
            const realTracksideLogo =
              document.querySelector<HTMLElement>('header[data-trackside] a[aria-label="APEX home"] svg') ??
              document.querySelector<HTMLElement>('header[data-trackside] a[aria-label="APEX home"]');
            if (realTracksideLogo) {
              const r = realTracksideLogo.getBoundingClientRect();
              if (r.width > 0) {
                cachedLogoRect = { left: r.left, top: r.top, width: r.width, height: r.height };
              }
            }
          }
          const targetRect = cachedLogoRect ?? estimateTracksideLogoRect(window.innerWidth, srcAspect);

          const moveStartSec = 0.85;
          const moveEndSec = FLAGS_ASSETS.recommendedRouteSwapFrame * frameDur; // 2.625s
          const tMove = easeOutCubic(clamp((elapsedSec - moveStartSec) / (moveEndSec - moveStartSec), 0, 1));

          const curX = srcRect.left + (targetRect.left - srcRect.left) * tMove;
          const curY = srcRect.top + (targetRect.top - srcRect.top) * tMove;
          const curScale = 1 + (targetRect.width / srcRect.width - 1) * tMove;

          logoEl.style.transform = `translate3d(${curX}px, ${curY}px, 0) scale(${curScale})`;
        }

        if (frameIdx0 >= totalFrames - 1 && elapsedSec >= FLAGS_ASSETS.transitionDurationSec) {
          cleanup();
          return;
        }

        raf = requestAnimationFrame(step);
      };

      raf = requestAnimationFrame(step);
    };

    activeListener = run;
    return () => {
      if (activeListener === run) activeListener = null;
      cancelRef.current?.();
    };
  }, []);

  if (!active) return null;

  return (
    <div
      className={styles.overlay}
      aria-hidden="true"
      data-testid="trackside-flag-transition"
    >
      <canvas ref={canvasRef} className={styles.canvas} />
      <div ref={logoRef} className={styles.flyingLogo}>
        <ApexMarkStatic id="transition-mark" className={styles.mark} title={null} />
      </div>
    </div>
  );
}
