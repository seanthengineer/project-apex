import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

import type {
  Comparison,
  FixtureFile,
  Measurement,
  Provenance,
  Role,
  ZoneObservations,
} from "./contract";
import { takeaway } from "./takeaway";

const MINUS = "−";
const EM_DASH = String.fromCharCode(0x2014);
// The retired research caveat: it must not come back.
const CORNER_CAVEAT =
  "Corner-time allocation is unavailable: these observations do not show where lap time was gained.";
const CAUSAL = /\b(because|caused?|due to|thanks to|led to|resulted? in|gained time in)\b/i;

const NAMES: Record<Role, { code: string; name: string }> = {
  A: { code: "NOR", name: "Lando Norris" },
  B: { code: "VER", name: "Max Verstappen" },
};

const PROV: Provenance = {
  data_kind: "provider",
  source: "test",
  source_version: null,
  method_version: "t",
  input_fingerprint: "f",
  source_refs: [],
  evidence_scope: "development",
};

function comparison(over: Partial<Comparison> = {}): Comparison {
  return {
    comparison_id: "c",
    session_id: "s",
    mode: "official",
    battle_id: null,
    status: "complete",
    reasons: [],
    reference_id: "r",
    roles: { A: null, B: null },
    timing_delta: { lap_ms: -160, sector_ms: [0, 0, -160] },
    classification: null,
    channels: [],
    durations: { A: null, B: null },
    alignment: { A: "research", B: "research" },
    elapsed_end_ms: null,
    availability: {},
    provenance: PROV,
    ...over,
  };
}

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

function zone(observations: Measurement[]): ZoneObservations {
  return { comparison_id: "c", reference_id: "r", zone_id: 1, observations, downstream: [], reasons: [] };
}

const within = (quantity: string, label: string) =>
  m({ quantity, label, scope: "pair", limitations: ["No resolved difference."], range_low: -1, range_high: 1 });

function allText(t: { headline: string; body: string[]; caveats: string[] }) {
  return [t.headline, ...t.body, ...t.caveats].join("\n");
}

describe("takeaway headline", () => {
  it("uses official delta and names faster role", () => {
    const t = takeaway(comparison({ timing_delta: { lap_ms: -160, sector_ms: [0, 0, -160] } }), NAMES, null, null);
    expect(t.headline).toBe("NOR was 0.160 s faster on the official lap time");
    const b = takeaway(comparison({ timing_delta: { lap_ms: 1600, sector_ms: [0, 0, 1600] } }), NAMES, null, null);
    expect(b.headline).toBe("VER was 1.600 s faster on the official lap time");
    const ms = takeaway(comparison({ timing_delta: { lap_ms: 12, sector_ms: [0, 0, 12] } }), NAMES, null, null);
    expect(ms.headline).toBe("VER was 0.012 s faster on the official lap time");
    const long = takeaway(comparison({ timing_delta: { lap_ms: -12345, sector_ms: [0, 0, 0] } }), NAMES, null, null);
    expect(long.headline).toBe("NOR was 12.345 s faster on the official lap time");
  });

  it("tie says level on official time", () => {
    const t = takeaway(comparison({ timing_delta: { lap_ms: 0, sector_ms: [0, 0, 0] } }), NAMES, null, null);
    expect(t.headline).toBe("Level on official lap time");
  });

  it("says the difference is unavailable when the official delta is missing", () => {
    expect(takeaway(comparison({ timing_delta: null }), NAMES, null, null).headline).toBe(
      "Official lap-time difference unavailable",
    );
    expect(
      takeaway(comparison({ timing_delta: { lap_ms: null, sector_ms: [null, null, null] } }), NAMES, null, null)
        .headline,
    ).toBe("Official lap-time difference unavailable");
  });

  it("does not take the headline from observations", () => {
    const z = zone([m({ quantity: "min_speed_kmh", scope: "pair", value: 9 })]);
    const t = takeaway(comparison({ timing_delta: { lap_ms: 20, sector_ms: [0, 0, 20] } }), NAMES, z, "Zone 1");
    expect(t.headline).toBe("VER was 0.020 s faster on the official lap time");
  });
});

