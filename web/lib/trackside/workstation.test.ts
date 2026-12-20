import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

import type { Battle, Comparison, Duration, FixtureFile, Lap, LapWeather, Series, SessionDetails, TimingValue } from "./contract";
import {
  battleLabel,
  battleOptionLabel,
  compoundName,
  coversWholeLap,
  durationLabel,
  groupLapsBySegment,
  highestSampledSpeed,
  lapChoiceLabel,
  lapOptionLabel,
  telemetryPending,
  lapTags,
  quickestSelectable,
  roleDuration,
  sectorResult,
  speedText,
  splitName,
  stageMessage,
  timingProvenance,
  trackStatusLabel,
  verificationText,
  weatherRows,
} from "./workstation";
import type { StageInput } from "./workstation";

const here = path.dirname(fileURLToPath(import.meta.url));
const fixture = JSON.parse(
  readFileSync(path.resolve(here, "../../../contracts/trackside/v1/fixtures/workstation.json"), "utf8"),
) as FixtureFile;
const session = (fixture.responses["/sessions/2026_Synthetic_Grand_Prix"] as { data: SessionDetails }).data;
const distance = (
  fixture.responses["/comparisons/synthetic-comparison-v1/series?axis=distance"] as { data: Series }
).data;

function lap(over: Partial<Lap> & { n: number; ms?: number | null }): Lap {
  const base = session.laps[0];
  return {
    ...base,
    lap_id: `lap-${over.n}`,
    lap_number: over.n,
    timing: { ...base.timing, lap: { ...base.timing.lap, value_ms: over.ms === undefined ? 86995 : over.ms } },
    ...over,
  };
}

describe("splitName", () => {
  it("splits a given name from the surname", () => {
    expect(splitName("Max Verstappen")).toEqual({ given: "Max", surname: "Verstappen" });
    expect(splitName("Andrea Kimi Antonelli")).toEqual({ given: "Andrea Kimi", surname: "Antonelli" });
  });
  it("keeps surname particles with the surname", () => {
    expect(splitName("Nyck de Vries")).toEqual({ given: "Nyck", surname: "de Vries" });
    expect(splitName("Frits van der Garde")).toEqual({ given: "Frits", surname: "van der Garde" });
  });
  it("handles a single token and empty text", () => {
    expect(splitName("Verstappen")).toEqual({ given: "", surname: "Verstappen" });
    expect(splitName("  ")).toEqual({ given: "", surname: "" });
  });
});

describe("battleLabel", () => {
  const base = session.battles[0];
  it("includes both ranks and the segment when known", () => {
    expect(battleLabel(base)).toBe("A · Pole, P1 vs P2 (Q3)");
    const b: Battle = {
      ...base,
      code: "B",
      title: "Q3 cut",
      segment: "Q2",
      classification: { ...base.classification, ranks: { A: 10, B: 11 } },
    };
    expect(battleLabel(b)).toBe("B · Q3 cut, P10 vs P11 (Q2)");
  });
  it("omits ranks that are not both known", () => {
    const b: Battle = { ...session.battles[1], classification: { ...session.battles[1].classification, ranks: { A: null, B: null } } };
    expect(battleLabel(b)).toBe("B · Q3 advancement (Q2)");
  });
  it("marks a battle that could not be identified, and no other", () => {
    const rejected = session.battles.find((b) => b.status === "rejected")!;
    expect(battleOptionLabel(rejected)).toBe(`${battleLabel(rejected)} · Not identified`);
    const fallback: Battle = { ...session.battles.find((b) => b.derivation === "provider_fallback")!, status: "complete" };
    // the one short label lives in the lap overview, not in the selector
    expect(battleOptionLabel(fallback)).toBe(battleLabel(fallback));
    const complete: Battle = { ...session.battles[0], status: "complete" };
    expect(battleOptionLabel(complete)).toBe(battleLabel(complete));
  });
  it("tells a limited battle from a complete one before it is chosen", () => {
    const limited: Battle = { ...session.battles[0], status: "limited" };
    expect(battleOptionLabel(limited)).toBe(`${battleLabel(limited)} · Partially available`);
  });
});

