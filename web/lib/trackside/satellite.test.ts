import { describe, expect, it } from "vitest";

import type { Reference } from "./contract";
import { makeProjector, stationToXY } from "./geometry";
import { makeSatellitePlan, measureSatelliteRegistration } from "./satellite";

// A constructed circuit and surveyed coordinates. These never reference a venue or load imagery.
const reference: Reference = {
  reference_id: "stub-reference",
  session_id: "stub-session",
  circuit_id: "stub",
  tier: "research",
  length_m: 1200,
  rotation_deg: 15,
  line: [
    { station_m: 0, x_m: 0, y_m: 0 },
    { station_m: 400, x_m: 400, y_m: 0 },
    { station_m: 600, x_m: 400, y_m: 200 },
    { station_m: 1000, x_m: 0, y_m: 200 },
    { station_m: 1200, x_m: 0, y_m: 0 },
  ],
  timing_lines: [],
  markers: [],
  zones: [],
  provenance: {
    data_kind: "provider",
    source: "stub",
    source_version: null,
    method_version: "stub",
    input_fingerprint: "stub",
    source_refs: [],
    evidence_scope: "development",
  },
};

const projector = makeProjector(reference.line, reference.rotation_deg, { w: 1000, h: 620, pad: 80 });
const radius = 6378137;
const centreLat = 0.6;
const centreLon = -1.2;
const localScale = 1 / Math.cos(centreLat);
const centreX = radius * centreLon;
const centreY = radius * Math.log(Math.tan(Math.PI / 4 + centreLat / 2));
const turn = 0.2;
const coords = (stationM: number, x: number, y: number) => ({
  stationM,
  latitude: (2 * Math.atan(Math.exp((centreY + localScale * (Math.sin(turn) * x + Math.cos(turn) * y)) / radius)) - Math.PI / 2) * 180 / Math.PI,
  longitude: (centreX + localScale * (Math.cos(turn) * x - Math.sin(turn) * y)) / radius * 180 / Math.PI,
  source: "Stub survey",
});

const registration = {
  sessionId: reference.session_id,
  referenceId: reference.reference_id,
  attribution: "Stub imagery contributors",
  fit: [coords(0, 0, 0), coords(400, 400, 0), coords(600, 400, 200)],
  check: [coords(1000, 0, 200)],
};

const plan = (regs: unknown = [registration], apiKey = "stub-scope-key") =>
  makeSatellitePlan(reference, projector, apiKey, JSON.stringify(regs));

