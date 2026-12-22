/**
 * Progressive frame sequence loader with sliding priority window and bounded
 * decoded-image memory.
 *
 * Uses createImageBitmap where supported (off-main-thread decoding) with
 * HTMLImageElement fallback. Evicts frames furthest from the active target
 * index and calls ImageBitmap.close() immediately on eviction to keep GPU/RAM
 * usage bounded on ordinary laptops and mobile devices.
 */

export type DecodedFrame = ImageBitmap | HTMLImageElement;

export interface FrameSequenceStats {
  totalFrames: number;
  cachedCount: number;
  inFlightCount: number;
  loadedCount: number;
  failedCount: number;
  estimatedMemoryMB: number;
}

interface CacheEntry {
  frame: DecodedFrame;
  width: number;
  height: number;
  lastUsed: number;
}

export interface FrameSequenceOptions {
  frameCount: number;
  urlForIndex: (index0: number) => string;
  maxCached?: number;
  concurrency?: number;
  /** Number of evenly spaced anchor keyframes kept decoded across the sequence (0 disables). */
  anchorCount?: number;
  /** Prefetch compressed frame blobs in the background without exceeding maxCached decoded bitmaps. */
  prefetchBlobs?: boolean;
  onFrameReady?: (index0: number) => void;
}

function releaseFrame(frame: DecodedFrame): void {
  if (typeof ImageBitmap !== "undefined" && frame instanceof ImageBitmap) {
    frame.close();
  }
}

async function fetchBlob(url: string, signal: AbortSignal): Promise<Blob> {
  const res = await fetch(url, { signal, cache: "force-cache" });
  if (!res.ok) throw new Error(`HTTP ${res.status} for ${url}`);
  const blob = await res.blob();
  if (signal.aborted) throw new DOMException("Aborted", "AbortError");
  return blob;
}

async function decodeFromBlob(blob: Blob, signal: AbortSignal): Promise<{ frame: DecodedFrame; width: number; height: number }> {
  if (signal.aborted) throw new DOMException("Aborted", "AbortError");
  const bitmap = await createImageBitmap(blob);
  if (signal.aborted) {
    bitmap.close();
    throw new DOMException("Aborted", "AbortError");
  }
  return { frame: bitmap, width: bitmap.width, height: bitmap.height };
}

async function decodeFallbackImage(url: string, signal: AbortSignal): Promise<{ frame: DecodedFrame; width: number; height: number }> {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.decoding = "async";
    const onAbort = () => {
      img.src = "";
      reject(new DOMException("Aborted", "AbortError"));
    };
    if (signal.aborted) {
      onAbort();
      return;
    }
    signal.addEventListener("abort", onAbort, { once: true });
    img.onload = () => {
      signal.removeEventListener("abort", onAbort);
      resolve({ frame: img, width: img.naturalWidth, height: img.naturalHeight });
    };
    img.onerror = () => {
      signal.removeEventListener("abort", onAbort);
      reject(new Error(`Failed to load ${url}`));
    };
    img.src = url;
  });
}

export class FrameSequenceLoader {
  private readonly frameCount: number;
  private readonly urlForIndex: (index0: number) => string;
  private readonly maxCached: number;
  private readonly concurrency: number;
  private readonly onFrameReady?: (index0: number) => void;
  private readonly anchors = new Set<number>();
  private readonly wantBlobPrefetch: boolean;

  private readonly cache = new Map<number, CacheEntry>();
  /** Compressed WebP blobs (~25 MB for all 154 desktop frames) survive bitmap eviction. */
  private readonly blobs = new Map<number, Blob>();
  private readonly inFlight = new Map<number, AbortController>();
  private readonly activeDecodes = new Set<number>();
  private readonly preloadPending = new Set<number>();
  private readonly blobPrefetchInFlight = new Map<number, AbortController>();
  private readonly failed = new Set<number>();
  private readonly loadedOnce = new Set<number>();

  private targetIndex = 0;
  private direction = 1;
  private lastTargetChangeAt = 0;
  private rapidScrub = false;
  private tick = 0;
  private blobCursor = 0;
  private prefetchTimer: ReturnType<typeof setTimeout> | null = null;
  private settleDecodeTimer: ReturnType<typeof setTimeout> | null = null;
  private disposed = false;