describe("laps while their telemetry is checked", () => {
  it("marks a lap whose telemetry is still being checked", () => {
    expect(lapChoiceLabel(lap({ n: 7, telemetry: "unknown" }), true)).toBe("Lap 7 · 1:26.995 · Checking telemetry");
  });
  it("never calls an unchecked lap's source data unavailable", () => {
    const untimed = lap({ n: 6, ms: null, kind: "no_time", telemetry: "unknown", selectable: false });
    expect(lapChoiceLabel(untimed, true)).toBe("Lap 6 · No time · Checking telemetry");
  });
  it("leaves laps whose telemetry is known, and every lap once checking ends, as before", () => {
    expect(lapChoiceLabel(lap({ n: 8, telemetry: "available" }), true)).toBe("Lap 8 · 1:26.995");
    // A provider that never reads lap telemetry (unknown for good) is not being checked.
    expect(lapOptionLabel(lap({ n: 7, telemetry: "unknown" }))).toBe("Lap 7 · 1:26.995");
    const untimed = lap({ n: 6, ms: null, kind: "no_time", telemetry: "unknown", selectable: false });
    expect(lapOptionLabel(untimed)).toBe("Lap 6 · No time · Source data unavailable");
  });
  it("knows a session whose lap telemetry is still being checked by its reason", () => {
    expect(telemetryPending(session)).toBe(false);
    const pending = {
      ...session,
      session: { ...session.session, reasons: [{ code: "telemetry_pending", message: "Lap telemetry is still being checked." }] },
    };
    expect(telemetryPending(pending)).toBe(true);
    expect(telemetryPending(null)).toBe(false);
  });
});

describe("laps", () => {
  it("labels a lap with time, tyre and age", () => {
    const l = lap({ n: 14, ms: 86995, context: { track_status: null, flag_notes: [], tyre_compound: "SOFT", tyre_life_laps: 3, condition_notes: [], weather: null } });
    expect(lapOptionLabel(l)).toBe("Lap 14 · 1:26.995 · Soft, 3 laps");
  });
  it("omits unknown tyre data and says No time for a missing time", () => {
    expect(lapOptionLabel(lap({ n: 5 }))).toBe("Lap 5 · 1:26.995");
    expect(lapOptionLabel(lap({ n: 6, ms: null, kind: "no_time" }))).toBe("Lap 6 · No time");
  });
  it("tags deleted, unverified, out and in laps with a short word and a valid timed lap with none", () => {
    expect(lapOptionLabel(lap({ n: 1, kind: "timed", validity: "valid" }))).toBe("Lap 1 · 1:26.995");
    expect(lapOptionLabel(lap({ n: 2, kind: "timed", validity: "deleted" }))).toBe("Lap 2 · 1:26.995 · Deleted");
    expect(lapOptionLabel(lap({ n: 3, kind: "timed", validity: "unverified" }))).toBe("Lap 3 · 1:26.995 · Unverified");
    expect(lapOptionLabel(lap({ n: 4, kind: "out_lap", validity: "valid" }))).toBe("Lap 4 · 1:26.995 · Out lap");
    expect(lapOptionLabel(lap({ n: 5, kind: "in_lap", validity: "valid" }))).toBe("Lap 5 · 1:26.995 · In lap");
    expect(lapOptionLabel(lap({ n: 6, kind: "out_lap", validity: "deleted" }))).toBe("Lap 6 · 1:26.995 · Out lap · Deleted");
    expect(lapOptionLabel(lap({ n: 7, ms: null, kind: "out_lap", validity: "valid" }))).toBe("Lap 7 · No time · Out lap");
  });
  it("never words unverified as invalid or deleted as valid", () => {
    const text = [
      lapOptionLabel(lap({ n: 1, validity: "unverified" })),
      lapOptionLabel(lap({ n: 2, validity: "deleted" })),
    ].join(" ");
    expect(text).not.toMatch(/invalid/i);
    expect(lapTags(lap({ n: 2, validity: "deleted" }))).not.toContain("Valid");
    expect(lapTags(lap({ n: 1, validity: "unverified" }))).toEqual(["Unverified"]);
  });
  it("adds no tag and no gate for a value this frontend does not know", () => {
    const odd = lap({ n: 8, kind: "something_new" as Lap["kind"], validity: "later" as Lap["validity"] });
    expect(lapTags(odd)).toEqual([]);
    expect(lapOptionLabel(odd)).toBe("Lap 8 · 1:26.995");
  });
  it("lists every lap of the synthetic session, including the ones with no time", () => {
    const labels = session.laps.map(lapOptionLabel);
    expect(labels).toContain("Lap 6 · 9.900 · Deleted");
    expect(labels.some((l) => l.endsWith("Out lap"))).toBe(true);
    expect(labels.some((l) => l.endsWith("Unverified"))).toBe(true);
    expect(labels.some((l) => l.includes("No time"))).toBe(true);
  });
  it("uses singular for one lap and names the compound", () => {
    expect(compoundName("MEDIUM")).toBe("Medium");
    expect(compoundName("")).toBeNull();
    expect(
      lapOptionLabel(lap({ n: 8, context: { track_status: null, flag_notes: [], tyre_compound: "HARD", tyre_life_laps: 1, condition_notes: [], weather: null } })),
    ).toBe("Lap 8 · 1:26.995 · Hard, 1 lap");
  });
  it("groups by segment in order with ungrouped laps last", () => {
    const groups = groupLapsBySegment([
      lap({ n: 9, segment: "Q3" }),
      lap({ n: 2, segment: "Q1" }),
      lap({ n: 4, segment: null }),
      lap({ n: 1, segment: "Q1" }),
    ]);
    expect(groups.map((g) => g.segment)).toEqual(["Q1", "Q3", "Other"]);
    expect(groups[0].laps.map((l) => l.lap_number)).toEqual([1, 2]);
  });
  it("prefills the quickest valid timed lap first", () => {
    const quick = quickestSelectable([
      lap({ n: 1, ms: 90000 }),
      lap({ n: 2, ms: 85000, validity: "deleted" }),
      lap({ n: 3, ms: 87000 }),
      lap({ n: 4, ms: 80000, validity: "unverified" }),
      lap({ n: 5, ms: 70000, kind: "out_lap" }),
    ]);
    expect(quick?.lap_number).toBe(3);
  });
  it("falls back to an unverified timed lap, then to any timed lap", () => {
    expect(
      quickestSelectable([
        lap({ n: 1, ms: 85000, validity: "deleted" }),
        lap({ n: 2, ms: 88000, validity: "unverified" }),
        lap({ n: 3, ms: 86000, validity: "unverified" }),
      ])?.lap_number,
    ).toBe(3);
    expect(
      quickestSelectable([
        lap({ n: 1, ms: 85000, validity: "deleted" }),
        lap({ n: 2, ms: 99000, kind: "in_lap" }),
        lap({ n: 3, ms: null, kind: "no_time" }),
      ])?.lap_number,
    ).toBe(1);
  });
  it("prefills nothing when the driver has no timed lap, and still lists every lap", () => {
    expect(quickestSelectable([lap({ n: 1, ms: null, kind: "no_time" })])).toBeNull();
    expect(quickestSelectable([])).toBeNull();
    const missing = lap({ n: 1, selectable: false, ms: null, kind: "no_time" });
    expect(quickestSelectable([missing])).toBeNull();
    expect(lapOptionLabel(missing)).toBe("Lap 1 · No time · Source data unavailable");
  });
});

