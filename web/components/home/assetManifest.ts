import { useSyncExternalStore } from "react";

export type AssetVariant = "desktop" | "mobile";

export const MOBILE_MEDIA_QUERY = "(max-width: 768px)";

export const CAR_ASSETS = {
  introDurationSec: 2.25,
  introFps: 24,
  scrollFrameCount: 154,
  introPreloadCount: 24,
  intro: {
    desktop: {
      webm: "/assets/car-cinematic/intro/apex-car-intro-desktop.webm",
      mp4: "/assets/car-cinematic/intro/apex-car-intro-desktop.mp4",
      startPoster: "/assets/car-cinematic/posters/apex-car-poster-blueprint-start-desktop.webp",
      handoffPoster: "/assets/car-cinematic/posters/apex-car-poster-scroll-handoff-desktop.webp",
      heroFinalPoster: "/assets/car-cinematic/posters/apex-car-poster-hero-final-desktop.webp",
      width: 1920,
      height: 1080,
    },
    mobile: {
      webm: "/assets/car-cinematic/intro/apex-car-intro-mobile.webm",
      mp4: "/assets/car-cinematic/intro/apex-car-intro-mobile.mp4",
      startPoster: "/assets/car-cinematic/posters/apex-car-poster-blueprint-start-mobile.webp",
      handoffPoster: "/assets/car-cinematic/posters/apex-car-poster-scroll-handoff-mobile.webp",
      heroFinalPoster: "/assets/car-cinematic/posters/apex-car-poster-hero-final-mobile.webp",
      width: 1280,
      height: 720,
    },
  },
  scrollFrameUrl: (variant: AssetVariant, index0: number): string => {
    const clamped = Math.min(153, Math.max(0, Math.round(index0)));
    const file = `frame_${String(clamped + 1).padStart(4, "0")}.webp`;
    return `/assets/car-cinematic/scroll-sequence/${variant}/${file}`;
  },
  stages: [
    { id: "blueprint_to_exploded", label: "Blueprint to 3D Exploded Car Assembly", range: [0.0, 0.157] },
    { id: "mechanical_assembly", label: "Mechanical Components Gradually Converge", range: [0.163, 0.471] },
    { id: "assembled_unmaterialised", label: "Fully Assembled Car (Unmaterialised Wireframe State)", range: [0.471, 0.556] },
    { id: "carbon_materialisation", label: "Satin-Silver Scan Plane Carbon Fibre Materialisation", range: [0.549, 0.81] },
    { id: "final_hero_reveal", label: "Controlled Studio Lighting & Approved Front 3/4 Hero Reveal", range: [0.797, 1.0] },
  ],
} as const;