  constructor(options: FrameSequenceOptions) {
    this.frameCount = options.frameCount;
    this.urlForIndex = options.urlForIndex;
    this.maxCached = options.maxCached ?? 32;
    this.concurrency = options.concurrency ?? 4;
    this.wantBlobPrefetch = options.prefetchBlobs ?? false;
    this.onFrameReady = options.onFrameReady;

    const anchorCount = Math.min(
      Math.floor(this.maxCached * 0.35),
      Math.max(0, options.anchorCount ?? 0),
    );
    if (anchorCount >= 2 && this.frameCount > 1) {
      for (let k = 0; k < anchorCount; k++) {
        const idx = Math.round((k * (this.frameCount - 1)) / (anchorCount - 1));
        this.anchors.add(idx);
      }
    }
  }

  setTarget(index0: number): void {
    const clamped = Math.min(this.frameCount - 1, Math.max(0, Math.round(index0)));
    if (clamped !== this.targetIndex) {
      const now = typeof performance !== "undefined" ? performance.now() : Date.now();
      const jump = Math.abs(clamped - this.targetIndex);
      const elapsed = now - this.lastTargetChangeAt;
      this.direction = clamped >= this.targetIndex ? 1 : -1;
      this.targetIndex = clamped;
      this.lastTargetChangeAt = now;
      this.rapidScrub = jump >= 3 || (jump >= 2 && elapsed < 28);

      if (this.rapidScrub) {
        if (this.settleDecodeTimer !== null) clearTimeout(this.settleDecodeTimer);
        this.settleDecodeTimer = setTimeout(() => {
          this.settleDecodeTimer = null;
          this.rapidScrub = false;
          this.pumpQueue();
        }, 72);
      }
    }
    this.pumpQueue();
  }

  preloadRange(start0: number, end0: number, step = 1): void {
    const lo = Math.max(0, start0);
    const hi = Math.min(this.frameCount - 1, end0);
    const stride = Math.max(1, step);
    for (let i = lo; i <= hi; i += stride) {
      if (!this.cache.has(i) && !this.inFlight.has(i) && !this.failed.has(i)) {
        this.preloadPending.add(i);
      }
    }
    this.pumpQueue();
  }

  /** Preload the evenly spaced anchor keyframes that are exempt from sliding eviction. */
  preloadAnchors(): void {
    for (const idx of this.anchors) {
      if (!this.cache.has(idx) && !this.inFlight.has(idx) && !this.failed.has(idx)) {
        this.preloadPending.add(idx);
      }
    }
    this.pumpQueue();
  }

  /** Warm compressed blobs in background batches without allocating GPU ImageBitmaps. */
  startBackgroundBlobPrefetch(delayMs = 180): void {
    if (this.disposed || typeof createImageBitmap !== "function") return;
    if (this.prefetchTimer !== null) return;
    this.prefetchTimer = setTimeout(() => {
      this.prefetchTimer = null;
      this.pumpBlobPrefetch();
    }, delayMs);
  }

  getExact(index0: number): DecodedFrame | null {
    const entry = this.cache.get(index0);
    if (!entry) return null;
    entry.lastUsed = ++this.tick;
    return entry.frame;
  }

  /**
   * Returns the exact decoded frame if available, otherwise the closest decoded
   * frame in cache so the canvas never renders a blank frame.
   */
  getBestFrame(index0: number): { frame: DecodedFrame; index: number; exact: boolean } | null {
    const clamped = Math.min(this.frameCount - 1, Math.max(0, Math.round(index0)));
    const exact = this.cache.get(clamped);
    if (exact) {
      exact.lastUsed = ++this.tick;
      return { frame: exact.frame, index: clamped, exact: true };
    }

    let bestIdx = -1;
    let bestDist = Infinity;
    for (const idx of this.cache.keys()) {
      const dist = Math.abs(idx - clamped);
      if (dist < bestDist) {
        bestDist = dist;
        bestIdx = idx;
      }
    }
    if (bestIdx === -1) return null;
    const entry = this.cache.get(bestIdx)!;
    entry.lastUsed = ++this.tick;
    return { frame: entry.frame, index: bestIdx, exact: false };
  }

