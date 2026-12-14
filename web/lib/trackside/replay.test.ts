import { describe, expect, it } from "vitest";

import type { LapSeries } from "./contract";
import { roleReplay, statusText } from "./replay";

describe("statusText", () => {
  const running = { status: "running" as const, stationM: 10 };
  it("says Running only while playing", () => {
    expect(statusText(running, { mode: "elapsed", playing: true, elapsedMs: 500 })).toBe("Running");
    expect(statusText(running, { mode: "elapsed", playing: false, elapsedMs: 500 })).toBe("Paused");
    expect(statusText(running, { mode: "elapsed", playing: false, elapsedMs: 0 })).toBe("Not started");
  });
  it("says At station during a station inspection and keeps Finished and No position data", () => {
    expect(statusText(running, { mode: "distance", playing: false, elapsedMs: 500 })).toBe("At station");
    expect(statusText({ status: "finished", stationM: null }, { mode: "elapsed", playing: false, elapsedMs: 9000 })).toBe("Finished");
    expect(statusText({ status: "no-position", stationM: null }, { mode: "elapsed", playing: true, elapsedMs: 3000 })).toBe("No position data");
  });
});

const point = (elapsed_ms: number | null, station_m: number | null) => ({
  station_m,
  elapsed_ms,
  values: {},
  break_before: [] as never[],
});

// 0 to 1000 ms, a gap from 1000 to 2000 ms, then 2000 to 3000 ms.
const withGap: LapSeries = {
  lap_id: "l",
  coverage: { position: [[0, 1000], [2000, 3000]] },
  points: [point(0, 0), point(500, 50), point(1000, 100), point(2000, 200), point(2500, 250), point(3000, 300)],
};

const distanceSeries: LapSeries = {
  lap_id: "l",
  coverage: { position: [[0, 100], [200, 300]] },
  points: [point(null, 0), point(null, 100), point(null, 200), point(null, 300)],
};

const at = (elapsedMs: number) => ({ mode: "elapsed" as const, elapsedMs, stationM: null });

describe("roleReplay (elapsed mode)", () => {
  it("runs inside coverage with an interpolated station", () => {
    const r = roleReplay(withGap, null, at(250), 400);
    expect(r.status).toBe("running");
    expect(r.stationM).toBeCloseTo(25);
  });

  it("has no position inside a coverage gap", () => {
    const r = roleReplay(withGap, null, at(1500), 400);
    expect(r).toEqual({ status: "no-position", stationM: null });
  });

  it("keeps missing end-of-lap coverage distinct from the timed finish", () => {
    expect(roleReplay(withGap, null, at(3200), 400, 3400)).toEqual({ status: "no-position", stationM: null });
    expect(roleReplay(withGap, null, at(3400), 400, 3400)).toEqual({ status: "finished", stationM: null });
    expect(roleReplay(withGap, null, at(3500), 400)).toEqual({ status: "no-position", stationM: null });
    expect(roleReplay(null, null, at(3400), 400, 3400)).toEqual({ status: "finished", stationM: null });
  });

  it("keeps a finished marker only when the line is supported at the timed finish", () => {
    const atLine = { ...withGap, points: [...withGap.points.slice(0, -1), point(3000, 400)] };
    expect(roleReplay(atLine, null, at(3300), 400, 3000)).toEqual({ status: "finished", stationM: 400 });
    expect(roleReplay(atLine, null, at(3300), 400, 3200)).toEqual({ status: "finished", stationM: null });
  });

  it("has no position without a series", () => {
    expect(roleReplay(null, null, at(100), 400)).toEqual({ status: "no-position", stationM: null });
  });
});

describe("roleReplay (distance mode)", () => {
  it("places both roles at the scrubbed station where the distance series covers it", () => {
    const clock = { mode: "distance" as const, elapsedMs: 0, stationM: 50 };
    expect(roleReplay(null, distanceSeries, clock, 400)).toEqual({ status: "running", stationM: 50 });
  });

  it("hides a role whose coverage has a gap at the station, or whose series is missing", () => {
    const gap = { mode: "distance" as const, elapsedMs: 0, stationM: 150 };
    expect(roleReplay(null, distanceSeries, gap, 400).stationM).toBeNull();
    expect(roleReplay(null, null, { mode: "distance", elapsedMs: 0, stationM: 50 }, 400).status).toBe("no-position");
  });
});
