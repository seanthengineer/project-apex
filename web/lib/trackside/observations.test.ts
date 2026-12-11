import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

import type { FixtureFile, Measurement, Provenance, ZoneObservations } from "./contract";
import { downstreamRows, inspectorRows, isApproximate, pairReading, recordReading } from "./observations";

const MINUS = "−";

const PROV: Provenance = {
  data_kind: "synthetic",
  source: "test",
  source_version: null,
  method_version: "t",
  input_fingerprint: "f",
  source_refs: [],
  evidence_scope: "synthetic",
};

function m(over: Partial<Measurement> & Pick<Measurement, "quantity" | "scope">): Measurement {
  return {
    label: over.quantity,
    phase: "minimum",
    unit: "km/h",
    value: null,
    range_low: null,
    range_high: null,
    range_kind: null,
    per_method: {},
    resolution: 0.1,
    samples: { n_a: 1, n_b: 1, spatial_step_m: null },
    missing: [],
    evidence_level: "measured",
    limitations: [],
    provenance: PROV,
    claim_id: null,
    offset_m: null,
    station_m: null,
    ...over,
  };
}

function zone(observations: Measurement[], downstream: Measurement[] = []): ZoneObservations {
  return {
    comparison_id: "c",
    reference_id: "r",
    zone_id: 1,
    observations,
    downstream,
    reasons: [],
  };
}