  stats(): FrameSequenceStats {
    let bytes = 0;
    for (const entry of this.cache.values()) {
      bytes += entry.width * entry.height * 4;
    }
    return {
      totalFrames: this.frameCount,
      cachedCount: this.cache.size,
      inFlightCount: this.inFlight.size,
      loadedCount: this.loadedOnce.size,
      failedCount: this.failed.size,
      estimatedMemoryMB: Math.round((bytes / (1024 * 1024)) * 10) / 10,
    };
  }

  dispose(): void {
    this.disposed = true;
    if (this.prefetchTimer !== null) {
      clearTimeout(this.prefetchTimer);
      this.prefetchTimer = null;
    }
    if (this.settleDecodeTimer !== null) {
      clearTimeout(this.settleDecodeTimer);
      this.settleDecodeTimer = null;
    }
    for (const ctrl of this.inFlight.values()) {
      ctrl.abort();
    }
    this.inFlight.clear();
    this.activeDecodes.clear();
    this.preloadPending.clear();
    for (const ctrl of this.blobPrefetchInFlight.values()) {
      ctrl.abort();
    }
    this.blobPrefetchInFlight.clear();
    for (const entry of this.cache.values()) {
      releaseFrame(entry.frame);
    }
    this.cache.clear();
    this.blobs.clear();
  }

  private isStillRelevantForDecode(index0: number): boolean {
    if (index0 === this.targetIndex || this.anchors.has(index0)) return true;
    if (this.maxCached >= this.frameCount) return true;
    const dist = Math.abs(index0 - this.targetIndex);
    if (this.rapidScrub) {
      // During rapid scrubbing, skip decoding intermediate frames we already scrolled past
      const signed = (index0 - this.targetIndex) * this.direction;
      if (signed < -2) return false;
      return dist <= 16;
    }
    const slidingBudget = Math.max(12, this.maxCached - this.anchors.size);
    return dist <= slidingBudget;
  }

  private pumpQueue(): void {
    if (this.disposed) return;

    // Abort stale network fetches that are not yet decoding into ImageBitmaps
    const abortRadius = this.rapidScrub ? 14 : Math.max(18, this.maxCached - this.anchors.size);
    for (const [idx, ctrl] of this.inFlight.entries()) {
      if (this.activeDecodes.has(idx) || this.anchors.has(idx) || this.maxCached >= this.frameCount) continue;
      const signed = (idx - this.targetIndex) * this.direction;
      if (Math.abs(idx - this.targetIndex) > abortRadius || (this.rapidScrub && signed < -2)) {
        ctrl.abort();
        this.inFlight.delete(idx);
      }
    }

    // Keep worker threads available for compositor tile rasterization during rapid scroll
    const decodeCap = this.rapidScrub ? Math.min(2, this.concurrency) : this.concurrency;
    if (this.inFlight.size >= decodeCap) return;

    const candidates: number[] = [];
    const seen = new Set<number>();
    const pushCandidate = (idx: number) => {
      if (idx < 0 || idx >= this.frameCount || seen.has(idx)) return;
      seen.add(idx);
      if (!this.cache.has(idx) && !this.inFlight.has(idx) && !this.failed.has(idx)) {
        candidates.push(idx);
      }
    };

    pushCandidate(this.targetIndex);

    const slidingBudget = Math.max(12, this.maxCached - this.anchors.size);
    const windowRadius = Math.min(this.frameCount - 1, Math.max(12, Math.floor(slidingBudget * 0.75)));

    if (this.rapidScrub) {
      // Coarse-to-fine lookahead in scroll direction so fast flicks always have nearby frames
      for (const step of [4, 8, 12, 2, 6, 1]) {
        if (step <= windowRadius) pushCandidate(this.targetIndex + step * this.direction);
      }
      pushCandidate(this.targetIndex - 2 * this.direction);
    } else {
      // Settling / fine motion: fill immediate neighbours first, then lookahead
      for (let offset = 1; offset <= windowRadius; offset++) {
        pushCandidate(this.targetIndex + offset * this.direction);
        if (offset <= 6) {
          pushCandidate(this.targetIndex - offset * this.direction);
        }
      }
      if (this.targetIndex <= 12) {
        pushCandidate(0);
      }
      // Drain explicit preload requests (anchors & full-sequence transitions) when idle/settling
      for (const idx of this.preloadPending) {
        if (this.cache.has(idx) || this.failed.has(idx)) {
          this.preloadPending.delete(idx);
          continue;
        }
        // Only decode preloads that will survive the abort radius and bounded cache;
        // out-of-window non-anchor preloads would otherwise be aborted and re-queued.
        const withinRadius = Math.abs(idx - this.targetIndex) <= abortRadius;
        if (this.maxCached >= this.frameCount || this.anchors.has(idx)) {
          pushCandidate(idx);
        } else if (withinRadius && this.cache.size < this.maxCached) {
          pushCandidate(idx);
        } else if (!withinRadius) {
          this.preloadPending.delete(idx);
        }
      }
    }

    for (const idx of candidates) {
      if (this.inFlight.size >= decodeCap) break;
      this.startFetch(idx);
    }

    if (this.wantBlobPrefetch && this.inFlight.size === 0 && !this.rapidScrub) {
      this.startBackgroundBlobPrefetch(60);
    }
  }

