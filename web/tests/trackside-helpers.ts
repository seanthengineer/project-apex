// Playwright helpers for Trackside: intercept /api/trackside/v1/** and answer from the synthetic
// fixture (contracts/trackside/v1/fixtures/workstation.json), as the real backend would.
//
// The fixture transport (lib/trackside/fixtureTransport.ts) supplies the GET responses, 202
// progressing jobs and one-shot 503s; this module adds the 403 "backend disabled" case and
// derived synthetic variants (real team names, lap context). Every variant stays labelled
// synthetic: nothing here is real telemetry.

import { readFileSync } from "node:fs";
import path from "node:path";

import type { Page } from "@playwright/test";

import type { Comparison, FixtureFile, SessionDetails } from "../lib/trackside/contract";
import { fixtureTransport } from "../lib/trackside/fixtureTransport";

const FIXTURE_PATH = path.join(__dirname, "..", "..", "contracts", "trackside", "v1", "fixtures", "workstation.json");

export const SESSION = "2026_Synthetic_Grand_Prix";
export const LAP_A = `${SESSION}:91:8`;
export const LAP_B = `${SESSION}:92:8`;
export const LAP_DELETED = `${SESSION}:91:6`;
export const LAP_OUT = `${SESSION}:91:7`;

export function loadFixture(): FixtureFile {
  return JSON.parse(readFileSync(FIXTURE_PATH, "utf8")) as FixtureFile;
}

/** A comparison envelope's data, read from the fixture by its API path (for expected values). */
export function fixtureComparison(
  fixture: FixtureFile,
  key: "official-A" | "official-B" | "free" | "swapped",
): Comparison {
  const base = `/sessions/${SESSION}/comparison?`;
  const paths = {
    "official-A": `${base}mode=official&battle=A`,
    "official-B": `${base}mode=official&battle=B`,
    free: `${base}mode=free&lap_a=${LAP_A}&lap_b=${LAP_B}`,
    swapped: `${base}mode=free&lap_a=${LAP_B}&lap_b=${LAP_A}`,
  };
  return (fixture.responses[paths[key]] as { data: Comparison }).data;
}

export function fixtureSession(fixture: FixtureFile): SessionDetails {
  return (fixture.responses[`/sessions/${SESSION}`] as { data: SessionDetails }).data;
}

export type MockOptions = {
  /** Answer every request with 403 real_data_disabled, as a deployment without the backend does. */
  disabled?: boolean;
  /** POST comparison answers 202 with a job that progresses on each poll. */
  asJobs?: boolean;
  /** Paths (relative to /api/trackside/v1) whose first request fails with a retryable 503. */
  failOnce?: string[];
  latencyMs?: number;
  /** Fail every matching request with the fixture's retryable 503 (unlike failOnce, not one-shot). */
  fail?: (request: { method: string; path: string; body: unknown }) => boolean;
  /** Derive a variant of the fixture. The result must still be a synthetic-labelled fixture. */
  transform?: (fixture: FixtureFile) => FixtureFile;
};

export type Mock = {
  /** Every request seen, as "METHOD path". */
  calls: string[];
};

const DISABLED_BODY = {
  schema_version: 1,
  error: {
    code: "real_data_disabled",
    message: "Private Trackside data access is disabled.",
    retryable: false,
    details: null,
  },
};

const PREFIX = "/api/trackside/v1/";

export async function mockTrackside(page: Page, options: MockOptions = {}): Promise<Mock> {
  const calls: string[] = [];
  const fixture = options.transform ? options.transform(loadFixture()) : loadFixture();
  const transport = fixtureTransport(fixture, {
    asJobs: options.asJobs,
    failOnce: options.failOnce,
    latencyMs: options.latencyMs ?? 0,
  });

  await page.route("**/api/trackside/v1/**", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const rel = url.pathname.slice(url.pathname.indexOf(PREFIX) + PREFIX.length) + url.search;
    calls.push(`${request.method()} ${rel}`);
    if (options.disabled) {
      await route.fulfill({ status: 403, json: DISABLED_BODY });
      return;
    }
    const body = request.method() === "POST" ? (request.postDataJSON() as unknown) : undefined;
    if (options.fail?.({ method: request.method(), path: rel, body })) {
      if (options.latencyMs) await new Promise((r) => setTimeout(r, options.latencyMs));
      await route.fulfill({ status: 503, json: fixture.error });
      return;
    }
    const reply = await transport({ method: request.method() as "GET" | "POST" | "DELETE", path: rel, body });
    await route.fulfill({ status: reply.status, json: reply.body });
  });
  return { calls };
}

// ---------------------------------------------------------------- derived variants

type Json = null | boolean | number | string | Json[] | { [key: string]: Json };

