import { describe, expect, it } from "vitest";

import type { Reference, Zone } from "./contract";
import { VIEW, buildMapGeometry, frameAt, inZone, nearestStation, outwardNormal, zoneAt, zoneMid, zonePath } from "./mapgeom";

const SQUARE: Reference = {
  reference_id: "sq",
  session_id: "s",
  circuit_id: null,
  tier: "research",
  length_m: 400,
  rotation_deg: 0,
  line: [
    { station_m: 0, x_m: 0, y_m: 0 },
    { station_m: 100, x_m: 100, y_m: 0 },
    { station_m: 200, x_m: 100, y_m: 100 },
    { station_m: 300, x_m: 0, y_m: 100 },
    { station_m: 400, x_m: 0, y_m: 0 },
  ],
  timing_lines: [],
  markers: [],
  zones: [],
  provenance: {
    data_kind: "synthetic",
    source: "test",
    source_version: null,
    method_version: "t",
    input_fingerprint: "t",
    source_refs: [],
    evidence_scope: "synthetic",
  },
};

const zone = (id: number, start_m: number, end_m: number): Zone => ({
  zone_id: id,
  label: `Zone ${id}`,
  corner_labels: [],
  start_m,
  end_m,
  entry_m: null,
  min_speed_ref_m: start_m,
  exit_m: null,
});

describe("buildMapGeometry", () => {
  it("fits the line inside the view box with padding and north up", () => {
    const g = buildMapGeometry(SQUARE)!;
    expect(g.points).toHaveLength(5);
    for (const p of g.points) {
      expect(p.x).toBeGreaterThanOrEqual(VIEW.pad - 1e-6);
      expect(p.x).toBeLessThanOrEqual(VIEW.w - VIEW.pad + 1e-6);
      expect(p.y).toBeGreaterThanOrEqual(VIEW.pad - 1e-6);
      expect(p.y).toBeLessThanOrEqual(VIEW.h - VIEW.pad + 1e-6);
    }
    // (0,0) is the south-west corner; (0,100) is north of it, so smaller y on screen.
    expect(g.points[3].y).toBeLessThan(g.points[0].y);
    expect(g.d.startsWith("M")).toBe(true);
    expect(g.unitsPerMetre).toBeGreaterThan(0);
  });

  it("closes an open line back to the start at the lap length", () => {
    const open: Reference = { ...SQUARE, line: SQUARE.line.slice(0, 4) };
    const g = buildMapGeometry(open)!;
    expect(g.points).toHaveLength(5);
    expect(g.points[4].station).toBe(400);
    expect(g.points[4].x).toBeCloseTo(g.points[0].x);
  });

  it("returns null for a degenerate line", () => {
    expect(buildMapGeometry({ ...SQUARE, line: [SQUARE.line[0]] })).toBeNull();
  });

  it("applies the display rotation", () => {
    const g0 = buildMapGeometry(SQUARE)!;
    const g90 = buildMapGeometry({ ...SQUARE, rotation_deg: 90 })!;
    // Counter-clockwise quarter turn about the centroid: the first (south-west) corner goes south-east.
    expect(g0.points[0].x).toBeLessThan(g0.points[1].x);
    expect(g90.points[0].x).toBeGreaterThan(g90.points[3].x);
    expect(g90.points[0].y).toBeGreaterThan(g90.points[3].y - 1e-6);
  });
});

describe("frameAt and outwardNormal", () => {
  it("gives the position, travel direction and a left normal on screen", () => {
    const g = buildMapGeometry(SQUARE)!;
    const f = frameAt(g, SQUARE, 50)!;
    // Heading east along the bottom edge: travel (1, 0) on screen, left of travel is up (0, -1).
    expect(f.tx).toBeCloseTo(1);
    expect(f.ty).toBeCloseTo(0);
    expect(f.nx).toBeCloseTo(0);
    expect(f.ny).toBeCloseTo(-1);
    const out = outwardNormal(g, f);
    // The bottom edge's outside is down on screen: the normal flips.
    expect(out.y).toBeCloseTo(1);
  });
});

describe("nearestStation", () => {
  it("finds the station of the nearest point and its distance", () => {
    const g = buildMapGeometry(SQUARE)!;
    const f = frameAt(g, SQUARE, 150)!;
    const hit = nearestStation(g, f.x + 3, f.y)!;
    expect(hit.stationM).toBeCloseTo(150, 0);
    expect(hit.distance).toBeCloseTo(3);
  });
});

describe("zones", () => {
  it("contains stations including a span that wraps the start/finish line", () => {
    const z = zone(1, 350, 50);
    expect(inZone(z, 10, 400)).toBe(true);
    expect(inZone(z, 360, 400)).toBe(true);
    expect(inZone(z, 200, 400)).toBe(false);
    expect(inZone(zone(2, 0, 400), 123, 400)).toBe(true);
    expect(zoneAt([zone(1, 0, 100), zone(2, 100, 200)], 100, 400)?.zone_id).toBe(2);
    expect(zoneAt([zone(1, 0, 100)], 250, 400)).toBeNull();
  });

  it("finds the middle of a plain and of a wrapping zone", () => {
    expect(zoneMid(zone(1, 100, 200), 400)).toBe(150);
    expect(zoneMid(zone(2, 350, 50), 400)).toBe(0);
  });

  it("draws a zone as a segment of the line", () => {
    const g = buildMapGeometry(SQUARE)!;
    const d = zonePath(g, SQUARE, zone(1, 50, 150));
    // Start on the first edge, pass the corner at 100 m, end on the second edge.
    expect(d.match(/L/g)).toHaveLength(2);
    expect(d.startsWith("M")).toBe(true);
    expect(zonePath(g, SQUARE, zone(2, 100, 100))).toBe("");
  });
});
