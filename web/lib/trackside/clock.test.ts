import { describe, expect, it, vi } from "vitest";

import { createClock } from "./clock";

/** A manual frame scheduler: `tick(dt)` advances time and runs the frames requested so far. */
function harness() {
  let t = 1000;
  let nextId = 0;
  const pending = new Map<number, FrameRequestCallback>();
  const raf = vi.fn((cb: FrameRequestCallback) => {
    nextId += 1;
    pending.set(nextId, cb);
    return nextId;
  });
  const caf = vi.fn((h: number) => {
    pending.delete(h);
  });
  const now = () => t;
  const clock = createClock({ raf, caf, now });
  return {
    clock,
    raf,
    caf,
    pending: () => pending.size,
    tick(dt: number) {
      t += dt;
      const due = [...pending.values()];
      pending.clear();
      for (const cb of due) cb(t);
    },
  };
}

describe("playback clock", () => {
  it("starts idle: elapsed mode, paused, no frame loop", () => {
    const h = harness();
    expect(h.clock.getSnapshot()).toEqual({
      mode: "elapsed",
      playing: false,
      elapsedMs: 0,
      durationMs: 0,
      rate: 1,
      stationM: null,
      hoverM: null,
    });
    expect(h.raf).not.toHaveBeenCalled();
  });

  it("one raf loop only while playing", () => {
    const h = harness();
    h.clock.configure({ durationMs: 10_000, lengthM: 5000 });
    h.clock.play();
    h.clock.play();
    expect(h.pending()).toBe(1);
    h.tick(16);
    h.tick(16);
    expect(h.pending()).toBe(1);
    expect(h.raf).toHaveBeenCalledTimes(3);
    h.clock.pause();
    expect(h.pending()).toBe(0);
    expect(h.caf).toHaveBeenCalledTimes(1);
    h.tick(16);
    expect(h.raf).toHaveBeenCalledTimes(3);
  });

  it("does not play with nothing configured", () => {
    const h = harness();
    h.clock.play();
    expect(h.clock.getSnapshot().playing).toBe(false);
    expect(h.raf).not.toHaveBeenCalled();
  });

  it("advances elapsed time by the frame delta times the rate", () => {
    const h = harness();
    h.clock.configure({ durationMs: 10_000, lengthM: 5000 });
    h.clock.play();
    h.tick(100);
    expect(h.clock.getSnapshot().elapsedMs).toBe(100);
    h.clock.setRate(2);
    h.tick(100);
    expect(h.clock.getSnapshot().elapsedMs).toBe(300);
    h.clock.setRate(0.25);
    h.tick(80);
    expect(h.clock.getSnapshot().elapsedMs).toBe(320);
  });

  it("accepts only the supported rates", () => {
    const h = harness();
    for (const r of [0.25, 0.5, 1, 2, 4]) {
      h.clock.setRate(r);
      expect(h.clock.getSnapshot().rate).toBe(r);
    }
    h.clock.setRate(3);
    h.clock.setRate(0);
    h.clock.setRate(Number.NaN);
    expect(h.clock.getSnapshot().rate).toBe(4);
  });

  it("stops at durationMs and pauses there", () => {
    const h = harness();
    h.clock.configure({ durationMs: 1000, lengthM: 5000 });
    h.clock.play();
    h.tick(200);
    h.tick(200);
    h.tick(200);
    h.tick(200);
    expect(h.clock.getSnapshot().elapsedMs).toBe(800);
    h.tick(200);
    const s = h.clock.getSnapshot();
    expect(s.elapsedMs).toBe(1000);
    expect(s.playing).toBe(false);
    expect(h.pending()).toBe(0);
  });

  it("plays again from zero when started at the end", () => {
    const h = harness();
    h.clock.configure({ durationMs: 500, lengthM: 5000 });
    h.clock.play();
    h.tick(200);
    h.tick(200);
    h.tick(200);
    expect(h.clock.getSnapshot().elapsedMs).toBe(500);
    expect(h.clock.getSnapshot().playing).toBe(false);
    h.clock.play();
    expect(h.clock.getSnapshot().playing).toBe(true);
    expect(h.clock.getSnapshot().elapsedMs).toBe(0);
  });

  it("limits a long frame gap so a hidden tab does not jump the replay", () => {
    const h = harness();
    h.clock.configure({ durationMs: 60_000, lengthM: 5000 });
    h.clock.play();
    h.tick(30_000);
    expect(h.clock.getSnapshot().elapsedMs).toBeLessThanOrEqual(250);
  });

  it("scrubDistance pauses and switches to distance mode", () => {
    const h = harness();
    h.clock.configure({ durationMs: 10_000, lengthM: 5000 });
    h.clock.play();
    h.tick(100);
    h.clock.scrubDistance(1234.5);
    const s = h.clock.getSnapshot();
    expect(s.playing).toBe(false);
    expect(s.mode).toBe("distance");
    expect(s.stationM).toBe(1234.5);
    expect(s.elapsedMs).toBe(100);
    expect(h.pending()).toBe(0);
  });

  it("clamps a scrubbed station to the lap and ignores non-finite values", () => {
    const h = harness();
    h.clock.configure({ durationMs: 10_000, lengthM: 5000 });
    h.clock.scrubDistance(9000);
    expect(h.clock.getSnapshot().stationM).toBe(5000);
    h.clock.scrubDistance(-20);
    expect(h.clock.getSnapshot().stationM).toBe(0);
    h.clock.scrubDistance(Number.NaN);
    expect(h.clock.getSnapshot().stationM).toBe(0);
  });

  it("play after a distance scrub returns to elapsed mode and clears the station", () => {
    const h = harness();
    h.clock.configure({ durationMs: 10_000, lengthM: 5000 });
    h.clock.scrubDistance(800);
    h.clock.play();
    const s = h.clock.getSnapshot();
    expect(s.mode).toBe("elapsed");
    expect(s.stationM).toBeNull();
    expect(s.playing).toBe(true);
  });

  it("seekElapsed clamps, switches to elapsed mode and keeps the play state", () => {
    const h = harness();
    h.clock.configure({ durationMs: 1000, lengthM: 5000 });
    h.clock.scrubDistance(100);
    h.clock.seekElapsed(400);
    let s = h.clock.getSnapshot();
    expect(s).toMatchObject({ mode: "elapsed", elapsedMs: 400, playing: false, stationM: null });
    h.clock.seekElapsed(-5);
    expect(h.clock.getSnapshot().elapsedMs).toBe(0);
    h.clock.seekElapsed(5000);
    s = h.clock.getSnapshot();
    expect(s.elapsedMs).toBe(1000);
    h.clock.play();
    h.clock.seekElapsed(300);
    h.tick(100);
    expect(h.clock.getSnapshot()).toMatchObject({ playing: true, elapsedMs: 400 });
  });

  it("restart seeks to zero and plays", () => {
    const h = harness();
    h.clock.configure({ durationMs: 1000, lengthM: 5000 });
    h.clock.seekElapsed(700);
    h.clock.restart();
    expect(h.clock.getSnapshot()).toMatchObject({ elapsedMs: 0, playing: true, mode: "elapsed" });
    expect(h.pending()).toBe(1);
  });

  it("every method works when detached from the clock object", () => {
    const h = harness();
    const { toggle, configure, seekElapsed, setRate, scrubDistance, hover, restart, pause, play, reset, getSnapshot, subscribe } =
      h.clock;
    const fn = vi.fn();
    const off = subscribe(fn);
    configure({ durationMs: 1000, lengthM: 5000 });
    toggle();
    expect(getSnapshot().playing).toBe(true);
    toggle();
    expect(getSnapshot().playing).toBe(false);
    play();
    pause();
    seekElapsed(200);
    setRate(2);
    hover(7);
    restart();
    scrubDistance(10);
    expect(getSnapshot()).toMatchObject({ mode: "distance", stationM: 10, rate: 2, hoverM: 7 });
    reset();
    expect(getSnapshot().elapsedMs).toBe(0);
    expect(fn).toHaveBeenCalled();
    off();
  });

  it("toggle flips between playing and paused", () => {
    const h = harness();
    h.clock.configure({ durationMs: 1000, lengthM: 5000 });
    h.clock.toggle();
    expect(h.clock.getSnapshot().playing).toBe(true);
    h.clock.toggle();
    expect(h.clock.getSnapshot().playing).toBe(false);
  });

  it("hover sets the shared inspection station without changing mode or starting a loop", () => {
    const h = harness();
    h.clock.configure({ durationMs: 1000, lengthM: 5000 });
    h.clock.hover(321);
    let s = h.clock.getSnapshot();
    expect(s.hoverM).toBe(321);
    expect(s.mode).toBe("elapsed");
    expect(s.playing).toBe(false);
    expect(h.raf).not.toHaveBeenCalled();
    h.clock.hover(null);
    s = h.clock.getSnapshot();
    expect(s.hoverM).toBeNull();
  });

  it("hover while playing leaves the loop and mode alone", () => {
    const h = harness();
    h.clock.configure({ durationMs: 1000, lengthM: 5000 });
    h.clock.play();
    h.clock.hover(40);
    expect(h.pending()).toBe(1);
    expect(h.raf).toHaveBeenCalledTimes(1);
    expect(h.clock.getSnapshot()).toMatchObject({ playing: true, mode: "elapsed", hoverM: 40 });
  });

  it("notifies subscribers on every frame while playing and on each state change", () => {
    const h = harness();
    const fn = vi.fn();
    const off = h.clock.subscribe(fn);
    h.clock.configure({ durationMs: 10_000, lengthM: 5000 });
    const afterConfigure = fn.mock.calls.length;
    h.clock.play();
    const afterPlay = fn.mock.calls.length;
    expect(afterPlay).toBeGreaterThan(afterConfigure);
    h.tick(16);
    h.tick(16);
    h.tick(16);
    expect(fn.mock.calls.length).toBe(afterPlay + 3);
    off();
    h.tick(16);
    expect(fn.mock.calls.length).toBe(afterPlay + 3);
  });

  it("returns the same snapshot object until something changes", () => {
    const h = harness();
    h.clock.configure({ durationMs: 10_000, lengthM: 5000 });
    const a = h.clock.getSnapshot();
    expect(h.clock.getSnapshot()).toBe(a);
    h.clock.pause();
    expect(h.clock.getSnapshot()).toBe(a);
    h.clock.hover(5);
    const b = h.clock.getSnapshot();
    expect(b).not.toBe(a);
    h.clock.hover(5);
    expect(h.clock.getSnapshot()).toBe(b);
  });

  it("reset stops playback and returns to the start in elapsed mode", () => {
    const h = harness();
    h.clock.configure({ durationMs: 10_000, lengthM: 5000 });
    h.clock.play();
    h.tick(100);
    h.clock.scrubDistance(10);
    h.clock.hover(10);
    h.clock.reset();
    expect(h.clock.getSnapshot()).toMatchObject({
      mode: "elapsed",
      playing: false,
      elapsedMs: 0,
      stationM: null,
      hoverM: null,
    });
    expect(h.pending()).toBe(0);
  });

  it("configure shortens the duration and clamps elapsed time", () => {
    const h = harness();
    h.clock.configure({ durationMs: 10_000, lengthM: 5000 });
    h.clock.seekElapsed(8000);
    h.clock.configure({ durationMs: 5000, lengthM: 5000 });
    expect(h.clock.getSnapshot().elapsedMs).toBe(5000);
  });

  it("dispose cancels the frame and ignores later calls", () => {
    const h = harness();
    const fn = vi.fn();
    h.clock.subscribe(fn);
    h.clock.configure({ durationMs: 10_000, lengthM: 5000 });
    h.clock.play();
    expect(h.pending()).toBe(1);
    h.clock.dispose();
    expect(h.caf).toHaveBeenCalledTimes(1);
    expect(h.pending()).toBe(0);
    const calls = fn.mock.calls.length;
    h.clock.play();
    h.clock.hover(3);
    h.tick(16);
    expect(h.raf).toHaveBeenCalledTimes(1);
    expect(fn.mock.calls.length).toBe(calls);
  });
});