  private startFetch(index0: number): void {
    if (this.disposed || this.inFlight.has(index0) || this.cache.has(index0)) return;
    const ctrl = new AbortController();
    this.inFlight.set(index0, ctrl);
    const url = this.urlForIndex(index0);

    const finishDecode = ({ frame, width, height }: { frame: DecodedFrame; width: number; height: number }) => {
      this.activeDecodes.delete(index0);
      this.inFlight.delete(index0);
      this.preloadPending.delete(index0);
      if (this.disposed || ctrl.signal.aborted) {
        releaseFrame(frame);
        this.pumpQueue();
        return;
      }
      this.loadedOnce.add(index0);
      this.cache.set(index0, { frame, width, height, lastUsed: ++this.tick });
      this.evictIfNeeded();
      this.onFrameReady?.(index0);
      this.pumpQueue();
    };

    const handleErr = (err: unknown) => {
      this.activeDecodes.delete(index0);
      this.inFlight.delete(index0);
      if (err instanceof DOMException && err.name === "AbortError") {
        // Stale fetches are aborted by pumpQueue() immediately before refilling the queue;
        // do not re-enter pumpQueue() here.
        return;
      }
      this.preloadPending.delete(index0);
      this.failed.add(index0);
      this.pumpQueue();
    };

    if (typeof createImageBitmap === "function") {
      const existingBlob = this.blobs.get(index0);
      if (existingBlob) {
        this.activeDecodes.add(index0);
        decodeFromBlob(existingBlob, ctrl.signal).then(finishDecode, handleErr);
        return;
      }

      // Cancel duplicate background blob prefetch if we need this frame right now
      const bgCtrl = this.blobPrefetchInFlight.get(index0);
      if (bgCtrl) {
        bgCtrl.abort();
        this.blobPrefetchInFlight.delete(index0);
      }

      fetchBlob(url, ctrl.signal)
        .then((blob) => {
          if (this.disposed) return;
          this.blobs.set(index0, blob);
          // Re-check relevance before spending ~30ms decoding into an ImageBitmap
          if (ctrl.signal.aborted || !this.isStillRelevantForDecode(index0)) {
            this.inFlight.delete(index0);
            this.preloadPending.delete(index0);
            this.pumpQueue();
            return;
          }
          this.activeDecodes.add(index0);
          return decodeFromBlob(blob, ctrl.signal).then(finishDecode);
        })
        .catch(handleErr);
      return;
    }

    this.activeDecodes.add(index0);
    decodeFallbackImage(url, ctrl.signal).then(finishDecode, handleErr);
  }

