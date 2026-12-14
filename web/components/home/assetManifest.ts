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
  idleDurationSec: 3.0,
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
    },
    mobile: {
      alphaWebm: "/assets/metallic-flags/resting-idle/apex-flags-idle-alpha-mobile.webm",
      blackMp4: "/assets/metallic-flags/resting-idle/apex-flags-idle-mobile.mp4",
      posterAlpha: "/assets/metallic-flags/posters/apex-flags-resting-alpha-mobile.webp",
      posterBlack: "/assets/metallic-flags/posters/apex-flags-resting-black-mobile.webp",
    },
  },
  hover: {
    desktop: {
      alphaWebm: "/assets/metallic-flags/hover/apex-flags-hover-alpha-desktop.webm",
      blackMp4: "/assets/metallic-flags/hover/apex-flags-hover-desktop.mp4",
    },
    mobile: {
      alphaWebm: "/assets/metallic-flags/hover/apex-flags-hover-alpha-mobile.webm",
      blackMp4: "/assets/metallic-flags/hover/apex-flags-hover-mobile.mp4",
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

export function getAssetVariant(): AssetVariant {
  if (typeof window === "undefined") return "desktop";
  return window.matchMedia(MOBILE_MEDIA_QUERY).matches ? "mobile" : "desktop";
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

export function useAssetVariant(): AssetVariant {
  return useMediaQuery(MOBILE_MEDIA_QUERY) ? "mobile" : "desktop";
}

/**
 * Safari (macOS & iOS) decodes VP9 in WebM without its alpha channel, rendering
 * transparent backgrounds as opaque black. Detect Safari/WebKit so we can use
 * native RGBA WebP <canvas> sequences or H.264 + blend compositing there.
 */
export function supportsVp9AlphaVideo(): boolean {
  if (typeof navigator === "undefined") return true;
  const ua = navigator.userAgent;
  const isSafari = /Safari/.test(ua) && !/Chrome|Chromium|Edg|OPR|Firefox|FxiOS|CriOS/.test(ua);
  return !isSafari;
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
