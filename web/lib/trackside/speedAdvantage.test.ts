import { expect, it } from "vitest";

import type { LapSeries, Series } from "./contract";
import { speedAdvantage } from "./speedAdvantage";

const line = [{ station: 0, x: 0, y: 10 }, { station: 20, x: 20, y: 10 }];
const point = (station_m: number, speed_kmh: number, breakBefore = false) => ({
  station_m,
  elapsed_ms: station_m * 10,
  values: { speed_kmh },
  break_before: breakBefore ? ["speed_kmh" as const] : [],
});
const laps = (A: LapSeries["points"], B: LapSeries["points"]) => ({
  axis: "distance",
  comparison_id: "pair",
  reference_id: "circuit",
  channels: [],
  provenance: { data_kind: "synthetic", source: "test", source_version: null,
    method_version: "test", input_fingerprint: "test", source_refs: [], evidence_scope: "synthetic" },
  roles: {
    A: { lap_id: "a", coverage: { speed_kmh: [[0, 20]] }, points: A },
    B: { lap_id: "b", coverage: { speed_kmh: [[0, 20]] }, points: B },
  },
} satisfies Series);

it("colours only sections where the difference persists through both laps' sample stations", () => {
  const A = [point(0, 205), point(20, 205)];
  const B = [point(0, 200), point(20, 200)];
  expect(speedAdvantage(laps(A, B), line)).toEqual({ A: "M0.0 10.0L20.0 10.0", B: "" });
  expect(speedAdvantage(laps(A, [B[0], point(8, 206), B[1]]), line)).toEqual({ A: "", B: "" });
});

it("does not colour a section across an explicit telemetry break", () => {
  const A = [point(0, 205), point(10, 205, true), point(20, 205)];
  const B = [point(0, 200), point(20, 200)];
  expect(speedAdvantage(laps(A, B), line)).toEqual({ A: "", B: "" });
});