function rewrite(value: Json, fn: (key: string | null, v: Json) => Json | undefined): Json {
  const walk = (key: string | null, v: Json): Json => {
    const replaced = fn(key, v);
    if (replaced !== undefined) return replaced;
    if (Array.isArray(v)) return v.map((x) => walk(null, x));
    if (v && typeof v === "object") {
      return Object.fromEntries(Object.entries(v).map(([k, x]) => [k, walk(k, x)]));
    }
    return v;
  };
  return walk(null, value);
}

const REAL_TEAMS: Record<string, string> = {
  "Fixture Team A": "Red Bull Racing",
  "Fixture Team B": "McLaren",
};
const REAL_NAMES: Record<string, string> = {
  "Test Driver A": "Max Verstappen",
  "Test Driver B": "Lando Norris",
};

/**
 * The synthetic session with real 2025 team names and driver names, to check identity colours
 * and logos. It is still synthetic data (provenance and label unchanged) and still stored under
 * the synthetic ids; only the display strings change.
 */
export function withRealTeams(fixture: FixtureFile): FixtureFile {
  return rewrite(fixture as unknown as Json, (key, v) => {
    if (key === "season" && typeof v === "number") return 2025;
    if (key === "seasons" && Array.isArray(v)) return [2025];
    if (typeof v === "string" && key === "team" && v in REAL_TEAMS) return REAL_TEAMS[v];
    if (typeof v === "string" && key === "name" && v in REAL_NAMES) return REAL_NAMES[v];
    return undefined;
  }) as unknown as FixtureFile;
}

/** Sector 1 of role A's lap is FIA verified while everything else stays provider reported. */
export function withMixedSources(fixture: FixtureFile): FixtureFile {
  return rewrite(fixture as unknown as Json, (_key, v) => {
    if (v && typeof v === "object" && !Array.isArray(v) && v.lap_id === LAP_A && "timing" in v) {
      const timing = v.timing as { lap: Json; sectors: Json[] };
      const first = timing.sectors[0] as { [key: string]: Json };
      return { ...v, timing: { ...timing, sectors: [{ ...first, source: "fia_verified" }, ...timing.sectors.slice(1)] } };
    }
    return undefined;
  }) as unknown as FixtureFile;
}

/** Tyre, track and condition context on the two laps, plus two extra laps of driver A. */
export function withLapContext(fixture: FixtureFile): FixtureFile {
  const contexts: Record<string, Json> = {
    [LAP_A]: {
      track_status: "1",
      flag_notes: [],
      tyre_compound: "SOFT",
      tyre_life_laps: 3,
      condition_notes: ["Track temperature 31 C"],
      weather: {
        air_temp_c: 21.4,
        track_temp_c: 31.0,
        humidity_pct: 58.0,
        pressure_mbar: 1012.6,
        wind_speed_ms: 2.4,
        wind_direction_deg: 145,
        rainfall: false,
      },
    },
    [LAP_B]: {
      track_status: "412",
      flag_notes: ["Yellow flag in sector 2"],
      tyre_compound: "MEDIUM",
      tyre_life_laps: 1,
      condition_notes: [],
      weather: {
        air_temp_c: 20.8,
        track_temp_c: 29.6,
        humidity_pct: 64.5,
        pressure_mbar: null,
        wind_speed_ms: 3.1,
        wind_direction_deg: 162,
        rainfall: true,
      },
    },
    // The fixture's deleted lap of driver A (kind timed, validity deleted).
    [LAP_DELETED]: {
      track_status: "1",
      flag_notes: [],
      tyre_compound: "SOFT",
      tyre_life_laps: 3,
      condition_notes: [],
      weather: null,
    },
  };
  const patched = rewrite(fixture as unknown as Json, (_key, v) => {
    if (v && typeof v === "object" && !Array.isArray(v) && "lap_id" in v && "context" in v) {
      const ctx = contexts[v.lap_id as string];
      if (ctx) return { ...v, context: ctx };
    }
    return undefined;
  }) as unknown as FixtureFile;

  const key = `/sessions/${SESSION}`;
  const details = patched.responses[key] as { data: { laps: Array<Record<string, unknown>> } };
  const template = details.data.laps[0];
  // Two more valid timed laps of driver A, so the lap list spans Q1, Q2 and Q3. The fixture
  // already carries a deleted lap (6), an out lap (7) and a lap of driver B with unverified validity.
  const extra = (n: number, segment: string, ms: number) => ({
    ...template,
    lap_id: `${SESSION}:91:${n}`,
    lap_number: n,
    segment,
    selectable: true,
    kind: "timed",
    validity: "valid",
    reasons: [],
    timing: {
      lap: { value_ms: ms, source: "fia_verified", source_ref: "synthetic-v1" },
      sectors: [
        { value_ms: 3100, source: "fia_verified", source_ref: "synthetic-v1" },
        { value_ms: 3100, source: "fia_verified", source_ref: "synthetic-v1" },
        { value_ms: ms - 6200, source: "fia_verified", source_ref: "synthetic-v1" },
      ],
    },
  });
  details.data.laps.push(extra(5, "Q2", 9900), extra(4, "Q1", 10100));
  return patched;
}
