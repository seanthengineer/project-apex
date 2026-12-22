import { describe, expect, it } from "vitest";
import {
  FLAGS_ASSETS,
  resolveAssetVariant,
  resolveFlagsAssetVariant,
  resolveRenderBudget,
  supportsVp9AlphaVideo,
} from "./assetManifest";

describe("supportsVp9AlphaVideo", () => {
  it("returns false for Chrome on iPhone (CriOS)", () => {
    expect(
      supportsVp9AlphaVideo({
        userAgent:
          "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/126.0.6478.108 Mobile/15E148 Safari/604.1",
        maxTouchPoints: 5,
        canPlayVp9: true,
      }),
    ).toBe(false);
  });

  it("returns false for Chrome on iPad (iPad token and Macintosh desktop-mode UA)", () => {
    expect(
      supportsVp9AlphaVideo({
        userAgent:
          "Mozilla/5.0 (iPad; CPU OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/126.0.6478.108 Mobile/15E148 Safari/604.1",
        maxTouchPoints: 5,
        canPlayVp9: true,
      }),
    ).toBe(false);

    expect(
      supportsVp9AlphaVideo({
        userAgent:
          "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/126.0.6478.108 Safari/604.1",
        maxTouchPoints: 5,
        canPlayVp9: true,
      }),
    ).toBe(false);
  });

  it("returns false for Safari on iOS, iPadOS desktop UA, macOS, and other iOS WebKit browsers", () => {
    const webkitUAs = [
      // iPhone Safari
      {
        userAgent:
          "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1",
        maxTouchPoints: 5,
      },
      // iPadOS desktop-mode Safari
      {
        userAgent:
          "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Safari/605.1.15",
        maxTouchPoints: 5,
      },
      // macOS Safari
      {
        userAgent:
          "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Safari/605.1.15",
        maxTouchPoints: 0,
      },
      // Firefox on iOS
      {
        userAgent:
          "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) FxiOS/126.0 Mobile/15E148 Safari/605.1.15",
        maxTouchPoints: 5,
      },
      // Edge on iOS
      {
        userAgent:
          "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 EdgiOS/126.0.2592.56 Mobile/15E148 Safari/605.1.15",
        maxTouchPoints: 5,
      },
    ];

    for (const env of webkitUAs) {
      expect(supportsVp9AlphaVideo({ ...env, canPlayVp9: true })).toBe(false);
    }
  });

  it("returns true for desktop/Android Chromium and Firefox when VP9 is supported", () => {
    const supportedUAs = [
      "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
      "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) HeadlessChrome/159.0.0.0 Safari/537.36",
      "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
      "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.6478.122 Mobile Safari/537.36",
      "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:128.0) Gecko/20100101 Firefox/128.0",
      "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36 Edg/126.0.0.0",
    ];

    for (const userAgent of supportedUAs) {
      expect(supportsVp9AlphaVideo({ userAgent, maxTouchPoints: 0, canPlayVp9: true })).toBe(true);
    }
  });

  it("returns false if VP9 decoding is unavailable", () => {
    expect(
      supportsVp9AlphaVideo({
        userAgent:
          "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
        maxTouchPoints: 0,
        canPlayVp9: false,
      }),
    ).toBe(false);
  });
});

describe("adaptive asset variant and render budget resolution", () => {
  it("picks desktop for Retina iPads and desktops, mobile for phones and Save-Data", () => {
    expect(resolveAssetVariant({ viewportWidth: 390, devicePixelRatio: 3 })).toBe("mobile");
    expect(resolveAssetVariant({ viewportWidth: 768, devicePixelRatio: 2 })).toBe("desktop");
    expect(resolveAssetVariant({ viewportWidth: 1440, devicePixelRatio: 1 })).toBe("desktop");
    expect(resolveAssetVariant({ viewportWidth: 1440, devicePixelRatio: 2, saveData: true })).toBe("mobile");
    expect(resolveAssetVariant({ viewportWidth: 1440, devicePixelRatio: 2, deviceMemory: 2 })).toBe("mobile");
  });

  it("picks Retina desktop frames for metallic flags on high-DPR phones unless constrained", () => {
    expect(resolveFlagsAssetVariant({ viewportWidth: 390, devicePixelRatio: 3 })).toBe("desktop");
    expect(resolveFlagsAssetVariant({ viewportWidth: 768, devicePixelRatio: 2 })).toBe("desktop");
    expect(resolveFlagsAssetVariant({ viewportWidth: 390, devicePixelRatio: 1 })).toBe("mobile");
    expect(resolveFlagsAssetVariant({ viewportWidth: 390, devicePixelRatio: 3, saveData: true })).toBe("mobile");
    expect(resolveFlagsAssetVariant({ viewportWidth: 390, devicePixelRatio: 3, deviceMemory: 2 })).toBe("mobile");
  });

  it("reduces cache, concurrency, and prefetch on constrained devices", () => {
    const standard = resolveRenderBudget({ viewportWidth: 1440, devicePixelRatio: 2, deviceMemory: 8, hardwareConcurrency: 8 });
    const constrained = resolveRenderBudget({ viewportWidth: 390, devicePixelRatio: 3, saveData: true, deviceMemory: 2 });

    expect(constrained.carMaxCached).toBeLessThan(standard.carMaxCached);
    expect(constrained.flagsMaxCached).toBeLessThan(standard.flagsMaxCached);
    expect(constrained.concurrency).toBeLessThan(standard.concurrency);
    expect(constrained.prefetchBlobs).toBe(false);
    expect(standard.prefetchBlobs).toBe(true);
  });

  it("formats and clamps metallic flag RGBA frame URLs", () => {
    expect(FLAGS_ASSETS.idle.frameUrl("desktop", 0)).toBe("/assets/metallic-flags/resting-idle/frames-alpha-desktop/frame_0001.webp");
    expect(FLAGS_ASSETS.idle.frameUrl("mobile", 999)).toBe("/assets/metallic-flags/resting-idle/frames-alpha-mobile/frame_0072.webp");
    expect(FLAGS_ASSETS.hover.frameUrl("desktop", -5)).toBe("/assets/metallic-flags/hover/frames-alpha-desktop/frame_0001.webp");
    expect(FLAGS_ASSETS.hover.frameUrl("mobile", 48)).toBe("/assets/metallic-flags/hover/frames-alpha-mobile/frame_0049.webp");
  });
});