describe("takeaway body", () => {
  it("names a measured descriptive difference for the selected zone", () => {
    const z = zone([
      m({ quantity: "min_speed_kmh", label: "minimum sampled speed", scope: "pair", value: 3.4 }),
    ]);
    const t = takeaway(comparison(), NAMES, z, "Zone 1");
    expect(t.body).toEqual(["In Zone 1, NOR's minimum sampled speed was 3.4 km/h higher than VER's (Measured)."]);
  });

  it("states a negative difference as lower and an event station as earlier or later", () => {
    const z = zone([
      m({ quantity: "min_speed_kmh", label: "minimum sampled speed", scope: "pair", value: -2.5 }),
      m({
        quantity: "brake_on",
        label: "braking onset (brake on)",
        phase: "braking",
        unit: "m",
        scope: "pair",
        value: 5,
        resolution: 1,
      }),
    ]);
    const t = takeaway(comparison(), NAMES, z, "Zone 2");
    expect(t.body).toContain("In Zone 2, NOR's minimum sampled speed was 2.5 km/h lower than VER's (Measured).");
    expect(t.body).toContain("In Zone 2, NOR's braking onset (brake on) was 5 m later than VER's (Measured).");
  });

  it("no directional claim from within-resolution pair", () => {
    const z = zone([within("min_speed_kmh", "minimum sampled speed")]);
    const t = takeaway(comparison(), NAMES, z, "Zone 1");
    const text = t.body.join(" ");
    expect(text).toContain("no resolved difference");
    expect(text).toContain("minimum sampled speed");
    expect(text).not.toMatch(/higher|lower|earlier|later|faster|slower|more|less/);
  });

  it("does not report exploratory or unavailable pairs as differences", () => {
    const z = zone([
      m({
        quantity: "min_speed_kmh",
        label: "minimum sampled speed",
        scope: "pair",
        evidence_level: "exploratory",
        range_low: -4,
        range_high: 1,
      }),
      m({ quantity: "brake_on", label: "braking onset", scope: "pair", evidence_level: "unavailable" }),
    ]);
    const t = takeaway(comparison(), NAMES, z, "Zone 1");
    expect(t.body).toEqual([]);
  });

  it("writes at most three body sentences and still reports within-resolution quantities", () => {
    const many = ["a", "b", "c", "d", "e"].map((q, i) =>
      m({ quantity: `q${q}`, label: `quantity ${q}`, scope: "pair", value: i + 1 }),
    );
    const t1 = takeaway(comparison(), NAMES, zone(many), "Zone 1");
    expect(t1.body).toHaveLength(3);
    const t2 = takeaway(comparison(), NAMES, zone([...many, within("w", "quantity w")]), "Zone 1");
    expect(t2.body.length).toBeLessThanOrEqual(3);
    expect(t2.body.join(" ")).toContain("quantity w");
    expect(t2.body.join(" ")).toContain("no resolved difference");
  });

  it("adds no body without a selected zone and names a generic zone when no label is given", () => {
    expect(takeaway(comparison(), NAMES, null, null).body).toEqual([]);
    const z = zone([m({ quantity: "min_speed_kmh", label: "minimum sampled speed", scope: "pair", value: 1.2 })]);
    expect(takeaway(comparison(), NAMES, z, null).body[0]).toBe(
      "In the selected zone, NOR's minimum sampled speed was 1.2 km/h higher than VER's (Measured).",
    );
  });

  it("does not put an approximate (exploratory) pair in a sentence, even with a value", () => {
    const z = zone([
      m({ quantity: "min_speed_kmh", label: "minimum sampled speed", scope: "pair", evidence_level: "exploratory", value: 3.4 }),
    ]);
    expect(takeaway(comparison(), NAMES, z, "Zone 1").body).toEqual([]);
  });

  it("does not use A or B scope records or the corner_time row", () => {
    const z = zone([
      m({ quantity: "min_speed_kmh", label: "minimum sampled speed", scope: "A", value: 130 }),
      m({ quantity: "corner_time", label: "Corner-time allocation", phase: "corner", unit: "ms", scope: "pair", value: -80 }),
    ]);
    expect(takeaway(comparison(), NAMES, z, "Zone 1").body).toEqual([]);
  });
});

describe("takeaway with one driver on both sides", () => {
  const SAME: Record<Role, { code: string; name: string; lap?: string }> = {
    A: { code: "VER", name: "Max Verstappen", lap: "lap 14" },
    B: { code: "VER", name: "Max Verstappen", lap: "lap 16" },
  };
  const z = zone([
    m({ quantity: "min_speed_kmh", label: "minimum sampled speed", scope: "pair", value: -3.4 }),
  ]);

  it("tells the two laps apart in the headline and the body", () => {
    const t = takeaway(comparison({ timing_delta: { lap_ms: -160, sector_ms: [0, 0, -160] } }), SAME, z, "Zone 3");
    expect(t.headline).toBe("VER (lap 14) was 0.160 s faster on the official lap time");
    expect(t.body).toEqual([
      "In Zone 3, VER (lap 14)'s minimum sampled speed was 3.4 km/h lower than VER (lap 16)'s (Measured).",
    ]);
    const b = takeaway(comparison({ timing_delta: { lap_ms: 160, sector_ms: [0, 0, 160] } }), SAME, null, null);
    expect(b.headline).toBe("VER (lap 16) was 0.160 s faster on the official lap time");
  });

  it("falls back to lap A and lap B when no lap names are given", () => {
    const bare = { A: { code: "VER", name: "Max Verstappen" }, B: { code: "VER", name: "Max Verstappen" } };
    const t = takeaway(comparison(), bare, z, "Zone 3");
    expect(t.headline).toBe("VER (lap A) was 0.160 s faster on the official lap time");
    expect(t.body[0]).toContain("VER (lap A)'s minimum sampled speed was 3.4 km/h lower than VER (lap B)'s");
  });

  it("leaves distinct driver codes plain even when lap names are given", () => {
    const t = takeaway(
      comparison(),
      { A: { ...NAMES.A, lap: "lap 14" }, B: { ...NAMES.B, lap: "lap 16" } },
      null,
      null,
    );
    expect(t.headline).toBe("NOR was 0.160 s faster on the official lap time");
  });

  it("keeps causal wording out of the disambiguated text", () => {
    const t = takeaway(comparison(), SAME, z, "Zone 3");
    expect([t.headline, ...t.body, ...t.caveats].join("\n")).not.toMatch(CAUSAL);
  });
});