describe("replay length", () => {
  const withDurations = (durations: { A: Duration | null; B: Duration | null }, ms: number | null = 86995) =>
    ({
      durations,
      roles: { A: lap({ n: 1, ms }), B: lap({ n: 2, ms }) },
    }) as Pick<Comparison, "durations" | "roles">;

  it("labels a telemetry span as a span and a provider time as a lap time", () => {
    expect(durationLabel("telemetry_coverage")).toBe("Telemetry span");
    expect(durationLabel("lap_time")).toBe("Lap time");
    expect(durationLabel("telemetry_coverage")).not.toMatch(/lap time/i);
  });
  it("takes the backend duration, with its basis", () => {
    const c = withDurations({ A: { value_ms: 83000, basis: "telemetry_coverage" }, B: null }, null);
    expect(roleDuration(c, "A")).toEqual({ value_ms: 83000, basis: "telemetry_coverage" });
    expect(roleDuration(c, "B")).toBeNull();
  });
  it("falls back to the provider lap time for an older payload with no durations", () => {
    const c = { roles: { A: lap({ n: 1, ms: 86995 }), B: null } } as unknown as Pick<Comparison, "durations" | "roles">;
    expect(roleDuration(c, "A")).toEqual({ value_ms: 86995, basis: "lap_time" });
    expect(roleDuration(null, "A")).toBeNull();
  });
});