export const FLAGS_ASSETS = {
  fps: 24,
  idleFrameCount: 72,
  idleDurationSec: 3.0,
  hoverFrameCount: 49,
  hoverDurationSec: 2.042,
  hoverPeakSec: 0.917,
  transitionFrameCount: 85,
  transitionDurationSec: 3.542,
  fullCoverageFrames: [56, 71] as const,
  recommendedRouteSwapFrame: 64,
  recommendedRouteSwapProgress: 0.75,
  sweepRevealClearFrame: 78,
  idle: {
    desktop: {
      alphaWebm: "/assets/metallic-flags/resting-idle/apex-flags-idle-alpha-desktop.webm",
      blackMp4: "/assets/metallic-flags/resting-idle/apex-flags-idle-desktop.mp4",
      posterAlpha: "/assets/metallic-flags/posters/apex-flags-resting-alpha-desktop.webp",
      posterBlack: "/assets/metallic-flags/posters/apex-flags-resting-black-desktop.webp",
      frameWidth: 1280,
      frameHeight: 720,
    },
    mobile: {
      alphaWebm: "/assets/metallic-flags/resting-idle/apex-flags-idle-alpha-mobile.webm",
      blackMp4: "/assets/metallic-flags/resting-idle/apex-flags-idle-mobile.mp4",
      posterAlpha: "/assets/metallic-flags/posters/apex-flags-resting-alpha-mobile.webp",
      posterBlack: "/assets/metallic-flags/posters/apex-flags-resting-black-mobile.webp",
      frameWidth: 960,
      frameHeight: 540,
    },
    frameUrl: (variant: AssetVariant, index0: number): string => {
      const clamped = Math.min(71, Math.max(0, Math.round(index0)));
      const file = `frame_${String(clamped + 1).padStart(4, "0")}.webp`;
      return `/assets/metallic-flags/resting-idle/frames-alpha-${variant}/${file}`;
    },
  },
  hover: {
    desktop: {
      alphaWebm: "/assets/metallic-flags/hover/apex-flags-hover-alpha-desktop.webm",
      blackMp4: "/assets/metallic-flags/hover/apex-flags-hover-desktop.mp4",
      frameWidth: 1280,
      frameHeight: 720,
    },
    mobile: {
      alphaWebm: "/assets/metallic-flags/hover/apex-flags-hover-alpha-mobile.webm",
      blackMp4: "/assets/metallic-flags/hover/apex-flags-hover-mobile.mp4",
      frameWidth: 960,
      frameHeight: 540,
    },
    frameUrl: (variant: AssetVariant, index0: number): string => {
      const clamped = Math.min(48, Math.max(0, Math.round(index0)));
      const file = `frame_${String(clamped + 1).padStart(4, "0")}.webp`;
      return `/assets/metallic-flags/hover/frames-alpha-${variant}/${file}`;
    },
  },
  transition: {
    desktop: {
      alphaWebm: "/assets/metallic-flags/transition/apex-flags-transition-alpha-desktop.webm",
      coveragePeakPoster: "/assets/metallic-flags/posters/apex-flags-coverage-peak-desktop.webp",
      width: 1920,
      height: 1080,
    },
    mobile: {
      alphaWebm: "/assets/metallic-flags/transition/apex-flags-transition-alpha-mobile.webm",
      coveragePeakPoster: "/assets/metallic-flags/posters/apex-flags-coverage-peak-mobile.webp",
      width: 1280,
      height: 720,
    },
    frameUrl: (variant: AssetVariant, index0: number): string => {
      const clamped = Math.min(84, Math.max(0, Math.round(index0)));
      const file = `frame_${String(clamped + 1).padStart(4, "0")}.webp`;
      return `/assets/metallic-flags/transition/frames-alpha-${variant}/${file}`;
    },
  },
} as const;

export interface AssetResolutionEnv {
  viewportWidth: number;
  devicePixelRatio: number;
  saveData?: boolean;
  deviceMemory?: number;
  hardwareConcurrency?: number;
}

export interface RenderBudget {
  /** Maximum canvas DPR multiplier for large full-viewport sequences (car & transition). */
  sceneDprCap: number;
  /** Maximum canvas DPR multiplier for the smaller metallic flags object. */
  objectDprCap: number;
  /** Maximum decoded ImageBitmaps held in the car scroll loader. */
  carMaxCached: number;
  /** Maximum decoded ImageBitmaps held in the flags alpha-canvas loader. */
  flagsMaxCached: number;
  /** Concurrent fetch/decode workers for frame sequences. */
  concurrency: number;
  /** Whether background blob prefetching should run. */
  prefetchBlobs: boolean;
}

type NavigatorWithHints = Navigator & {
  deviceMemory?: number;
  connection?: { saveData?: boolean; effectiveType?: string };
};

