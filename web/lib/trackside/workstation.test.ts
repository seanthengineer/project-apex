import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

import type { Battle, FixtureFile, Lap, Series, SessionDetails, TimingValue } from "./contract";
import {
  battleLabel,
  compoundName,
  coversWholeLap,
  groupLapsBySegment,
  highestSampledSpeed,
  lapOptionLabel,
  quickestSelectable,
  speedText,
  splitName,
  stageMessage,
  timingProvenance,
  trackStatusLabel,
  verificationText,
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
    expect(battleLabel(session.battles[1])).toBe("B · Q3 advancement (Q2)");
  });
});

describe("laps", () => {
  it("labels a lap with time, tyre and age", () => {
    const l = lap({ n: 14, ms: 86995, context: { track_status: null, flag_notes: [], tyre_compound: "SOFT", tyre_life_laps: 3, condition_notes: [] } });
    expect(lapOptionLabel(l)).toBe("Lap 14 · 1:26.995 · Soft, 3 laps");
  });
  it("omits unknown tyre data and says Unavailable for a missing time", () => {
    expect(lapOptionLabel(lap({ n: 5 }))).toBe("Lap 5 · 1:26.995");
    expect(lapOptionLabel(lap({ n: 6, ms: null }))).toBe("Lap 6 · Unavailable");
  });
  it("puts the reason in the label of an unselectable lap", () => {
    const l = lap({ n: 7, selectable: false, reasons: [{ code: "deleted", message: "Lap time deleted" }] });
    expect(lapOptionLabel(l)).toBe("Lap 7 · 1:26.995 · not selectable: Lap time deleted");
  });
  it("uses singular for one lap and names the compound", () => {
    expect(compoundName("MEDIUM")).toBe("Medium");
    expect(compoundName("")).toBeNull();
    expect(
      lapOptionLabel(lap({ n: 8, context: { track_status: null, flag_notes: [], tyre_compound: "HARD", tyre_life_laps: 1, condition_notes: [] } })),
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
  it("prefills the quickest selectable lap", () => {
    const quick = quickestSelectable([
      lap({ n: 1, ms: 90000 }),
      lap({ n: 2, ms: 85000, selectable: false }),
      lap({ n: 3, ms: 87000 }),
    ]);
    expect(quick?.lap_number).toBe(3);
    expect(quickestSelectable([lap({ n: 1, selectable: false })])).toBeNull();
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
    expect(stageMessage({ ...base, connection: "disabled" })).toMatch(/not connected/);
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
      "This battle cannot be compared. Not comparable.",
    );
  });
});
