import { describe, expect, it } from "vitest";

import type { Reference } from "@/lib/trackside/contract";
import { makeProjector } from "@/lib/trackside/geometry";
import { makeSatellitePlan, measureSatelliteRegistration } from "@/lib/trackside/satellite";

import { matchSatelliteLayout } from "./layout-registration";

const points = [[0, 0], [160, 0], [300, 30], [350, 200], [250, 320], [40, 270], [-70, 130], [0, 0]];
let length = 0;
const line = points.map(([x_m, y_m], i) => {
  if (i) length += Math.hypot(x_m - points[i - 1][0], y_m - points[i - 1][1]);
  return { x_m, y_m, station_m: length };
});
const reference = {
  session_id: "2025_test",
  reference_id: "test",
  line,
  length_m: length,
  provenance: { data_kind: "provider" },
} as Reference;
const radius = 6378137;
const lat = 0.5;
const mx = radius * -1.2;
const my = radius * Math.asinh(Math.tan(lat));
const coordinates = points.map(([x, y]): [number, number] => [
  (mx + (x * .8 - y * .6) / Math.cos(lat)) * 180 / (radius * Math.PI),
  Math.atan(Math.sinh((my + (x * .6 + y * .8) / Math.cos(lat)) / radius)) * 180 / Math.PI,
]);

describe("automatic imagery layout fitting", () => {
  it("registers two provider references against one layout and keeps precision evidence empty", () => {
    const layout = {
      coordinates: coordinates.slice(2).concat(coordinates.slice(0, 2)), source: "control fixture",
      imagery: { release: 47471, captureDates: ["2018-06-04"], attribution: "Stub archive contributors" },
    };
    const projector = makeProjector(line, 0, { w: 1000, h: 620, pad: 80 });
    for (const ref of [reference, { ...reference, session_id: "2026_test", reference_id: "new-ref" }]) {
      const manifest = matchSatelliteLayout(ref, layout);
      expect(manifest?.sessionId).toBe(ref.session_id);
      expect(manifest?.visualEvidence.maxM).toBeLessThan(1);
      const json = JSON.stringify([manifest]);
      const plan = makeSatellitePlan(ref, projector, undefined, json);
      expect(plan?.checkMaxM).toBeNull();
      expect(plan?.tiles[0].href).toContain("/tile/47471/");
      expect(measureSatelliteRegistration(ref, json)).toBeNull();
    }
  });

  it("rejects an incompatible sector and never registers a synthetic reference", () => {
    const changed = coordinates.map(([lon, latitude], index): [number, number] =>
      [index === 4 ? lon + .003 : lon, latitude]);
    expect(matchSatelliteLayout(reference, { coordinates: changed, source: "fixture" })).toBeNull();
    expect(matchSatelliteLayout({
      ...reference, provenance: { ...reference.provenance, data_kind: "synthetic" },
    }, { coordinates, source: "fixture" })).toBeNull();
  });
});