describe("pairReading", () => {
  it("shows a directional measured pair as A minus B with sign and unit", () => {
    const r = pairReading(m({ quantity: "min_speed_kmh", scope: "pair", value: -3.4 }));
    expect(r.kind).toBe("directional");
    expect(r.text).toBe(`${MINUS}3.4 km/h`);
    const p = pairReading(m({ quantity: "min_speed_kmh", scope: "pair", value: 2.25 }));
    expect(p.text).toBe("+2.3 km/h");
  });

  it('within resolution reads "Within resolution"', () => {
    const r = pairReading(
      m({
        quantity: "min_speed_kmh",
        scope: "pair",
        value: null,
        range_low: -1,
        range_high: 1,
        limitations: ["No resolved difference."],
      }),
    );
    expect(r).toEqual({ kind: "within", text: "Within resolution" });
    const noRange = pairReading(
      m({ quantity: "min_speed_kmh", scope: "pair", limitations: ["No resolved difference."] }),
    );
    expect(noRange.kind).toBe("within");
    expect(noRange.text).toBe("Within resolution");
  });

  it("exploratory shows its value as given (the Approx. mark is added by the table)", () => {
    const r = pairReading(
      m({
        quantity: "min_speed_kmh",
        scope: "pair",
        evidence_level: "exploratory",
        value: -3.4,
        range_low: -4,
        range_high: 1,
        resolution: 0.1,
      }),
    );
    expect(r.kind).toBe("exploratory");
    expect(r.text).toBe(`${MINUS}3.4 km/h`);
    expect(r.text).not.toMatch(/exploratory/i);
  });

  it("exploratory without a single value falls back to its range, with no direction word", () => {
    const r = pairReading(
      m({
        quantity: "min_speed_kmh",
        scope: "pair",
        evidence_level: "exploratory",
        range_low: -4,
        range_high: 1,
        resolution: 2,
      }),
    );
    expect(r.kind).toBe("exploratory");
    expect(r.text).toBe(`${MINUS}4 to +1 km/h`);
  });

  it("keeps a reversed range with a short direction note and leaves diagnostics to technical detail", () => {
    const r = pairReading(
      m({
        quantity: "min_speed_kmh",
        scope: "pair",
        evidence_level: "exploratory",
        value: null,
        range_low: -4,
        range_high: 1,
        resolution: 2,
        limitations: ["Direction differs between alignment methods.",
          "Range compares matching alignment methods.", "car_feed_continuity=pass; G2 alignment:reversed"],
      }),
    );
    expect(r.kind).toBe("exploratory");
    expect(r.text).toBe(`${MINUS}4 to +1 km/h. Direction differs between alignment methods.`);
    const other = pairReading(
      m({
        quantity: "min_speed_kmh",
        scope: "pair",
        evidence_level: "exploratory",
        range_low: -4,
        range_high: 1,
        resolution: 2,
        limitations: ["Some other reason."],
      }),
    );
    expect(other.text).toBe(`${MINUS}4 to +1 km/h`);
    expect(r.text).not.toContain("No resolved difference");
    expect(r.text).not.toContain("Within resolution");
  });

  it("within resolution (value null, 'No resolved difference.') keeps no direction and no range text", () => {
    const r = pairReading(
      m({
        quantity: "min_speed_kmh",
        scope: "pair",
        evidence_level: "exploratory",
        value: null,
        range_low: -1,
        range_high: 1,
        limitations: ["No resolved difference."],
      }),
    );
    expect(r).toEqual({ kind: "within", text: "Within resolution" });
  });

  it("an exploratory pair that is within resolution keeps no direction", () => {
    const r = pairReading(
      m({
        quantity: "min_speed_kmh",
        scope: "pair",
        evidence_level: "exploratory",
        value: 0.2,
        limitations: ["No resolved difference."],
      }),
    );
    expect(r).toEqual({ kind: "within", text: "Within resolution" });
  });

  it("exploratory without a value or a range is Unavailable", () => {
    const r = pairReading(
      m({ quantity: "min_speed_kmh", scope: "pair", evidence_level: "exploratory" }),
    );
    expect(r).toEqual({ kind: "unavailable", text: "Unavailable" });
  });

  it("unavailable never 0", () => {
    const r = pairReading(
      m({
        quantity: "brake_on",
        scope: "pair",
        unit: "m",
        evidence_level: "unavailable",
        missing: ["telemetry_gaps"],
        // a limitation of the within-resolution kind must not turn this into a reading
        limitations: ["No resolved difference."],
      }),
    );
    expect(r).toEqual({ kind: "unavailable", text: "Unavailable" });
    expect(pairReading(null)).toEqual({ kind: "unavailable", text: "Unavailable" });
    // a measured record with no value and no within-resolution statement says nothing
    expect(pairReading(m({ quantity: "x", scope: "pair" })).text).toBe("Unavailable");
    for (const p of [
      null,
      m({ quantity: "x", scope: "pair", evidence_level: "unavailable" }),
      m({ quantity: "x", scope: "pair" }),
    ]) {
      expect(pairReading(p).text).not.toMatch(/\b0\b/);
    }
  });

  it("formats station and gear differences", () => {
    expect(
      pairReading(m({ quantity: "brake_on", scope: "pair", unit: "m", value: -5, resolution: 1 })).text,
    ).toBe(`${MINUS}5 m`);
    expect(
      pairReading(m({ quantity: "gear_at_min", scope: "pair", unit: "gear", value: 1, resolution: null }))
        .text,
    ).toBe("+1");
  });
});

