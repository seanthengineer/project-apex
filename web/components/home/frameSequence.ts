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
  onFrameReady?: (index0: number) => void;
}

function releaseFrame(frame: DecodedFrame): void {
  if (typeof ImageBitmap !== "undefined" && frame instanceof ImageBitmap) {
    frame.close();
  }
}

async function decodeUrl(url: string, signal: AbortSignal): Promise<{ frame: DecodedFrame; width: number; height: number }> {
  if (typeof createImageBitmap === "function") {
    const res = await fetch(url, { signal, cache: "force-cache" });
    if (!res.ok) throw new Error(`HTTP ${res.status} for ${url}`);
    const blob = await res.blob();
    if (signal.aborted) throw new DOMException("Aborted", "AbortError");
    const bitmap = await createImageBitmap(blob);
    if (signal.aborted) {
      bitmap.close();
      throw new DOMException("Aborted", "AbortError");
    }
    return { frame: bitmap, width: bitmap.width, height: bitmap.height };
  }

  // Fallback for browsers without createImageBitmap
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

  private readonly cache = new Map<number, CacheEntry>();
  private readonly inFlight = new Map<number, AbortController>();
  private readonly failed = new Set<number>();
  private readonly loadedOnce = new Set<number>();

  private targetIndex = 0;
  private direction = 1;
  private tick = 0;
  private disposed = false;

  constructor(options: FrameSequenceOptions) {
    this.frameCount = options.frameCount;
    this.urlForIndex = options.urlForIndex;
    this.maxCached = options.maxCached ?? 32;
    this.concurrency = options.concurrency ?? 4;
    this.onFrameReady = options.onFrameReady;
  }

  setTarget(index0: number): void {
    const clamped = Math.min(this.frameCount - 1, Math.max(0, Math.round(index0)));
    if (clamped !== this.targetIndex) {
      this.direction = clamped >= this.targetIndex ? 1 : -1;
      this.targetIndex = clamped;
    }
    this.pumpQueue();
  }

  preloadRange(start0: number, end0: number, step = 1): void {
    const lo = Math.max(0, start0);
    const hi = Math.min(this.frameCount - 1, end0);
    for (let i = lo; i <= hi; i += step) {
      if (this.inFlight.size >= this.concurrency) break;
      if (!this.cache.has(i) && !this.inFlight.has(i) && !this.failed.has(i)) {
        this.startFetch(i);
      }
    }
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
    for (const ctrl of this.inFlight.values()) {
      ctrl.abort();
    }
    this.inFlight.clear();
    for (const entry of this.cache.values()) {
      releaseFrame(entry.frame);
    }
    this.cache.clear();
  }

  private pumpQueue(): void {
    if (this.disposed) return;

    // Abort far-away in-flight requests if queue is saturated
    for (const [idx, ctrl] of this.inFlight.entries()) {
      if (Math.abs(idx - this.targetIndex) > Math.max(24, this.maxCached)) {
        ctrl.abort();
        this.inFlight.delete(idx);
      }
    }

    if (this.inFlight.size >= this.concurrency) return;

    // Build priority order around targetIndex with lookahead in scroll direction
    const candidates: number[] = [];
    const windowRadius = Math.min(this.frameCount, Math.max(16, Math.floor(this.maxCached * 0.75)));
    if (!this.cache.has(this.targetIndex) && !this.inFlight.has(this.targetIndex)) {
      candidates.push(this.targetIndex);
    }
    for (let offset = 1; offset <= windowRadius; offset++) {
      const ahead = this.targetIndex + offset * this.direction;
      const behind = this.targetIndex - offset * this.direction;
      if (ahead >= 0 && ahead < this.frameCount && !this.cache.has(ahead) && !this.inFlight.has(ahead)) {
        candidates.push(ahead);
      }
      if (offset <= 8 && behind >= 0 && behind < this.frameCount && !this.cache.has(behind) && !this.inFlight.has(behind)) {
        candidates.push(behind);
      }
    }

    // Also keep frame 0 (handoff) warm if near start
    if (this.targetIndex <= 12 && !this.cache.has(0) && !this.inFlight.has(0) && !candidates.includes(0)) {
      candidates.unshift(0);
    }

    for (const idx of candidates) {
      if (this.inFlight.size >= this.concurrency) break;
      if (this.failed.has(idx)) continue;
      this.startFetch(idx);
    }
  }

  private startFetch(index0: number): void {
    if (this.disposed || this.inFlight.has(index0) || this.cache.has(index0)) return;
    const ctrl = new AbortController();
    this.inFlight.set(index0, ctrl);
    const url = this.urlForIndex(index0);

    decodeUrl(url, ctrl.signal)
      .then(({ frame, width, height }) => {
        this.inFlight.delete(index0);
        if (this.disposed || ctrl.signal.aborted) {
          releaseFrame(frame);
          return;
        }
        this.loadedOnce.add(index0);
        this.cache.set(index0, { frame, width, height, lastUsed: ++this.tick });
        this.evictIfNeeded();
        this.onFrameReady?.(index0);
        this.pumpQueue();
      })
      .catch((err) => {
        this.inFlight.delete(index0);
        if (err instanceof DOMException && err.name === "AbortError") return;
        this.failed.add(index0);
        this.pumpQueue();
      });
  }

  private evictIfNeeded(): void {
    while (this.cache.size > this.maxCached) {
      // Evict the frame furthest from targetIndex (never evict targetIndex itself)
      let evictIdx = -1;
      let maxScore = -1;
      for (const [idx, entry] of this.cache.entries()) {
        if (idx === this.targetIndex) continue;
        const dist = Math.abs(idx - this.targetIndex);
        // Protect frame 0 slightly if near start
        const score = dist * 1000 - entry.lastUsed * 0.001;
        if (score > maxScore) {
          maxScore = score;
          evictIdx = idx;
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
  ctx.drawImage(frame, dx, dy, dw, dh);
}