describe("registered satellite tile plan", () => {
  it("admits browser-reviewed visual evidence without reporting precision", () => {
    const visual = {
      ...registration,
      classification: "visual",
      check: [],
      fit: Array.from({ length: 12 }, (_, i) => {
        const station = i * 100;
        const { x, y } = stationToXY(reference.line, station, reference.length_m)!;
        return coords(station, x, y);
      }),
      visualEvidence: { p95M: 4, maxM: 12, accepted: true, browserReview: "Desktop and expanded pavement review" },
    };
    expect(plan([visual])?.checkMaxM).toBeNull();
    expect(measureSatelliteRegistration(reference, JSON.stringify([visual]))).toBeNull();
    expect(plan([{ ...visual, classification: "incompatible" }])).toBeNull();
    expect(plan([{ ...visual, visualEvidence: { p95M: 4, maxM: 12 } }])).toBeNull();
    expect(plan([{ ...visual, visualEvidence: { ...visual.visualEvidence, accepted: false } }])).toBeNull();
    expect(plan([{ ...visual, visualEvidence: { ...visual.visualEvidence, maxM: 20 } }])).toBeNull();
    const widePavement = { ...visual.visualEvidence, p95M: 7.2, maxM: 14.1 };
    expect(plan([{ ...visual, visualEvidence: widePavement }])).toBeNull();
    const reviewedPavement = { p95LimitM: 8, maxLimitM: 16, evidence: "Expanded pavement review" };
    expect(plan([{ ...visual, visualEvidence: { ...widePavement, reviewedPavement } }])).not.toBeNull();
    expect(plan([{ ...visual, visualEvidence: { ...widePavement, reviewedPavement, maxM: 16.1 } }])).toBeNull();
    const invalidReview = { ...reviewedPavement, maxLimitM: 20 };
    expect(plan([{ ...visual, visualEvidence: { ...widePavement, reviewedPavement: invalidReview } }])).toBeNull();
    expect(plan([{ ...visual, visualEvidence: {
      ...widePavement, reviewedPavement: { ...reviewedPavement, evidence: " " },
    } }])).toBeNull();
    const archived = plan([{ ...visual, archiveRelease: 47471 }]);
    expect(plan([{ ...visual, archiveRelease: 47471 }], "")).toEqual(archived);
    expect(archived?.matrix).toEqual(plan([visual])?.matrix);
    expect(archived?.tiles.length).toBeGreaterThan(0);
    expect(archived?.tiles.length).toBeLessThanOrEqual(25);
    for (const tile of archived?.tiles ?? []) {
      const url = new URL(tile.href);
      expect(url.origin).toBe("https://wayback.maptiles.arcgis.com");
      expect(url.pathname).toMatch(new RegExp(`/tile/47471/${tile.level}/${tile.row}/${tile.column}$`));
      expect(url.search).toBe("");
    }
    expect(plan([{ ...visual, archiveRelease: "47471?token=invalid" }])).toBeNull();
    expect(plan([{ ...visual, archiveRelease: -1 }])).toBeNull();
  });

  it("requires a credential and one unique exact session/reference registration", () => {
    expect(plan([registration], "")).toBeNull();
    expect(plan([registration], "bad key?token=override")).toBeNull();
    expect(plan([{ ...registration, sessionId: "different session" }])).toBeNull();
    expect(plan([{ ...registration, referenceId: "different layout version" }])).toBeNull();
    expect(plan([registration, registration])).toBeNull();
    expect(makeSatellitePlan(reference, projector, "stub-scope-key", "{")).toBeNull();
  });

  it("rejects synthetic/missing geometry, missing attribution, and clustered controls", () => {
    expect(makeSatellitePlan(
      { ...reference, provenance: { ...reference.provenance, data_kind: "synthetic" } },
      projector, "stub-scope-key", JSON.stringify([registration]),
    )).toBeNull();
    expect(makeSatellitePlan({ ...reference, line: [] }, projector, "stub-scope-key", JSON.stringify([registration]))).toBeNull();
    expect(plan([{ ...registration, attribution: "" }])).toBeNull();
    expect(plan([{ ...registration, fit: [coords(0, 0, 0), coords(40, 40, 0), coords(99, 99, 0)] }])).toBeNull();
    expect(plan([{ ...registration, fit: [coords(0, 0, 0), coords(20, 20, 0), coords(1180, 0, 20)] }])).toBeNull();
  });

  it("fails closed for an unsupported fit or a displaced held-out checkpoint", () => {
    expect(plan([{ ...registration, fit: [coords(0, 0, 0), coords(400, 460, 0), coords(600, 400, 200)] }])).toBeNull();
    expect(plan([{ ...registration, check: [coords(1000, 0, 225)] }])).toBeNull();
    expect(plan([{ ...registration, check: [registration.fit[0]] }])).toBeNull();
    expect(plan([{ ...registration, check: [{ ...registration.check[0], source: "" }] }])).toBeNull();
  });

  it("reports the individual checkpoint failures without needing a tile credential", () => {
    const json = JSON.stringify([{
      ...registration,
      check: [registration.check[0], coords(800, 200, 209)],
    }]);
    const measurement = measureSatelliteRegistration(reference, json);
    expect(measurement?.accepted).toBe(false);
    expect(measurement?.fitRmsM).toBeLessThan(1e-6);
    expect(measurement?.checkErrorsM[0]).toBeLessThan(1e-6);
    expect(measurement?.checkErrorsM[1]).toBeCloseTo(9, 2);
    expect(measurement?.checkMaxM).toBe(measurement?.checkErrorsM[1]);
    expect(makeSatellitePlan(reference, projector, "stub-scope-key", json)).toBeNull();
  });

  it("maps authenticated tiles through the original analytical projector without deformation", () => {
    const original = JSON.stringify(reference);
    const result = plan();
    expect(result).not.toBeNull();
    expect(result?.attribution).toBe("Powered by Esri · Stub imagery contributors");
    expect(result?.fitRmsM).toBeLessThan(1e-6);
    expect(result?.checkMaxM).toBeLessThan(1e-6);
    expect(result?.tiles.length).toBeGreaterThan(0);
    expect(result?.tiles.length).toBeLessThanOrEqual(25);
    const tile = result!.tiles[0];
    const tileUrl = new URL(tile.href);
    expect(tileUrl.origin).toBe("https://ibasemaps-api.arcgis.com");
    expect(tileUrl.pathname).toBe(`/arcgis/rest/services/World_Imagery/MapServer/tile/${tile.level}/${tile.row}/${tile.column}`);
    expect(tileUrl.searchParams.get("token")).toBe("stub-scope-key");
    expect(tileUrl.searchParams.get("blankTile")).toBe("false");
    const [a, b, c, d, e, f] = result!.matrix;
    expect(Math.hypot(a, b)).toBeCloseTo(Math.hypot(c, d));
    expect(a * c + b * d).toBeCloseTo(0);
    const n = 2 ** tile.level;
    const x = n * (0.5 + centreX / (2 * Math.PI * radius)) - result!.origin[0];
    const y = n * (0.5 - centreY / (2 * Math.PI * radius)) - result!.origin[1];
    const expected = projector.toScreen(0, 0);
    expect(a * x + c * y + e).toBeCloseTo(expected[0], 6);
    expect(b * x + d * y + f).toBeCloseTo(expected[1], 6);
    expect(JSON.stringify(reference)).toBe(original);
  });

  it.each([{ w: 1000, h: 370, pad: 60 }, { w: 1000, h: 870, pad: 130 }])(
    "covers the resized viewBox with local tile coordinates (%o)",
    (box) => {
      const resized = makeProjector(reference.line, reference.rotation_deg, box);
      const result = makeSatellitePlan(reference, resized, "stub-scope-key", JSON.stringify([registration]));
      expect(result).not.toBeNull();
      const { origin, matrix: [a, b, c, d, e, f], tiles } = result!;
      const n = 2 ** tiles[0].level;
      const x = n * (0.5 + centreX / (2 * Math.PI * radius)) - origin[0];
      const y = n * (0.5 - centreY / (2 * Math.PI * radius)) - origin[1];
      const expected = resized.toScreen(0, 0);
      expect(a * x + c * y + e).toBeCloseTo(expected[0], 6);
      expect(b * x + d * y + f).toBeCloseTo(expected[1], 6);
      const determinant = a * d - b * c;
      const tileIndexes = new Set(tiles.map(({ column, row }) => `${column}/${row}`));
      for (const [u, v] of [[0, 0], [box.w, 0], [box.w, box.h], [0, box.h]]) {
        const column = origin[0] + Math.floor((d * (u - e) - c * (v - f)) / determinant);
        const row = origin[1] + Math.floor((-b * (u - e) + a * (v - f)) / determinant);
        expect(tileIndexes.has(`${column}/${row}`)).toBe(true);
      }
    },
  );
});
