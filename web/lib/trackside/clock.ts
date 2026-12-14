// One playback clock for the whole workstation.
//
// The clock owns elapsed time, the play state, the replay rate and the shared inspection
// stations. Components read it through `subscribe` and `getSnapshot` (useSyncExternalStore).
// The frame loop runs only while playing, and nothing here touches the DOM except through the
// injected raf, caf and now functions.

export type ClockMode = "elapsed" | "distance";

export type ClockSnapshot = {
  mode: ClockMode;
  playing: boolean;
  elapsedMs: number;
  durationMs: number;
  rate: number;
  /** The scrubbed reference station in distance mode, otherwise null. */
  stationM: number | null;
  /** Pointer inspection shared by the map and the charts. */
  hoverM: number | null;
};

export const RATES = [0.25, 0.5, 1, 2, 4] as const;
export type Rate = (typeof RATES)[number];

/** A frame gap longer than this (a hidden tab, a stall) advances the replay by this much only. */
const MAX_FRAME_MS = 250;

export type PlaybackClock = {
  getSnapshot(): ClockSnapshot;
  subscribe(fn: () => void): () => void;
  configure(o: { durationMs: number; lengthM: number | null }): void;
  play(): void;
  pause(): void;
  toggle(): void;
  /** Seek to zero and play. */
  restart(): void;
  seekElapsed(ms: number): void;
  setRate(rate: number): void;
  /** Pause and inspect a station: switches to distance mode. */
  scrubDistance(stationM: number): void;
  /** Pointer inspection only: changes no mode, starts no frame loop. */
  hover(stationM: number | null): void;
  /** Stop and return to the start in elapsed mode. Duration, length and rate are kept. */
  reset(): void;
  dispose(): void;
};

export type ClockOptions = {
  raf?: (cb: FrameRequestCallback) => number;
  caf?: (h: number) => void;
  now?: () => number;
};

const INITIAL: ClockSnapshot = {
  mode: "elapsed",
  playing: false,
  elapsedMs: 0,
  durationMs: 0,
  rate: 1,
  stationM: null,
  hoverM: null,
};

export function createClock(o: ClockOptions = {}): PlaybackClock {
  const now = o.now ?? (() => performance.now());
  const raf =
    o.raf ??
    (typeof requestAnimationFrame === "function"
      ? (cb: FrameRequestCallback) => requestAnimationFrame(cb)
      : (cb: FrameRequestCallback) => setTimeout(() => cb(now()), 16) as unknown as number);
  const caf =
    o.caf ??
    (typeof cancelAnimationFrame === "function"
      ? (h: number) => cancelAnimationFrame(h)
      : (h: number) => clearTimeout(h as unknown as ReturnType<typeof setTimeout>));

  let snap: ClockSnapshot = INITIAL;
  let lengthM: number | null = null;
  let frame: number | null = null;
  let last = 0;
  let disposed = false;
  const listeners = new Set<() => void>();

  const notify = () => {
    for (const fn of [...listeners]) {
      try {
        fn();
      } catch (error) {
        console.error(error);
      }
    }
  };

  /** Apply a patch; replace the snapshot and notify only if a field changed. */
  const commit = (patch: Partial<ClockSnapshot>, force = false) => {
    let changed = force;
    for (const k of Object.keys(patch) as (keyof ClockSnapshot)[]) {
      if (snap[k] !== patch[k]) changed = true;
    }
    if (!changed) return;
    snap = { ...snap, ...patch };
    notify();
  };

  const stopLoop = () => {
    if (frame !== null) {
      caf(frame);
      frame = null;
    }
  };

  const step = () => {
    frame = null;
    if (disposed || !snap.playing) return;
    const t = now();
    const dt = Math.min(Math.max(t - last, 0), MAX_FRAME_MS);
    last = t;
    const next = snap.elapsedMs + dt * snap.rate;
    if (next >= snap.durationMs) {
      commit({ elapsedMs: snap.durationMs, playing: false }, true);
      return;
    }
    commit({ elapsedMs: next }, true);
    // A subscriber may have paused or disposed during the notification.
    if (snap.playing && !disposed && frame === null) frame = raf(step);
  };

  const startLoop = () => {
    if (frame !== null) return;
    last = now();
    frame = raf(step);
  };

  const clampElapsed = (ms: number) => Math.min(Math.max(ms, 0), snap.durationMs);

  const api: PlaybackClock = {
    getSnapshot: () => snap,

    subscribe(fn) {
      if (disposed) return () => {};
      listeners.add(fn);
      return () => {
        listeners.delete(fn);
      };
    },

    configure({ durationMs, lengthM: len }) {
      if (disposed) return;
      lengthM = len !== null && Number.isFinite(len) && len > 0 ? len : null;
      const duration = Number.isFinite(durationMs) && durationMs > 0 ? durationMs : 0;
      const elapsedMs = Math.min(snap.elapsedMs, duration);
      const stationM = snap.stationM !== null && lengthM !== null ? Math.min(snap.stationM, lengthM) : snap.stationM;
      const stillPlaying = snap.playing && elapsedMs < duration;
      if (!stillPlaying) stopLoop();
      commit({ durationMs: duration, elapsedMs, stationM, playing: stillPlaying });
    },

    play() {
      if (disposed || snap.durationMs <= 0) return;
      const atEnd = snap.elapsedMs >= snap.durationMs;
      commit({ playing: true, mode: "elapsed", stationM: null, elapsedMs: atEnd ? 0 : snap.elapsedMs });
      startLoop();
    },

    pause() {
      stopLoop();
      commit({ playing: false });
    },

    toggle() {
      // No `this`: every method must stay safe to pass as `onClick={clock.toggle}`.
      if (snap.playing) api.pause();
      else api.play();
    },

    restart() {
      if (disposed || snap.durationMs <= 0) return;
      stopLoop();
      commit({ elapsedMs: 0, mode: "elapsed", stationM: null, playing: true });
      startLoop();
    },

    seekElapsed(ms) {
      if (disposed || !Number.isFinite(ms)) return;
      const elapsedMs = clampElapsed(ms);
      const atEnd = elapsedMs >= snap.durationMs;
      if (atEnd) stopLoop();
      last = now();
      commit({ elapsedMs, mode: "elapsed", stationM: null, playing: snap.playing && !atEnd });
    },

    setRate(rate) {
      if (disposed || !(RATES as readonly number[]).includes(rate)) return;
      last = now();
      commit({ rate });
    },

    scrubDistance(stationM) {
      if (disposed || !Number.isFinite(stationM)) return;
      stopLoop();
      const upper = lengthM ?? Infinity;
      commit({ mode: "distance", playing: false, stationM: Math.min(Math.max(stationM, 0), upper) });
    },

    hover(stationM) {
      if (disposed) return;
      commit({ hoverM: stationM !== null && Number.isFinite(stationM) ? stationM : null });
    },

    reset() {
      if (disposed) return;
      stopLoop();
      commit({ mode: "elapsed", playing: false, elapsedMs: 0, stationM: null, hoverM: null });
    },

    dispose() {
      stopLoop();
      disposed = true;
      listeners.clear();
    },
  };
  return api;
}
