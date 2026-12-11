import { describe, expect, it } from "vitest";

import type { LapSeries } from "./contract";
import { roleReplay } from "./replay";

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

  it("is finished after the lap's last supported position", () => {
    expect(roleReplay(withGap, null, at(3200), 400)).toEqual({ status: "finished", stationM: null });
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