describe("inspectorRows", () => {
  const z = zone([
    m({ quantity: "min_speed_kmh", label: "minimum sampled speed", phase: "minimum", scope: "A", value: 130 }),
    m({ quantity: "min_speed_kmh", label: "minimum sampled speed", phase: "minimum", scope: "B", value: 126.6 }),
    m({ quantity: "min_speed_kmh", label: "minimum sampled speed", phase: "minimum", scope: "pair", value: 3.4 }),
    m({ quantity: "brake_on", label: "braking onset (brake on)", phase: "braking", unit: "m", scope: "A", value: 80 }),
    m({ quantity: "entry_speed_max_kmh", label: "highest sampled speed before deceleration", phase: "approach", scope: "A", value: 250 }),
    m({ quantity: "end_speed_kmh", label: "speed at zone end", phase: "straight", scope: "pair", value: -1 }),
    m({ quantity: "exit_accel_ms2", label: "exit acceleration", phase: "recovery", unit: "m/s2", scope: "B", value: 4.1 }),
    m({ quantity: "exit_ref_speed_kmh", label: "speed at reference exit", phase: "exit", scope: "A", value: 170 }),
  ]);

  it("groups A, B and pair records by quantity in the fixed phase order", () => {
    const rows = inspectorRows(z);
    expect(rows.map((r) => r.quantity)).toEqual([
      "entry_speed_max_kmh",
      "brake_on",
      "min_speed_kmh",
      "exit_ref_speed_kmh",
      "exit_accel_ms2",
      "end_speed_kmh",
      "corner_time",
    ]);
    expect(rows.map((r) => r.phase)).toEqual([
      "approach",
      "braking",
      "minimum",
      "exit",
      "recovery",
      "straight",
      "corner",
    ]);
    const min = rows.find((r) => r.quantity === "min_speed_kmh")!;
    expect(min.A?.value).toBe(130);
    expect(min.B?.value).toBe(126.6);
    expect(min.pair?.value).toBe(3.4);
    expect(min.label).toBe("minimum sampled speed");
    expect(min.unit).toBe("km/h");
    const brake = rows.find((r) => r.quantity === "brake_on")!;
    expect(brake.B).toBeNull();
    expect(brake.pair).toBeNull();
  });

  it("orders the known quantities within a phase", () => {
    const rows = inspectorRows(
      zone([
        m({ quantity: "peak_decel_g", phase: "braking", unit: "g", scope: "A", value: 4 }),
        m({ quantity: "brake_on", phase: "braking", unit: "m", scope: "A", value: 80 }),
        m({ quantity: "lift", phase: "braking", unit: "m", scope: "A", value: 70 }),
        m({ quantity: "decel_onset", phase: "braking", unit: "m", scope: "A", value: 75 }),
        m({ quantity: "full_throttle", phase: "recovery", unit: "m", scope: "A", value: 150 }),
        m({ quantity: "pickup", phase: "recovery", unit: "m", scope: "A", value: 120 }),
      ]),
    );
    expect(rows.map((r) => r.quantity).slice(0, 6)).toEqual([
      "decel_onset",
      "lift",
      "brake_on",
      "peak_decel_g",
      "pickup",
      "full_throttle",
    ]);
  });

  it("keeps unknown quantities and appends them after the known order", () => {
    const rows = inspectorRows(
      zone([
        m({ quantity: "new_metric", label: "new metric", phase: "approach", scope: "A", value: 1 }),
        m({ quantity: "min_speed_kmh", phase: "minimum", scope: "A", value: 130 }),
      ]),
    );
    expect(rows.map((r) => r.quantity)).toEqual(["min_speed_kmh", "corner_time", "new_metric"]);
  });

  it("corner_time without a backend record is an Unavailable row named Zone time", () => {
    const absent = inspectorRows(zone([])).find((r) => r.quantity === "corner_time")!;
    expect(absent.label).toBe("Zone time");
    expect(absent.phase).toBe("corner");
    expect(absent.unit).toBe("ms");
    expect(pairReading(absent.pair).text).toBe("Unavailable");
    expect(recordReading(absent.A)).toBe("Unavailable");
    expect(recordReading(absent.B)).toBe("Unavailable");
    expect(inspectorRows(zone([])).filter((r) => r.quantity === "corner_time")).toHaveLength(1);
  });

  it("corner_time supplied unavailable keeps its reason and its backend label", () => {
    const given = inspectorRows(
      zone([
        m({
          quantity: "corner_time",
          label: "Zone time (approximate)",
          phase: "corner",
          unit: "ms",
          scope: "pair",
          evidence_level: "unavailable",
          missing: ["corner_time_unresolved"],
        }),
      ]),
    ).find((r) => r.quantity === "corner_time")!;
    expect(given.label).toBe("Zone time (approximate)");
    expect(given.pair?.missing).toEqual(["corner_time_unresolved"]);
    expect(pairReading(given.pair).text).toBe("Unavailable");
  });

  it("corner_time with an exploratory estimate shows its values under the backend label", () => {
    const row = inspectorRows(
      zone([
        m({ quantity: "corner_time", label: "Zone time (approximate)", phase: "corner", unit: "ms", scope: "A", value: 4210, resolution: 1, evidence_level: "exploratory" }),
        m({ quantity: "corner_time", label: "Zone time (approximate)", phase: "corner", unit: "ms", scope: "B", value: 4290, resolution: 1, evidence_level: "exploratory" }),
        m({ quantity: "corner_time", label: "Zone time (approximate)", phase: "corner", unit: "ms", scope: "pair", value: -80, resolution: 1, evidence_level: "exploratory" }),
      ]),
    ).find((r) => r.quantity === "corner_time")!;
    expect(row.label).toBe("Zone time (approximate)");
    expect(recordReading(row.A)).toBe("4210 ms");
    expect(recordReading(row.B)).toBe("4290 ms");
    expect(pairReading(row.pair)).toEqual({ kind: "exploratory", text: `${MINUS}80 ms` });
    expect(isApproximate(row.A)).toBe(true);
    expect(isApproximate(row.pair)).toBe(true);
  });

  it("ignores cohort records", () => {
    const rows = inspectorRows(
      zone([
        m({ quantity: "min_speed_kmh", scope: "cohort", value: 120 }),
        m({ quantity: "min_speed_kmh", scope: "A", value: 130 }),
      ]),
    );
    const min = rows.find((r) => r.quantity === "min_speed_kmh")!;
    expect(min.A?.value).toBe(130);
    expect(min.B).toBeNull();
    expect(min.pair).toBeNull();
  });
});