function readBrowserEnv(): AssetResolutionEnv {
  if (typeof window === "undefined") {
    return { viewportWidth: 1440, devicePixelRatio: 1 };
  }
  const nav = typeof navigator !== "undefined" ? (navigator as NavigatorWithHints) : undefined;
  return {
    viewportWidth: window.innerWidth,
    devicePixelRatio: window.devicePixelRatio || 1,
    saveData: nav?.connection?.saveData === true,
    deviceMemory: typeof nav?.deviceMemory === "number" ? nav.deviceMemory : undefined,
    hardwareConcurrency: typeof nav?.hardwareConcurrency === "number" ? nav.hardwareConcurrency : undefined,
  };
}

/**
 * Selects desktop vs mobile resolution for large full-viewport sequences (car &
 * transition) based on viewport width, pixel density, and device constraints.
 *
 * - Honours Save-Data and ultra-low-memory (<= 2 GB) devices by picking mobile.
 * - Uses desktop when viewport is >= 768px and effective pixel width exceeds 1280px
 *   (so Retina iPads at 768px @ 2x = 1536px receive desktop crispness, while
 *   phones stay within the 1280x720 mobile memory budget).
 */
export function resolveAssetVariant(env?: AssetResolutionEnv): AssetVariant {
  const e = env ?? readBrowserEnv();
  if (e.saveData) return "mobile";
  if (e.deviceMemory !== undefined && e.deviceMemory <= 2) return "mobile";
  const dpr = Math.min(Math.max(e.devicePixelRatio || 1, 1), 3);
  const effectiveWidth = e.viewportWidth * Math.min(dpr, 2);
  if (e.viewportWidth <= 640) return "mobile";
  return effectiveWidth > 1280 || e.viewportWidth > 768 ? "desktop" : "mobile";
}

/**
 * Selects resolution for the metallic flags object. Because the flags occupy a
 * compact slot (~350-420px CSS) and have high-contrast metallic edges, Retina
 * phones (e.g. 390px @ 3x = 1170px physical) benefit from the 1280x720 desktop
 * alpha frames unless Save-Data or ultra-low-memory is active.
 */
export function resolveFlagsAssetVariant(env?: AssetResolutionEnv): AssetVariant {
  const e = env ?? readBrowserEnv();
  if (e.saveData) return "mobile";
  if (e.deviceMemory !== undefined && e.deviceMemory <= 2) return "mobile";
  const dpr = Math.max(e.devicePixelRatio || 1, 1);
  if (dpr >= 2 || e.viewportWidth > 768) return "desktop";
  return "mobile";
}

/**
 * Adapts canvas DPR caps, decoded bitmap cache sizes, and decode concurrency
 * to device capability without degrading visual quality on capable Retina displays.
 */
export function resolveRenderBudget(env?: AssetResolutionEnv): RenderBudget {
  const e = env ?? readBrowserEnv();
  const lowMem = e.deviceMemory !== undefined && e.deviceMemory <= 4;
  const lowCpu = e.hardwareConcurrency !== undefined && e.hardwareConcurrency <= 4;
  const constrained = Boolean(e.saveData || lowMem);
  const compactViewport = e.viewportWidth <= 768;

  if (constrained) {
    return {
      sceneDprCap: 1.25,
      objectDprCap: 2,
      carMaxCached: 16,
      flagsMaxCached: 10,
      concurrency: 2,
      prefetchBlobs: !e.saveData,
    };
  }
  if (compactViewport || lowCpu) {
    return {
      sceneDprCap: 1.5,
      objectDprCap: 3,
      carMaxCached: 22,
      flagsMaxCached: 14,
      concurrency: 3,
      prefetchBlobs: true,
    };
  }
  return {
    sceneDprCap: 1.5,
    objectDprCap: 2.5,
    carMaxCached: 32,
    flagsMaxCached: 18,
    concurrency: 4,
    prefetchBlobs: true,
  };
}

export function getAssetVariant(): AssetVariant {
  if (typeof window === "undefined") return "desktop";
  return resolveAssetVariant();
}