  private pumpBlobPrefetch(): void {
    if (this.disposed || typeof createImageBitmap !== "function") return;
    // Yield completely whenever active frame decodes or rapid scrolling are running
    if (this.rapidScrub || this.inFlight.size > 0) {
      this.startBackgroundBlobPrefetch(140);
      return;
    }

    const maxBg = 2;
    while (this.blobPrefetchInFlight.size < maxBg && this.blobCursor < this.frameCount) {
      const idx = this.blobCursor++;
      if (this.blobs.has(idx) || this.cache.has(idx) || this.inFlight.has(idx) || this.blobPrefetchInFlight.has(idx) || this.failed.has(idx)) {
        continue;
      }
      const ctrl = new AbortController();
      this.blobPrefetchInFlight.set(idx, ctrl);
      fetchBlob(this.urlForIndex(idx), ctrl.signal)
        .then((blob) => {
          this.blobPrefetchInFlight.delete(idx);
          if (!this.disposed) {
            this.blobs.set(idx, blob);
          }
          this.pumpBlobPrefetch();
        })
        .catch(() => {
          this.blobPrefetchInFlight.delete(idx);
          if (!this.disposed) {
            this.startBackgroundBlobPrefetch(120);
          }
        });
    }
  }

  private evictIfNeeded(): void {
    while (this.cache.size > this.maxCached) {
      // Evict non-anchor frames furthest from targetIndex (never evict targetIndex itself)
      let evictIdx = -1;
      let maxScore = -1;
      for (const [idx, entry] of this.cache.entries()) {
        if (idx === this.targetIndex || this.anchors.has(idx)) continue;
        const dist = Math.abs(idx - this.targetIndex);
        const score = dist * 1000 - entry.lastUsed * 0.001;
        if (score > maxScore) {
          maxScore = score;
          evictIdx = idx;
        }
      }
      // Safety fallback if anchors ever exceeded maxCached
      if (evictIdx === -1) {
        for (const [idx, entry] of this.cache.entries()) {
          if (idx === this.targetIndex) continue;
          const dist = Math.abs(idx - this.targetIndex);
          const score = dist * 1000 - entry.lastUsed * 0.001;
          if (score > maxScore) {
            maxScore = score;
            evictIdx = idx;
          }
        }
      }
      if (evictIdx === -1) break;
      const removed = this.cache.get(evictIdx);
      this.cache.delete(evictIdx);
      if (removed) releaseFrame(removed.frame);
    }
  }
}

/**
 * Draws a decoded frame onto a 2D canvas using CSS `object-fit: cover` geometry.
 */
export function drawCoverFrame(
  ctx: CanvasRenderingContext2D,
  canvasWidth: number,
  canvasHeight: number,
  frame: DecodedFrame,
  clearFirst = false,
): void {
  const fw = frame instanceof HTMLImageElement ? frame.naturalWidth : frame.width;
  const fh = frame instanceof HTMLImageElement ? frame.naturalHeight : frame.height;
  if (!fw || !fh || !canvasWidth || !canvasHeight) return;

  const scale = Math.max(canvasWidth / fw, canvasHeight / fh);
  const dw = fw * scale;
  const dh = fh * scale;
  const dx = (canvasWidth - dw) * 0.5;
  const dy = (canvasHeight - dh) * 0.5;

  if (clearFirst) {
    ctx.clearRect(0, 0, canvasWidth, canvasHeight);
  }
  ctx.imageSmoothingEnabled = true;
  if ("imageSmoothingQuality" in ctx) ctx.imageSmoothingQuality = "high";
  ctx.drawImage(frame, dx, dy, dw, dh);
}

/**
 * Draws a decoded frame onto a 2D canvas using CSS `object-fit: contain` geometry.
 */
export function drawContainFrame(
  ctx: CanvasRenderingContext2D,
  canvasWidth: number,
  canvasHeight: number,
  frame: DecodedFrame,
  clearFirst = true,
): void {
  const fw = frame instanceof HTMLImageElement ? frame.naturalWidth : frame.width;
  const fh = frame instanceof HTMLImageElement ? frame.naturalHeight : frame.height;
  if (!fw || !fh || !canvasWidth || !canvasHeight) return;

  const scale = Math.min(canvasWidth / fw, canvasHeight / fh);
  const dw = fw * scale;
  const dh = fh * scale;
  const dx = (canvasWidth - dw) * 0.5;
  const dy = (canvasHeight - dh) * 0.5;

  if (clearFirst) {
    ctx.clearRect(0, 0, canvasWidth, canvasHeight);
  }
  ctx.imageSmoothingEnabled = true;
  if ("imageSmoothingQuality" in ctx) ctx.imageSmoothingQuality = "high";
  ctx.drawImage(frame, dx, dy, dw, dh);
}