describe("takeaway caveats", () => {
  it("carries no research caveat: the single site disclaimer covers approximation", () => {
    expect(takeaway(comparison(), NAMES, null, null).caveats).toEqual([]);
    expect(takeaway(comparison({ status: "limited" }), NAMES, null, null).caveats).toEqual([]);
    expect(takeaway(comparison(), NAMES, null, null).caveats.join(" ")).not.toMatch(/allocation/i);
  });

  it("labels synthetic data and omits the label for provider data", () => {
    const syn = takeaway(
      comparison({ provenance: { ...PROV, data_kind: "synthetic", evidence_scope: "synthetic" } }),
      NAMES,
      null,
      null,
    );
    expect(syn.caveats).toContain("Synthetic development data.");
    const real = takeaway(comparison(), NAMES, null, null);
    expect(real.caveats).not.toContain("Synthetic development data.");
  });

  it("carries the reasons of a limited comparison", () => {
    const t = takeaway(
      comparison({ status: "limited", reasons: [{ code: "gap", message: "Lap B has a telemetry gap." }] }),
      NAMES,
      null,
      null,
    );
    expect(t.caveats).toContain("Lap B has a telemetry gap.");
  });
});

describe("takeaway rejected comparison", () => {
  it("rejected comparison explains reason", () => {
    const t = takeaway(
      comparison({
        status: "rejected",
        timing_delta: null,
        reasons: [
          { code: "no_telemetry", message: "No telemetry is available for lap A." },
          { code: "same_driver", message: "Both laps belong to one driver." },
        ],
      }),
      NAMES,
      null,
      null,
    );
    expect(t.headline).toBe("This battle cannot be compared");
    // The reason is written once, in the status area, not repeated in the takeaway.
    expect(t.body).toEqual([]);
    expect(allText(t)).not.toContain("No telemetry is available for lap A.");
  });

  it("does not state a lap-time winner for a rejected comparison even if a delta is present", () => {
    const t = takeaway(comparison({ status: "rejected" }), NAMES, null, null);
    expect(t.headline).toBe("This battle cannot be compared");
    expect(allText(t)).not.toContain("faster");
  });
});

describe("takeaway wording", () => {
  it("no causal verbs (because, caused, due to)", () => {
    const z = zone([
      m({ quantity: "min_speed_kmh", label: "minimum sampled speed", scope: "pair", value: 3.4 }),
      m({ quantity: "exit_ref_speed_kmh", label: "speed at reference exit", phase: "exit", scope: "pair", value: -1.2 }),
      within("end_speed_kmh", "speed at zone end"),
    ]);
    const cases = [
      takeaway(comparison(), NAMES, z, "Zone 1"),
      takeaway(comparison({ timing_delta: { lap_ms: 0, sector_ms: [0, 0, 0] } }), NAMES, z, "Zone 1"),
      takeaway(comparison({ timing_delta: null }), NAMES, z, "Zone 1"),
      takeaway(comparison({ status: "rejected", reasons: [{ code: "x", message: "Not enough laps." }] }), NAMES, null, null),
      takeaway(
        comparison({ provenance: { ...PROV, data_kind: "synthetic", evidence_scope: "synthetic" } }),
        NAMES,
        z,
        "Zone 1",
      ),
    ];
    for (const t of cases) {
      const text = allText(t);
      expect(text).not.toMatch(CAUSAL);
      expect(text).not.toContain(EM_DASH);
      expect(text).not.toMatch(/-\d/); // negatives use U+2212 when shown
    }
    expect(MINUS).toBe("−");
  });

  it("reads the workstation fixture without causal wording or invented zone claims", () => {
    const here = path.dirname(fileURLToPath(import.meta.url));
    const fixture = JSON.parse(
      readFileSync(path.resolve(here, "../../../contracts/trackside/v1/fixtures/workstation.json"), "utf8"),
    ) as FixtureFile;
    const comps = Object.entries(fixture.responses).filter(([k]) => k.includes("/comparison?"));
    expect(comps.length).toBeGreaterThan(0);
    for (const [, env] of comps) {
      const c = (env as { data: Comparison }).data;
      const zoneKey = Object.keys(fixture.responses).find((k) => k.includes(`/comparisons/${c.comparison_id}/zones/1`));
      const z = zoneKey ? (fixture.responses[zoneKey] as { data: ZoneObservations }).data : null;
      const t = takeaway(c, NAMES, z, "Zone 1");
      const text = allText(t);
      expect(text).not.toMatch(CAUSAL);
      expect(t.caveats).not.toContain(CORNER_CAVEAT);
      if (c.provenance.data_kind === "synthetic") expect(t.caveats).toContain("Synthetic development data.");
    }
  });
});