describe("downstreamRows", () => {
  const ds = (scope: Measurement["scope"], offset: number, value: number | null, station = 140 + offset) =>
    m({
      quantity: "speed_at_station",
      label: "Downstream speed",
      phase: "straight",
      scope,
      value,
      offset_m: offset,
      station_m: station,
    });

  it("groups by offset in ascending order with station and the three scopes", () => {
    const rows = downstreamRows(
      zone(
        [],
        [
          ds("A", 100, 280),
          ds("B", 100, 276),
          ds("pair", 100, 4),
          ds("A", 0, 190),
          ds("B", 0, 185),
          ds("A", 50, 240),
          ds("pair", 800, -2, 940),
        ],
      ),
    );
    expect(rows.map((r) => r.offsetM)).toEqual([0, 50, 100, 800]);
    expect(rows.map((r) => r.stationM)).toEqual([140, 190, 240, 940]);
    const r100 = rows.find((r) => r.offsetM === 100)!;
    expect(r100.A?.value).toBe(280);
    expect(r100.B?.value).toBe(276);
    expect(r100.pair?.value).toBe(4);
    const r0 = rows.find((r) => r.offsetM === 0)!;
    expect(r0.pair).toBeNull();
    expect(downstreamRows(zone([])).length).toBe(0);
  });

  it("keeps a missing station as null", () => {
    const rows = downstreamRows(zone([], [{ ...ds("A", 50, 200), station_m: null }]));
    expect(rows[0].stationM).toBeNull();
  });
});

describe("workstation fixture", () => {
  it("reads every fixture zone observation without inventing a value", () => {
    const here = path.dirname(fileURLToPath(import.meta.url));
    const fixture = JSON.parse(
      readFileSync(path.resolve(here, "../../../contracts/trackside/v1/fixtures/workstation.json"), "utf8"),
    ) as FixtureFile;
    const keys = Object.keys(fixture.responses).filter((k) => k.includes("/zones/"));
    expect(keys.length).toBeGreaterThan(0);
    for (const k of keys) {
      const env = fixture.responses[k] as { data: ZoneObservations };
      const rows = inspectorRows(env.data);
      const corner = rows.find((r) => r.quantity === "corner_time")!;
      const expected = k.includes("synthetic-elapsed") || k.includes("synthetic-fallback") ? "Unavailable"
        : k.includes("synthetic-swapped") ? "+600 ms" : `${MINUS}600 ms`;
      expect(pairReading(corner.pair).text).toBe(expected);
      if (corner.pair) expect(corner.pair.evidence_level)
        .toBe(expected === "Unavailable" ? "unavailable" : "exploratory");
      for (const r of rows) {
        const reading = pairReading(r.pair);
        if (!r.pair || r.pair.value === null) expect(reading.kind).not.toBe("directional");
      }
    }
  });
});