export function useMediaQuery(query: string): boolean {
  return useSyncExternalStore(
    (onStoreChange) => {
      const mq = window.matchMedia(query);
      mq.addEventListener("change", onStoreChange);
      return () => mq.removeEventListener("change", onStoreChange);
    },
    () => window.matchMedia(query).matches,
    () => false,
  );
}

function subscribeViewportAndDpr(onStoreChange: () => void): () => void {
  if (typeof window === "undefined") return () => {};
  window.addEventListener("resize", onStoreChange, { passive: true });
  window.addEventListener("orientationchange", onStoreChange, { passive: true });
  let dprMq: MediaQueryList | null = null;
  const listenDpr = () => {
    dprMq?.removeEventListener("change", onDprChange);
    dprMq = window.matchMedia(`(resolution: ${window.devicePixelRatio}dppx)`);
    dprMq.addEventListener("change", onDprChange);
  };
  const onDprChange = () => {
    onStoreChange();
    listenDpr();
  };
  listenDpr();
  return () => {
    window.removeEventListener("resize", onStoreChange);
    window.removeEventListener("orientationchange", onStoreChange);
    dprMq?.removeEventListener("change", onDprChange);
  };
}

export function useAssetVariant(): AssetVariant {
  return useSyncExternalStore(subscribeViewportAndDpr, () => resolveAssetVariant(), () => "desktop");
}

export function useFlagsAssetVariant(): AssetVariant {
  return useSyncExternalStore(subscribeViewportAndDpr, () => resolveFlagsAssetVariant(), () => "desktop");
}

export interface Vp9AlphaEnv {
  userAgent?: string;
  maxTouchPoints?: number;
  canPlayVp9?: boolean;
}

/**
 * Safari and every browser on iOS/iPadOS (Chrome CriOS, Firefox FxiOS, Edge EdgiOS,
 * Opera OPiOS, and in-app WebViews) run Apple WebKit, which does not decode the VP9
 * alpha channel in WebM and renders transparent regions as opaque black.
 *
 * Returns true only on engines verified to composite VP9-alpha WebM natively
 * (Blink/Chromium on non-iOS platforms and Gecko/Firefox on non-iOS platforms).
 */
export function supportsVp9AlphaVideo(env?: Vp9AlphaEnv): boolean {
  const ua = env?.userAgent ?? (typeof navigator !== "undefined" ? navigator.userAgent : "");
  if (!ua) return true;
  const maxTouch = env?.maxTouchPoints ?? (typeof navigator !== "undefined" ? (navigator.maxTouchPoints ?? 0) : 0);

  // All iOS / iPadOS browsers use WebKit regardless of brand token.
  if (/\b(iPhone|iPad|iPod|CriOS|FxiOS|EdgiOS|OPiOS)\b/i.test(ua)) return false;

  // iPadOS 13+ desktop-mode UA reports Macintosh with multi-touch support.
  if (/Macintosh/i.test(ua) && maxTouch > 1) return false;

  // macOS Safari and standalone WebKit builds lack VP9 alpha compositing.
  const isNonIosBlinkOrGecko = /(Chrome|Chromium|Edg\/|OPR\/|Firefox|Android)/i.test(ua);
  if (/AppleWebKit/i.test(ua) && !isNonIosBlinkOrGecko) return false;

  if (env?.canPlayVp9 === false) return false;
  if (env?.canPlayVp9 === undefined && typeof document !== "undefined") {
    const video = document.createElement("video");
    if (typeof video.canPlayType === "function") {
      if (video.canPlayType('video/webm; codecs="vp9"') === "") return false;
    }
  }
  return true;
}

export function carStageForProgress(p: number): string {
  const clamped = Math.min(1, Math.max(0, p));
  for (let i = CAR_ASSETS.stages.length - 1; i >= 0; i--) {
    if (clamped >= CAR_ASSETS.stages[i].range[0]) {
      return CAR_ASSETS.stages[i].label;
    }
  }
  return CAR_ASSETS.stages[0].label;
}