describe("highest sampled speed", () => {
  it("needs one uninterrupted interval within 25 m of both ends", () => {
    expect(coversWholeLap([[0, 400]], 400)).toBe(true);
    expect(coversWholeLap([[0, 200], [200, 400]], 400)).toBe(true); // touching: one interval
    expect(coversWholeLap([[0, 150], [160, 400]], 400)).toBe(false); // a gap inside
    expect(coversWholeLap([[0, 150], [150.5, 400]], 400)).toBe(false);
    expect(coversWholeLap([[25, 400]], 400)).toBe(true); // start at exactly 25 m
    expect(coversWholeLap([[25.1, 400]], 400)).toBe(false);
    expect(coversWholeLap([[0, 375]], 400)).toBe(true); // end at exactly length - 25 m
    expect(coversWholeLap([[0, 374.9]], 400)).toBe(false);
    expect(coversWholeLap([[5, 390]], 400)).toBe(true);
    expect(coversWholeLap([], 400)).toBe(false);
    expect(coversWholeLap(undefined, 400)).toBe(false);
    expect(coversWholeLap([[0, 400]], 0)).toBe(false);
  });
  it("is the maximum sampled speed of a fully covered lap", () => {
    const max = Math.max(...distance.roles.A!.points.map((p) => p.values.speed_kmh as number));
    expect(highestSampledSpeed(distance, "A", 400)).toBe(max);
  });
  it("is unavailable when the lap is only partly covered or the length is unknown", () => {
    const partial: Series = {
      ...distance,
      roles: { ...distance.roles, A: { ...distance.roles.A!, coverage: { ...distance.roles.A!.coverage, speed_kmh: [[0, 120]] } } },
    };
    expect(highestSampledSpeed(partial, "A", 400)).toBeNull();
    expect(highestSampledSpeed(distance, "A", null)).toBeNull();
    expect(highestSampledSpeed(null, "A", 400)).toBeNull();
    expect(highestSampledSpeed({ ...distance, axis: "elapsed" }, "A", 400)).toBeNull();
  });
  it("formats without invented precision", () => {
    expect(speedText(312)).toBe("312 km/h");
    expect(speedText(312.46)).toBe("312.5 km/h");
    expect(speedText(null)).toBe("Unavailable");
  });
});

describe("timingProvenance", () => {
  const v = (source: TimingValue["source"], ms: number | null): TimingValue => ({ value_ms: ms, source, source_ref: null });
  it("marks FIA and provider values and nothing else", () => {
    expect(timingProvenance(v("fia_verified", 1))?.mark).toBe("FIA");
    expect(timingProvenance(v("provider_reported", 1))?.mark).toBe("Provider");
    expect(timingProvenance(v("provider_reported", 1))?.description).toMatch(/not FIA verified/);
    expect(timingProvenance(v("provider_reported", 1))?.caption).toBe("Provider timing, not FIA verified");
    expect(timingProvenance(v("fia_verified", 1))?.caption).toBe("FIA verified");
    expect(timingProvenance(v("unavailable", null))).toBeNull();
    expect(timingProvenance(v("fia_verified", null))).toBeNull();
  });
});

describe("track status and verification wording", () => {
  it("names the known provider codes and keeps the code", () => {
    expect(trackStatusLabel("1")).toBe("1 · Track clear");
    expect(trackStatusLabel("2")).toBe("2 · Yellow flag");
    expect(trackStatusLabel("4")).toBe("4 · Safety car");
    expect(trackStatusLabel("5")).toBe("5 · Red flag");
    expect(trackStatusLabel("6")).toBe("6 · VSC deployed");
    expect(trackStatusLabel("7")).toBe("7 · VSC ending");
  });
  it("reads unknown codes as Code N and a missing one as Unavailable", () => {
    expect(trackStatusLabel("3")).toBe("Code 3");
    expect(trackStatusLabel("13")).toBe("1 · Track clear, Code 3");
    expect(trackStatusLabel("9")).toBe("Code 9");
    expect(trackStatusLabel(null)).toBe("Unavailable");
    expect(trackStatusLabel("")).toBe("Unavailable");
    expect(trackStatusLabel(" ")).toBe("Unavailable");
  });
  it("lists every code of a concatenated lap status once, in order of first appearance", () => {
    expect(trackStatusLabel("12")).toBe("1 · Track clear, 2 · Yellow flag");
    expect(trackStatusLabel("4671")).toBe("4 · Safety car, 6 · VSC deployed, 7 · VSC ending, 1 · Track clear");
    expect(trackStatusLabel("1121")).toBe("1 · Track clear, 2 · Yellow flag");
  });
  it("words the classification verification", () => {
    expect(verificationText("fia_verified")).toBe("FIA verified");
    expect(verificationText("provider_reported")).toBe("Provider reported, not FIA verified");
    expect(verificationText("unavailable")).toBe("Unavailable");
    expect(verificationText(undefined)).toBe("Unavailable");
  });
});

