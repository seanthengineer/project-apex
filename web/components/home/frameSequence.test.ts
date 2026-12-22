import { afterEach, describe, expect, it, vi } from "vitest";
import { FrameSequenceLoader } from "./frameSequence";

describe("FrameSequenceLoader bounded-cache stability", () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it("does not enter an abort-refetch storm when preloading far frames under a small mobile cache", async () => {
    let fetchCalls = 0;
    const mockFetch = vi.fn((_url: string, init?: RequestInit) => {
      fetchCalls++;
      return new Promise<Response>((resolve, reject) => {
        const signal = init?.signal;
        if (signal?.aborted) {
          reject(new DOMException("Aborted", "AbortError"));
          return;
        }
        const timer = setTimeout(() => {
          resolve({
            ok: true,
            status: 200,
            blob: async () => new Blob(["webp"]),
          } as Response);
        }, 5);
        signal?.addEventListener(
          "abort",
          () => {
            clearTimeout(timer);
            reject(new DOMException("Aborted", "AbortError"));
          },
          { once: true },
        );
      });
    });

    vi.stubGlobal("fetch", mockFetch);
    vi.stubGlobal(
      "createImageBitmap",
      vi.fn(async () => ({ width: 1280, height: 720, close: vi.fn() })),
    );

    const loader = new FrameSequenceLoader({
      frameCount: 154,
      urlForIndex: (i) => `/frame_${i}.webp`,
      maxCached: 22,
      concurrency: 3,
      anchorCount: 8,
      prefetchBlobs: false,
    });

    loader.setTarget(0);
    loader.preloadRange(0, 12);
    // Out-of-radius stride preload that previously triggered an infinite abort-refetch loop when maxCached=22.
    loader.preloadRange(0, 153, 17);
    loader.preloadAnchors();

    await new Promise((r) => setTimeout(r, 150));

    // Bounded number of fetches (no runaway abort storm) and cache stays within maxCached.
    expect(fetchCalls).toBeLessThan(60);
    expect(loader.stats().cachedCount).toBeLessThanOrEqual(22);
    expect(loader.stats().loadedCount).toBeGreaterThan(0);

    loader.dispose();
  });
});
