import { readdirSync, readFileSync, statSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { createClient } from "./client";
import type { Transport } from "./client";
import type { Comparison, FixtureFile, Job, SessionDetails } from "./contract";
import { fixtureTransport } from "./fixtureTransport";
import {
  PROVIDER_CLASSIFICATION,
  SOURCE_ABSENT_CODES,
  STATUS,
  alignmentNote,
  derivationLabel,
  distanceUnavailable,
  errorLabel,
  jobLabel,
  paneWord,
  statusReport,
} from "./status";
import { createTracksideStore } from "./store";

const here = path.dirname(fileURLToPath(import.meta.url));
const fixture = JSON.parse(
  readFileSync(path.resolve(here, "../../../contracts/trackside/v1/fixtures/workstation.json"), "utf8"),
) as FixtureFile;

const SESSION = "2026_Synthetic_Grand_Prix";

beforeEach(() => {
  vi.useFakeTimers();
});
afterEach(() => {
  vi.useRealTimers();
});

function storeFor(transport: Transport) {
  return createTracksideStore(createClient(transport));
}

function withLimitedSession(transport: Transport): Transport {
  return async (request) => {
    const response = await transport(request);
    if (request.path !== `sessions/${SESSION}` || response.status !== 200) return response;
    const body = response.body as { data: SessionDetails };
    return {
      ...response,
      body: {
        ...body,
        data: {
          ...body.data,
          session: {
            ...body.data.session,
            availability: "limited",
            reasons: [{ code: "classification_unverified", message: "Official classification is unverified." }],
          },
        },
      },
    };
  };
}

function job(over: Partial<Pick<Job, "kind" | "state" | "stage" | "error">>): Pick<Job, "kind" | "state" | "stage" | "error"> {
  return { kind: "comparison", state: "running", stage: "registering", error: null, ...over };
}

describe("status vocabulary", () => {
  it("has exactly the seven labels", () => {
    expect(Object.values(STATUS)).toEqual([
      "Loading",
      "Downloading telemetry",
      "Processing comparison",
      "Available",
      "Partially available",
      "Temporarily unavailable",
      "Source data unavailable",
    ]);
  });

  it("maps job stages to labels, whatever message the backend wrote", () => {
    expect(jobLabel(null)).toBeNull();
    expect(jobLabel(job({ kind: "session", state: "queued", stage: "queued" }))).toBe("Loading");
    expect(jobLabel(job({ kind: "session", stage: "loading" }))).toBe("Loading");
    expect(jobLabel(job({ kind: "catalogue", stage: "acquiring" }))).toBe("Downloading telemetry");
    expect(jobLabel(job({ kind: "session", stage: "acquiring" }))).toBe("Downloading telemetry");
    expect(jobLabel(job({ kind: "comparison", stage: "acquiring" }))).toBe("Downloading telemetry");
    for (const stage of ["queued", "selecting", "calibrating", "registering", "qualifying", "publishing"] as const) {
      expect(jobLabel(job({ kind: "comparison", stage }))).toBe("Processing comparison");
    }
    expect(jobLabel(job({ kind: "comparison", state: "cancelling" }))).toBe("Processing comparison");
  });

  it("maps job states to labels", () => {
    expect(jobLabel(job({ state: "succeeded", stage: "complete" }))).toBe("Available");
    expect(jobLabel(job({ state: "cancelled" }))).toBe("Temporarily unavailable");
    const failed = (code: string, retryable: boolean) =>
      jobLabel(job({ state: "failed", error: { code, message: "m", retryable, details: null } }));
    expect(failed("processing_failed", true)).toBe("Temporarily unavailable");
    // An internal failure is never presented as missing source data, retryable or not.
    expect(failed("processing_failed", false)).toBe("Temporarily unavailable");
    expect(failed("internal_inconsistency", false)).toBe("Temporarily unavailable");
    expect(failed("historical_timing_missing", false)).toBe("Source data unavailable");
    expect(failed("provider_unavailable", true)).toBe("Temporarily unavailable");
    expect(failed("missing_offline_session", false)).toBe("Temporarily unavailable");
    expect(jobLabel(job({ state: "failed", error: null }))).toBe("Temporarily unavailable");
  });

  it("says Source data unavailable only for codes that mean the source has no data", () => {
    expect([...SOURCE_ABSENT_CODES].sort()).toEqual([
      "historical_timing_missing",
      "no_usable_laps",
    ]);
    for (const code of SOURCE_ABSENT_CODES) {
      expect(errorLabel({ code })).toBe("Source data unavailable");
    }
    for (const code of ["processing_failed", "processing_timeout", "response_mismatch", "unexpected_error", "invalid_request", "http_error", ""]) {
      expect(errorLabel({ code }), code).toBe("Temporarily unavailable");
    }
    expect(errorLabel(null)).toBe("Temporarily unavailable");
    expect(errorLabel(undefined)).toBe("Temporarily unavailable");
  });

  it("a non-retryable internal failure in the status area reads Temporarily unavailable", async () => {
    const inner = fixtureTransport(fixture);
    const transport: Transport = async (req) =>
      req.method === "POST" && req.path.endsWith("/comparison")
        ? {
            status: 500,
            body: { schema_version: 1, error: { code: "processing_failed", message: "Trackside processing failed.", retryable: false, details: null } },
          }
        : inner(req);
    const store = storeFor(transport);
    await store.init();
    expect(statusReport(store.getState())).toMatchObject({
      label: "Temporarily unavailable",
      message: "This comparison could not be loaded.",
    });
  });

  it("a session the source cannot supply reads Source data unavailable", async () => {
    const inner = fixtureTransport(fixture);
    const transport: Transport = async (req) =>
      req.path === `sessions/${SESSION}`
        ? {
            status: 404,
            body: { schema_version: 1, error: { code: "historical_timing_missing", message: "No timing was published.", retryable: false, details: null } },
          }
        : inner(req);
    const store = storeFor(transport);
    await store.init();
    expect(statusReport(store.getState())).toMatchObject({
      label: "Source data unavailable",
      message: "Choose another session.",
    });
  });

  it("gives every pane state its own short word and no sentence", () => {
    expect(paneWord("loading")).toBe("Loading");
    expect(paneWord("ready")).toBe("Available");
    expect(paneWord("limited")).toBe("Partially available");
    expect(paneWord("unavailable")).toBe("Unavailable");
    expect(paneWord("rejected")).toBe("Unavailable");
    expect(paneWord("error", true)).toBe("Temporarily unavailable");
    expect(paneWord("error", false)).toBe("Unavailable");
    expect(paneWord("idle")).toBe("Waiting");
  });
});

describe("alignment notes", () => {
  const al = (A: Comparison["alignment"]["A"], B: Comparison["alignment"]["B"]) => ({ A, B });
  it("is silent for research and unavailable alignment", () => {
    expect(alignmentNote(al("research", "research"))).toBeNull();
    expect(alignmentNote(al("unavailable", "unavailable"))).toBeNull();
    expect(alignmentNote(al("research", "unavailable"))).toBeNull();
    expect(alignmentNote(undefined)).toBeNull();
    expect(alignmentNote(null)).toBeNull();
  });
  it("says Approximate alignment for approximate and speed-scaled alignment", () => {
    expect(alignmentNote(al("approximate", "approximate"))).toBe("Approximate alignment");
    expect(alignmentNote(al("speed_scaled", "approximate"))).toBe("Approximate alignment");
    expect(alignmentNote(al("speed_scaled", "speed_scaled"))).toBe("Approximate alignment");
  });
  it("names the role when only one is approximate", () => {
    expect(alignmentNote(al("approximate", "research"))).toBe("Approximate alignment, role A");
    expect(alignmentNote(al("research", "speed_scaled"))).toBe("Approximate alignment, role B");
  });
  it("tolerates a tier it does not know", () => {
    expect(alignmentNote({ A: "future_tier", B: "research" } as unknown as Comparison["alignment"])).toBeNull();
  });
  it("recognises a pair with no distance axis", () => {
    expect(distanceUnavailable(al("unavailable", "unavailable"))).toBe(true);
    expect(distanceUnavailable(al("research", "unavailable"))).toBe(false);
  });
});

describe("battle derivation label", () => {
  it("is the one short label for a provider-classification battle, and nothing for discovery", async () => {
    const store = storeFor(fixtureTransport(fixture));
    await store.init();
    const battles = store.getState().session.data!.battles;
    const fallback = battles.find((b) => b.derivation === "provider_fallback")!;
    expect(derivationLabel(fallback)).toBe("Provider classification");
    expect(PROVIDER_CLASSIFICATION).toBe("Provider classification");
    expect(derivationLabel(battles.find((b) => b.derivation === "discovery")!)).toBeNull();
    // The fixture's fallback battle is the tier-2 note the backend writes.
    expect(fallback.reasons.map((r) => r.message)).toContain("Built from provider classification and segment times.");
  });

  it("opens a provider-classification battle as an ordinary comparison", async () => {
    const store = storeFor(fixtureTransport(fixture));
    await store.init();
    await store.selectOfficial("C");
    const s = store.getState();
    expect(s.selection).toEqual({ mode: "official", battle: "C" });
    expect(["ready", "limited"]).toContain(s.comparison.status);
    expect(s.comparison.data).not.toBeNull();
  });
});

describe("a battle that cannot be identified", () => {
  it("is explained once, in the status area, with an action to Free Comparison", async () => {
    const store = storeFor(fixtureTransport(fixture));
    await store.init();
    await store.selectOfficial("B");
    const s = store.getState();
    expect(s.comparison.status).toBe("rejected");
    const sentence = s.comparison.data!.reasons[0].message;
    expect(sentence.length).toBeGreaterThan(0);

    const report = statusReport(s)!;
    expect(report.message).toBe("This battle could not be identified.");
    expect(report.action).toEqual({ kind: "free" });

    // No other pane carries the sentence: each shows only its own state.
    for (const pane of [s.reference, s.distance, s.elapsed, s.zone]) {
      expect(pane.status).toBe("unavailable");
      expect(pane.message).toBeNull();
      expect(pane.error).toBeNull();
    }
    expect(paneWord(s.reference.status)).toBe("Unavailable");
  });

  it("offers Free Comparison when an ambiguous battle belongs to a limited session", async () => {
    const store = storeFor(withLimitedSession(fixtureTransport(fixture)));
    await store.init();
    expect(store.getState().session.status).toBe("limited");
    await store.selectOfficial("B");
    const state = store.getState();
    expect(statusReport(state)).toMatchObject({
      message: "This battle could not be identified.",
      action: { kind: "free" },
    });
  });

  it("switches to Free Comparison with the session kept and nothing chosen", async () => {
    const store = storeFor(fixtureTransport(fixture));
    await store.init();
    await store.selectOfficial("B");
    store.showFree();
    const s = store.getState();
    expect(s.preferFree).toBe(true);
    expect(s.sessionId).toBe(SESSION);
    expect(s.session.status).toBe("ready");
    expect(s.session.data?.laps.length).toBeGreaterThan(0);
    expect(s.selection).toBeNull();
    expect(s.comparison.status).toBe("idle");
    // The rejected sentence is gone and the action with it.
    expect(statusReport(s)).toBeNull();

    // Free Comparison works with no regard to the battle: pick two laps.
    const [a, b] = ["91:8", "92:8"].map((id) => `${SESSION}:${id}`);
    await store.selectFree(a, b);
    expect(store.getState().comparison.data?.mode).toBe("free");
    expect(store.getState().preferFree).toBe(true);
    // Choosing an official battle again leaves the free preference.
    await store.selectOfficial("A");
    expect(store.getState().preferFree).toBe(false);
  });

  it("is also reachable when the official request itself is refused (422)", async () => {
    const inner = fixtureTransport(fixture);
    const transport: Transport = async (req) => {
      if (req.method === "POST" && (req.body as { mode?: string })?.mode === "official" && (req.body as { battle?: string }).battle === "B") {
        return {
          status: 422,
          body: {
            schema_version: 1,
            error: { code: "battle_not_comparable", message: "Provider classification lists two drivers at P15.", retryable: false, details: null },
          },
        };
      }
      return inner(req);
    };
    const store = storeFor(transport);
    await store.init();
    await store.selectOfficial("B");
    const report = statusReport(store.getState())!;
    expect(report.message).toBe("This battle could not be identified.");
    expect(store.getState().comparison.error?.message).toBe("Provider classification lists two drivers at P15.");
    expect(report.action).toEqual({ kind: "free" });
  });

  it("offers no Free Comparison action for a refused free pair", async () => {
    const inner = fixtureTransport(fixture);
    const transport: Transport = async (req) => {
      if (req.method === "POST" && (req.body as { mode?: string })?.mode === "free") {
        return {
          status: 422,
          body: { schema_version: 1, error: { code: "drivers_not_distinct", message: "Choose two different drivers.", retryable: false, details: null } },
        };
      }
      return inner(req);
    };
    const store = storeFor(transport);
    await store.init();
    await store.selectFree(`${SESSION}:91:8`, `${SESSION}:91:6`);
    const report = statusReport(store.getState())!;
    expect(report.message).toBe("Choose two different drivers.");
    expect(report.action).toBeNull();
  });
});

describe("one failure message across panes", () => {
  it("a comparison request failure is written once", async () => {
    const inner = fixtureTransport(fixture);
    const transport: Transport = async (req) => {
      if (req.method === "POST" && req.path.endsWith("/comparison")) {
        return {
          status: 503,
          body: { schema_version: 1, error: { code: "processing_failed", message: "Timing is temporarily unavailable.", retryable: true, details: null } },
        };
      }
      return inner(req);
    };
    const store = storeFor(transport);
    await store.init();
    const s = store.getState();
    expect(s.comparison.status).toBe("error");
    const report = statusReport(s)!;
    expect(report).toMatchObject({
      label: "Temporarily unavailable",
      message: "This comparison could not be loaded.",
      action: { kind: "retry", pane: "comparison" },
    });
    // Count every pane message in the state: the sentence appears in exactly one pane.
    const panes = [s.catalogue, s.session, s.comparison, s.reference, s.distance, s.elapsed, s.zone];
    expect(panes.filter((p) => p.message === "Timing is temporarily unavailable.")).toHaveLength(1);
    for (const pane of [s.reference, s.distance, s.elapsed]) expect(pane.message).toBeNull();
  });

  it("a part failure is written once and keeps its retry", async () => {
    const inner = fixtureTransport(fixture, { failOnce: ["comparisons/synthetic-comparison-v1/series?axis=distance"] });
    const store = storeFor(inner);
    await store.init();
    const s = store.getState();
    expect(s.distance.status).toBe("error");
    expect(s.distance.message).toBeNull();
    expect(s.distance.error?.retryable).toBe(true);
    const report = statusReport(s)!;
    // The retryable provider failure leaves elapsed data available.
    expect(s.distance.error?.code).toBe("provider_unavailable");
    expect(report.label).toBe("Temporarily unavailable");
    expect(report.message).toBe("Could not load telemetry by distance.");
    expect(report.action).toEqual({ kind: "retry", pane: "distance" });
  });

  it("keeps the part failure and retry visible when the session is limited", async () => {
    const transport = fixtureTransport(fixture, { failOnce: ["comparisons/synthetic-comparison-v1/series?axis=distance"] });
    const store = storeFor(withLimitedSession(transport));
    await store.init();
    const state = store.getState();
    expect(state.session.status).toBe("limited");
    expect(state.distance.status).toBe("error");
    expect(statusReport(state)).toMatchObject({
      message: "Could not load telemetry by distance.",
      action: { kind: "retry", pane: "distance" },
    });
  });
});

describe("partial availability", () => {
  /** The fixture's comparison with the distance axis unavailable: telemetry exists against elapsed time only. */
  function elapsedOnly(): Transport {
    const inner = fixtureTransport(fixture);
    return async (req) => {
      const res = await inner(req);
      if (res.status === 200 && req.path.includes("/comparison")) {
        const body = res.body as { data: Comparison };
        return {
          status: 200,
          body: {
            ...body,
            data: {
              ...body.data,
              availability: { ...body.data.availability, distance: "unavailable" },
              alignment: { A: "unavailable", B: "unavailable" },
            },
          },
        };
      }
      return res;
    };
  }

  it("keeps elapsed telemetry when distance alignment is unavailable", async () => {
    const store = storeFor(elapsedOnly());
    await store.init();
    const s = store.getState();
    expect(s.elapsed.status).toBe("ready");
    expect(s.elapsed.data?.axis).toBe("elapsed");
    expect(s.distance.status).toBe("unavailable");
    expect(s.distance.data).toBeNull();
    expect(s.distance.message).toBeNull();
    expect(distanceUnavailable(s.comparison.data!.alignment)).toBe(true);
    expect(statusReport(s)).toEqual({
      label: "Partially available",
      tone: "notice",
      message: "Unavailable for this pair: telemetry by distance.",
      action: null,
    });
  });

  it("reports nothing when every part loaded", async () => {
    const store = storeFor(fixtureTransport(fixture));
    await store.init();
    expect(statusReport(store.getState())).toBeNull();
  });

  /** The published timing-only result of a comparison whose circuit map hit the time limit. */
  function stoppedByTimeLimit(): { transport: Transport; posts: () => number } {
    const inner = fixtureTransport(fixture);
    let posts = 0;
    const transport: Transport = async (req) => {
      if (req.method === "POST") posts += 1;
      const res = await inner(req);
      if (posts < 2 && res.status === 200 && req.path.includes("/comparison")) {
        const body = res.body as { data: Comparison };
        return {
          status: 200,
          body: {
            ...body,
            data: {
              ...body.data,
              status: "limited",
              availability: { ...body.data.availability, reference: "unavailable", distance: "unavailable", observations: "unavailable" },
              reasons: [...body.data.reasons, {
                code: "spatial_timeout",
                message: "The circuit map took longer than the time limit. Request the comparison again.",
              }],
            },
          },
        };
      }
      return res;
    };
    return { transport, posts: () => posts };
  }

  it("offers to finish a circuit map stopped by the time limit instead of calling it unavailable", async () => {
    const stopped = stoppedByTimeLimit();
    const store = storeFor(stopped.transport);
    await store.init();
    const s = store.getState();
    expect(s.reference.status).toBe("unavailable");
    expect(statusReport(s)).toEqual({
      label: "Partially available",
      tone: "notice",
      message: "The circuit map took too long to prepare.",
      action: { kind: "retry", pane: "comparison" },
    });

    // Retry requests the comparison again, which the backend processes again.
    await store.retry("comparison");
    expect(stopped.posts()).toBe(2);
    expect(store.getState().reference.status).toBe("ready");
    expect(statusReport(store.getState())).toBeNull();
  });
});

describe("an empty catalogue", () => {
  it("says no sessions are available yet and offers a retry", async () => {
    const inner = fixtureTransport(fixture);
    let empty = true;
    const store = storeFor(async (req) => {
      const res = await inner(req);
      if (!empty || req.path !== "catalog" || res.status !== 200) return res;
      const body = res.body as { data: { sessions: unknown[] } };
      return { ...res, body: { ...body, data: { ...body.data, sessions: [] } } };
    });
    await store.init();
    expect(store.getState().connection).toBe("connected");
    expect(statusReport(store.getState())).toEqual({
      label: "Temporarily unavailable",
      tone: "notice",
      message: "No sessions are available yet.",
      action: { kind: "retry", pane: "catalogue" },
    });

    empty = false;
    await store.retry("catalogue");
    expect(store.getState().session.status).not.toBe("idle");
    expect(statusReport(store.getState())?.message).not.toBe("No sessions are available yet.");
  });
});

describe("the one disclaimer", () => {
  const DASH = String.fromCharCode(0x2014);

  function sources(dir: string): Array<{ file: string; text: string }> {
    const out: Array<{ file: string; text: string }> = [];
    for (const name of readdirSync(dir)) {
      const full = path.join(dir, name);
      if (statSync(full).isDirectory()) {
        out.push(...sources(full));
      } else if (/\.(ts|tsx)$/.test(name) && !/\.test\./.test(name) && name !== "contract.gen.ts") {
        out.push({ file: path.relative(path.resolve(here, "../.."), full), text: readFileSync(full, "utf8") });
      }
    }
    return out;
  }
  const files = [
    ...sources(path.resolve(here, ".")),
    ...sources(path.resolve(here, "../../components/trackside")),
    ...sources(path.resolve(here, "../../app/trackside")),
  ];

  it("limits the owner-approved scientific copy to the corner investigation", () => {
    const defining = files.filter((f) => f.text.includes("Missing measurements are left unavailable."));
    expect(defining.map((f) => f.file.replaceAll("\\", "/"))).toEqual(["components/trackside/TechnicalDetail.tsx"]);
    expect(files.some((f) => f.text.includes("may be approximate due to source sampling"))).toBe(false);
  });

  it("leaves none of the retired research caveats in the workstation", () => {
    const retired = [
      "lateral racing lines",
      "Corner-time allocation",
      "Brake reports on or off",
      "Brake is an on/off status, not pressure",
      "Throttle is the reported percentage",
      "Ranges describe the uncertainty",
      "not selectable",
      "Positions use a common registered reference",
    ];
    for (const phrase of retired) {
      expect(files.filter((f) => f.text.includes(phrase)).map((f) => f.file), phrase).toEqual([]);
    }
  });

  it("has no em dash anywhere in the workstation sources", () => {
    expect(files.filter((f) => f.text.includes(DASH)).map((f) => f.file)).toEqual([]);
  });
});