describe("stageMessage", () => {
  const base: StageInput = {
    connection: "connected",
    catalogueMessage: null,
    sessionStatus: "ready",
    sessionMessage: null,
    comparisonStatus: "idle",
    comparisonMessage: null,
    jobMessage: null,
  };
  it("follows the stages", () => {
    expect(stageMessage({ ...base, connection: "connecting" })).toBe("Connecting to Trackside.");
    expect(stageMessage({ ...base, connection: "disabled" })).toBe("Trackside data is unavailable here.");
    expect(stageMessage({ ...base, sessionStatus: "loading", sessionMessage: "Preparing the session." })).toBe(
      "Preparing the session.",
    );
    expect(stageMessage({ ...base, comparisonStatus: "loading", jobMessage: "Registering both laps on the reference." })).toBe(
      "Registering both laps on the reference.",
    );
    expect(stageMessage({ ...base, comparisonStatus: "limited" })).toBe("Comparison ready.");
    expect(stageMessage({ ...base, comparisonStatus: "ready", jobMessage: "Distance traces are ready." })).toBe(
      "Distance traces are ready.",
    );
    expect(stageMessage({ ...base, comparisonStatus: "error", comparisonMessage: "Failed.", jobMessage: "x" })).toBe("Failed.");
    expect(stageMessage({ ...base, comparisonStatus: "rejected", comparisonMessage: "Not comparable." })).toBe(
      "Not comparable.",
    );
  });
});

it("only ranks sector times that differ at displayed precision", () => {
  expect(sectorResult(27_498, 27_556)).toBe("faster");
  expect(sectorResult(27_556, 27_498)).toBe("slower");
  expect(sectorResult(27_498.1, 27_498.3)).toBeUndefined();
  expect(sectorResult(null, 27_498)).toBeUndefined();
  expect(sectorResult(27_498, null)).toBeUndefined();
  expect(sectorResult(-1, 27_498)).toBeUndefined();
  expect(sectorResult(27_498, Number.NaN)).toBeUndefined();
});

describe("weatherRows", () => {
  const sampleA: LapWeather = {
    air_temp_c: 14.4,
    track_temp_c: 28.8,
    humidity_pct: 61.0,
    pressure_mbar: 1013.2,
    wind_speed_ms: 3.2,
    wind_direction_deg: 121,
    rainfall: false,
  };
  const sampleB: LapWeather = {
    air_temp_c: -0.5,
    track_temp_c: -0.02,
    humidity_pct: null,
    pressure_mbar: null,
    wind_speed_ms: 0,
    wind_direction_deg: 360,
    rainfall: true,
  };

  it("formats all seven FastF1 weather channels in order with units and U+2212 minus", () => {
    expect(weatherRows(sampleA, sampleB)).toEqual([
      { label: "Air temperature", a: "14.4 °C", b: "−0.5 °C" },
      { label: "Track temperature", a: "28.8 °C", b: "0.0 °C" },
      { label: "Humidity", a: "61.0 %", b: "Unavailable" },
      { label: "Atmospheric pressure", a: "1013.2 mbar", b: "Unavailable" },
      { label: "Wind speed", a: "3.2 m/s", b: "0.0 m/s" },
      { label: "Wind direction", a: "121°", b: "360°" },
      { label: "Rainfall", a: "No", b: "Yes" },
    ]);
  });

  it("marks every row Unavailable when a lap has no weather record or non-finite values", () => {
    const broken: LapWeather = {
      air_temp_c: Number.NaN,
      track_temp_c: Number.POSITIVE_INFINITY,
      humidity_pct: null,
      pressure_mbar: null,
      wind_speed_ms: Number.NaN,
      wind_direction_deg: null,
      rainfall: null,
    };
    const rows = weatherRows(null, broken);
    expect(rows).toHaveLength(7);
    for (const row of rows) {
      expect(row.a).toBe("Unavailable");
      expect(row.b).toBe("Unavailable");
    }
  });
});
