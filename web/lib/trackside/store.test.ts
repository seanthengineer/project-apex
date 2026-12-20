import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createElement } from "react";
import { renderToString } from "react-dom/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { createClient, TracksideError } from "./client";
import { generationOf } from "./intent";
import type { Transport, TransportRequest } from "./client";
import type { Catalogue, FixtureFile, Job, SessionDetails, SessionSummary } from "./contract";
import { fixtureTransport } from "./fixtureTransport";
import type { FixtureOptions } from "./fixtureTransport";
import {
  createTracksideStore,
  readUrlSelection,
  useTrackside,
  writeUrlSelection,
} from "./store";
import { alignmentNote, statusReport } from "./status";
import type { TracksideState } from "./store";

const here = path.dirname(fileURLToPath(import.meta.url));
const fixture = JSON.parse(
  readFileSync(
    path.resolve(here, "../../../contracts/trackside/v1/fixtures/workstation.json"),
    "utf8",
  ),
) as FixtureFile;

const SESSION = "2026_Synthetic_Grand_Prix";
const LAP_A = `${SESSION}:91:8`;
const LAP_B = `${SESSION}:92:8`;

type Recorded = TransportRequest & { at: number };

/** Wrap a transport so every request is recorded and a hook may intercept it. */
function spy(
  inner: Transport,
  intercept?: (req: TransportRequest, n: number) => Promise<{ status: number; body: unknown }> | undefined,
) {
  const calls: Recorded[] = [];
  const transport: Transport = async (req) => {
    calls.push({ ...req, at: calls.length });
    const replacement = intercept?.(req, calls.length);
    if (replacement) return replacement;
    return inner(req);
  };
  const paths = (method?: string) =>
    calls.filter((c) => !method || c.method === method).map((c) => `${c.method} ${c.path}`);
  return { transport, calls, paths };
}

function storeFor(transport: Transport, initial?: Parameters<typeof createTracksideStore>[1]) {
  return createTracksideStore(createClient(transport), initial);
}

function fixtureStore(options?: FixtureOptions, initial?: Parameters<typeof createTracksideStore>[1]) {
  const s = spy(fixtureTransport(fixture, options));
  return { ...s, store: storeFor(s.transport, initial) };
}

function failure(status: number, code: string, message: string, retryable = false) {
  return {
    status,
    body: { schema_version: 1, error: { code, message, retryable, details: null } },
  };
}

const flush = () => vi.advanceTimersByTimeAsync(0);

/** Deep copy of the fixture with every synthetic provenance marked as provider data. */
function providerFixture(): FixtureFile {
  const walk = (value: unknown): unknown => {
    if (Array.isArray(value)) return value.map(walk);
    if (value && typeof value === "object") {
      return Object.fromEntries(
        Object.entries(value).map(([k, v]) => [
          k,
          k === "data_kind" && v === "synthetic" ? "provider" : walk(v),
        ]),
      );
    }
    return value;
  };
  return walk(fixture) as FixtureFile;
}

/** A catalogue with several sessions, derived from the fixture's single session. */
function catalogueWith(sessions: Array<Partial<SessionSummary> & { session_id: string }>) {
  const base = fixture.responses["/catalog"] as { revision: string; data: Catalogue };
  const template = base.data.sessions[0];
  return {
    ...base,
    data: {
      ...base.data,
      sessions: sessions.map((s) => ({ ...template, ...s })),
    },
  };
}

beforeEach(() => {
  vi.useFakeTimers();
});
afterEach(() => {
  vi.useRealTimers();
});

describe("store: initial load", () => {
  it("init loads catalogue then default session and battle A", async () => {
    const { store, paths } = fixtureStore();
    expect(store.getState().connection).toBe("connecting");
    await store.init();
    const s = store.getState();
    expect(s.connection).toBe("connected");
    expect(s.catalogue.status).toBe("ready");
    expect(s.sessionId).toBe(SESSION);
    expect(s.session.status).toBe("ready");
    expect(s.session.data?.session.session_id).toBe(SESSION);
    expect(s.selection).toEqual({ mode: "official", battle: "A" });
    // Fixture Battle A is a deliberately limited package: data shown, reasons kept.
    expect(s.comparison.status).toBe("limited");
    expect(s.comparison.data?.comparison_id).toBe("synthetic-comparison-v1");
    expect(s.comparison.message).toBe(s.comparison.data?.reasons[0]?.message ?? null);
    expect(s.reference.status).toBe("ready");
    expect(s.reference.data?.reference_id).toBe("synthetic-reference-v1");
    expect(s.distance.data?.axis).toBe("distance");
    expect(s.elapsed.data?.axis).toBe("elapsed");
    expect(s.zoneId).toBeNull();
    expect(s.zone.status).toBe("idle");
    expect(s.synthetic).toBe(true);
    expect(s.revision).toBe("synthetic-v1");
    const order = paths();
    expect(order[0]).toBe("GET catalog");
    expect(order[1]).toBe(`GET sessions/${SESSION}`);
    expect(order[2]).toBe(`POST sessions/${SESSION}/comparison`);
    expect(order.some((p) => p.includes("/zones/"))).toBe(false);
    expect(order.filter((p) => p.includes("/series?axis=distance"))).toHaveLength(1);
    expect(order.filter((p) => p.includes("/series?axis=elapsed"))).toHaveLength(1);
    expect(order.filter((p) => p.startsWith("GET references/"))).toHaveLength(1);
    expect(store.getState().inspection).toBeNull();
  });

  it("synthetic is false when no loaded payload is synthetic", async () => {
    const store = storeFor(fixtureTransport(providerFixture()));
    await store.init();
    expect(store.getState().comparison.status).toBe("limited");
    expect(store.getState().synthetic).toBe(false);
  });

  it("init is idempotent and subscribers are notified until they unsubscribe", async () => {
    const { store, paths } = fixtureStore();
    const listener = vi.fn();
    const off = store.subscribe(listener);
    const first = store.init();
    expect(store.init()).toBe(first);
    await first;
    expect(listener).toHaveBeenCalled();
    expect(paths().filter((p) => p === "GET catalog")).toHaveLength(1);
    off();
    const calls = listener.mock.calls.length;
    await store.selectOfficial("B");
    expect(listener.mock.calls.length).toBe(calls);
  });

  it("sends every selection's requests under a newer generation, also from a later store", async () => {
    const { store, calls } = fixtureStore();
    await store.init();
    await store.selectOfficial("B");
    const generations = () => calls.map((c) => generationOf(c.signal));
    const seen = generations();
    expect(seen.every((g) => typeof g === "number")).toBe(true);
    const battleB = calls.findIndex((c) => c.method === "POST" && JSON.stringify(c.body).includes('"B"'));
    expect(battleB).toBeGreaterThan(0);
    expect(seen[battleB]!).toBeGreaterThan(seen[0]!);
    store.dispose();
    const later = fixtureStore();
    await later.store.init();
    expect(generationOf(later.calls[0]!.signal)!).toBeGreaterThan(Math.max(...(seen as number[])));
    later.store.dispose();
  });

  it("prefers the newest season's first ready session over a restricted-marked one", async () => {
    const catalogue = catalogueWith([
      { session_id: "2025_Old_Grand_Prix", season: 2025, availability: "ready" },
      { session_id: "2026_Restricted_Grand_Prix", season: 2026, availability: "restricted" },
      { session_id: SESSION, season: 2026, availability: "ready" },
    ]);
    const inner = fixtureTransport(fixture);
    const { transport, paths } = spy(inner, (req) =>
      req.path === "catalog" ? Promise.resolve({ status: 200, body: catalogue }) : undefined,
    );
    const store = storeFor(transport);
    await store.init();
    expect(store.getState().sessionId).toBe(SESSION);
    expect(paths()).toContain(`GET sessions/${SESSION}`);
    expect(paths().some((p) => p.includes("2025_Old"))).toBe(false);
    expect(paths().some((p) => p.includes("2026_Restricted"))).toBe(false);
  });

  it("a previously restricted session is requested and opens like any other", async () => {
    const catalogue = catalogueWith([
      { session_id: "2025_Other_Grand_Prix", season: 2025, availability: "ready" },
      {
        session_id: SESSION,
        season: 2024,
        availability: "restricted",
        reasons: [{ code: "firewall", message: "This session is not available in Trackside." }],
      },
    ]);
    const { transport, paths } = spy(fixtureTransport(fixture), (req) =>
      req.path === "catalog" ? Promise.resolve({ status: 200, body: catalogue }) : undefined,
    );
    const store = storeFor(transport);
    await store.init();
    await store.selectSession(SESSION);
    const s = store.getState();
    expect(s.sessionId).toBe(SESSION);
    expect(paths()).toContain(`GET sessions/${SESSION}`);
    expect(s.session.status).toBe("ready");
    expect(s.comparison.data?.comparison_id).toBe("synthetic-comparison-v1");
    // The old reason is not shown: the session is not unavailable.
    expect(statusReport(s)).toBeNull();
  });

  it("a restricted-only catalogue still opens its session on init", async () => {
    const catalogue = catalogueWith([{ session_id: SESSION, season: 2026, availability: "restricted" }]);
    const { transport, paths } = spy(fixtureTransport(fixture), (req) =>
      req.path === "catalog" ? Promise.resolve({ status: 200, body: catalogue }) : undefined,
    );
    const store = storeFor(transport);
    await store.init();
    expect(paths()).toContain(`GET sessions/${SESSION}`);
    expect(store.getState().session.status).toBe("ready");
  });

  it("an availability value this frontend does not know is opened, not blocked and not a crash", async () => {
    const catalogue = catalogueWith([
      { session_id: SESSION, season: 2026, availability: "something_new" as SessionSummary["availability"] },
    ]);
    const { transport, paths } = spy(fixtureTransport(fixture), (req) =>
      req.path === "catalog" ? Promise.resolve({ status: 200, body: catalogue }) : undefined,
    );
    const store = storeFor(transport);
    await store.init();
    expect(paths()).toContain(`GET sessions/${SESSION}`);
    expect(store.getState().session.status).toBe("ready");
  });

  it("only a session with genuinely no source data is never requested", async () => {
    const catalogue = catalogueWith([
      { session_id: SESSION, season: 2026, availability: "ready" },
      {
        session_id: "2024_NoData_Grand_Prix",
        season: 2024,
        availability: "unavailable",
        reasons: [{ code: "no_laps", message: "No laps could be read." }],
      },
    ]);
    const { transport, paths } = spy(fixtureTransport(fixture), (req) =>
      req.path === "catalog" ? Promise.resolve({ status: 200, body: catalogue }) : undefined,
    );
    const store = storeFor(transport);
    await store.init();
    const before = paths().length;
    await store.selectSession("2024_NoData_Grand_Prix");
    const s = store.getState();
    expect(s.sessionId).toBe("2024_NoData_Grand_Prix");
    expect(s.session.status).toBe("unavailable");
    expect(s.selection).toBeNull();
    expect(s.comparison.status).toBe("idle");
    expect(paths().length).toBe(before);
    // The status area says "Source data unavailable" with the one reason; nothing else repeats it.
    expect(statusReport(s)).toEqual({
      label: "Source data unavailable",
      tone: "notice",
      message: "Choose another session.",
      action: null,
    });
  });

  it("selectSeason opens the first openable session of that season", async () => {
    const catalogue = catalogueWith([
      { session_id: SESSION, season: 2026, availability: "ready" },
      { session_id: "2025_Limited_Grand_Prix", season: 2025, availability: "limited" },
      { session_id: "2025_Ready_Grand_Prix", season: 2025, availability: "ready" },
    ]);
    const { transport, paths } = spy(fixtureTransport(fixture), (req) =>
      req.path === "catalog" ? Promise.resolve({ status: 200, body: catalogue }) : undefined,
    );
    const store = storeFor(transport);
    await store.init();
    // The fixture serves no 2025 session details, so the session pane reports unavailable.
    await store.selectSeason(2025);
    expect(store.getState().sessionId).toBe("2025_Ready_Grand_Prix");
    expect(paths()).toContain("GET sessions/2025_Ready_Grand_Prix");
    expect(store.getState().session.status).toBe("unavailable");
  });
});

describe("store: connection and failures", () => {
  it("403 real_data_disabled sets connection disabled and loads nothing", async () => {
    const { transport, paths } = spy(fixtureTransport(fixture), (req) =>
      req.path === "catalog"
        ? Promise.resolve(failure(403, "real_data_disabled", "Real data access is disabled."))
        : undefined,
    );
    const store = storeFor(transport);
    await store.init();
    const s = store.getState();
    expect(s.connection).toBe("disabled");
    expect(s.catalogue.status).toBe("unavailable");
    expect(s.catalogue.error?.code).toBe("real_data_disabled");
    expect(s.sessionId).toBeNull();
    expect(paths()).toEqual(["GET catalog"]);
  });

  it("a misconfigured server reads like a disabled one and loads nothing", async () => {
    const { transport, paths } = spy(fixtureTransport(fixture), (req) =>
      req.path === "catalog"
        ? Promise.resolve(failure(503, "trackside_misconfigured", "Trackside is not configured on this server."))
        : undefined,
    );
    const store = storeFor(transport);
    await store.init();
    expect(store.getState().connection).toBe("disabled");
    expect(paths()).toEqual(["GET catalog"]);
  });

  it("an HTML rate-limit page from the reverse proxy is a temporary failure", async () => {
    const { transport } = spy(fixtureTransport(fixture), (req, n) =>
      req.path === "catalog" && n === 1 ? Promise.resolve({ status: 429, body: null }) : undefined,
    );
    const store = storeFor(transport);
    await store.init();
    expect(store.getState().connection).toBe("error");
    expect(store.getState().catalogue.error?.retryable).toBe(true);
    expect(statusReport(store.getState())?.action).toEqual({ kind: "retry", pane: "catalogue" });
    await store.retry("catalogue");
    expect(store.getState().connection).toBe("connected");
  });

  it("a catalogue failure sets connection error and retry(catalogue) recovers", async () => {
    const { store } = fixtureStore({ failOnce: ["catalog"] });
    await store.init();
    expect(store.getState().connection).toBe("error");
    expect(store.getState().catalogue.status).toBe("error");
    expect(store.getState().catalogue.error?.retryable).toBe(true);
    await store.retry("catalogue");
    const s = store.getState();
    expect(s.connection).toBe("connected");
    expect(s.catalogue.status).toBe("ready");
    expect(s.comparison.data?.comparison_id).toBe("synthetic-comparison-v1");
  });

  it("422 free selection surfaces the reason and clears dependent panes", async () => {
    const { transport } = spy(fixtureTransport(fixture), (req) =>
      req.method === "POST" && (req.body as { mode?: string })?.mode === "free"
        ? Promise.resolve(
            failure(422, "lap_ineligible", "Lap 9 was deleted and cannot be compared."),
          )
        : undefined,
    );
    const store = storeFor(transport);
    await store.init();
    expect(store.getState().reference.status).toBe("ready");
    await store.selectFree(LAP_A, LAP_B);
    const s = store.getState();
    expect(s.selection).toEqual({ mode: "free", lap_a: LAP_A, lap_b: LAP_B });
    expect(s.comparison.status).toBe("rejected");
    expect(s.comparison.error?.status).toBe(422);
    expect(s.comparison.message).toBe("Lap 9 was deleted and cannot be compared.");
    expect(s.comparison.data).toBeNull();
    for (const pane of [s.reference, s.distance, s.elapsed]) {
      expect(pane.status).toBe("unavailable");
      expect(pane.data).toBeNull();
      // Only the comparison pane carries the sentence; the others say "Unavailable" and nothing more.
      expect(pane.message).toBeNull();
    }
    expect(statusReport(s)?.message).toBe("These laps could not be compared.");
  });

  it("retryable failure then retry resubmits the original request", async () => {
    const { store, calls } = fixtureStore({ failOnce: [`sessions/${SESSION}/comparison`] });
    await store.init();
    let s = store.getState();
    expect(s.comparison.status).toBe("error");
    expect(s.comparison.error?.retryable).toBe(true);
    expect(s.reference.status).toBe("error");
    await store.retry("comparison");
    s = store.getState();
    expect(s.comparison.status).toBe("limited");
    expect(s.reference.status).toBe("ready");
    const posts = calls.filter((c) => c.method === "POST");
    expect(posts).toHaveLength(2);
    expect(posts[1].body).toEqual(posts[0].body);
    expect(posts[1].body).toEqual({ mode: "official", battle: "A" });
  });

  it("retrying a failed part refetches only that part", async () => {
    const { store, paths } = fixtureStore({
      failOnce: ["comparisons/synthetic-comparison-v1/series?axis=distance"],
    });
    await store.init();
    expect(store.getState().distance.status).toBe("error");
    expect(store.getState().elapsed.status).toBe("ready");
    expect(store.getState().comparison.status).toBe("limited");
    const posts = paths("POST").length;
    await store.retry("distance");
    expect(store.getState().distance.status).toBe("ready");
    expect(paths("POST")).toHaveLength(posts);
    expect(paths().filter((p) => p.includes("axis=distance")).length).toBe(2);
    expect(paths().filter((p) => p.includes("axis=elapsed")).length).toBe(1);
  });

  it("a revision mismatch on the summary refetches the catalogue and session once", async () => {
    const { transport, paths } = spy(fixtureTransport(fixture), undefined);
    const wrapped: Transport = async (req) => {
      const res = await transport(req);
      const scoped =
        req.path.includes("/comparison") || req.path.startsWith("comparisons/") || req.path.startsWith("references/");
      if (scoped && res.status === 200 && res.body && typeof res.body === "object") {
        return { status: 200, body: { ...(res.body as object), revision: "rev-2" } };
      }
      return res;
    };
    const store = storeFor(wrapped);
    await store.init();
    const s = store.getState();
    expect(s.comparison.status).toBe("limited");
    expect(s.revision).toBe("rev-2");
    expect(s.reference.status).toBe("ready");
    expect(s.distance.status).toBe("ready");
    expect(paths().filter((p) => p === "GET catalog")).toHaveLength(2);
    expect(paths().filter((p) => p === `GET sessions/${SESSION}`)).toHaveLength(2);
    // One refresh per selection, however many parts follow; a new selection may refresh again.
    await store.selectOfficial("B");
    expect(paths().filter((p) => p === "GET catalog")).toHaveLength(3);
  });

  it("409 session_pending prepares the session, polls its job and reloads the details", async () => {
    let sessionGets = 0;
    const sessionPath = `sessions/${SESSION}`;
    const job = (state: Job["state"], extra: Partial<Job> = {}): Job => ({
      job_id: "session-job",
      kind: "session",
      session_id: SESSION,
      comparison_id: null,
      state,
      stage: state === "succeeded" ? "complete" : "loading",
      message: state === "succeeded" ? "Ready." : "Loading the session timing records.",
      result_url: null,
      availability: {},
      error: null,
      retry_after_ms: 500,
      ...extra,
    });
    const { transport, paths } = spy(fixtureTransport(fixture), (req) => {
      if (req.method === "GET" && req.path === sessionPath) {
        sessionGets += 1;
        if (sessionGets === 1) {
          return Promise.resolve(failure(409, "session_pending", "Session is not prepared.", true));
        }
        return undefined;
      }
      if (req.method === "POST" && req.path === `${sessionPath}/prepare`) {
        return Promise.resolve({
          status: 202,
          body: { schema_version: 1, revision: "synthetic-v1", data: job("queued") },
        });
      }
      if (req.method === "GET" && req.path === "jobs/session-job") {
        const polls = paths("GET").filter((p) => p === "GET jobs/session-job").length;
        return Promise.resolve({
          status: 200,
          body: {
            schema_version: 1,
            revision: "synthetic-v1",
            data: polls < 2 ? job("running") : job("succeeded", { retry_after_ms: null }),
          },
        });
      }
      return undefined;
    });
    const store = storeFor(transport);
    const done = store.init();
    await vi.advanceTimersByTimeAsync(0);
    expect(store.getState().session.status).toBe("loading");
    await vi.advanceTimersByTimeAsync(600);
    // The status label, never the backend sentence.
    expect(store.getState().session.message).toBe("Loading");
    expect(store.getState().job?.job_id).toBe("session-job");
    await vi.advanceTimersByTimeAsync(5000);
    await done;
    expect(store.getState().session.status).toBe("ready");
    expect(store.getState().comparison.data?.comparison_id).toBe("synthetic-comparison-v1");
    expect(paths().filter((p) => p === `GET ${sessionPath}`)).toHaveLength(2);
    expect(paths().some((p) => p.startsWith("DELETE"))).toBe(false);
  });

  it("prepares a session again, once, when a backend restart lost its job", async () => {
    const sessionPath = `sessions/${SESSION}`;
    let prepared = 0;
    let sessionGets = 0;
    const job = (id: string, state: Job["state"]): Job => ({
      job_id: id, kind: "session", session_id: SESSION, comparison_id: null, state,
      stage: state === "succeeded" ? "complete" : "loading", message: "m", result_url: null,
      availability: {}, error: null, retry_after_ms: 500,
    });
    const { transport, paths } = spy(fixtureTransport(fixture), (req) => {
      if (req.method === "GET" && req.path === sessionPath) {
        sessionGets += 1;
        return sessionGets === 1 ? Promise.resolve(failure(409, "session_pending", "Prepare it.", true)) : undefined;
      }
      if (req.method === "POST" && req.path === `${sessionPath}/prepare`) {
        prepared += 1;
        return Promise.resolve({ status: 202, body: { schema_version: 1, revision: "r", data: job(`job-${prepared}`, "queued") } });
      }
      if (req.method === "GET" && req.path === "jobs/job-1") {
        return Promise.resolve(failure(404, "job_not_found", "This processing job is unavailable."));
      }
      if (req.method === "GET" && req.path === "jobs/job-2") {
        return Promise.resolve({ status: 200, body: { schema_version: 1, revision: "r", data: job("job-2", "succeeded") } });
      }
      return undefined;
    });
    const store = storeFor(transport);
    const done = store.init();
    await vi.advanceTimersByTimeAsync(10_000);
    await done;
    expect(prepared).toBe(2);
    expect(store.getState().session.status).toBe("ready");
    expect(paths().some((p) => p.startsWith("DELETE"))).toBe(false);
  });

  it("offers a retry when session preparation is lost twice", async () => {
    const sessionPath = `sessions/${SESSION}`;
    let prepared = 0;
    const job = (id: string): Job => ({
      job_id: id, kind: "session", session_id: SESSION, comparison_id: null, state: "queued",
      stage: "loading", message: "m", result_url: null, availability: {}, error: null, retry_after_ms: 500,
    });
    const { transport } = spy(fixtureTransport(fixture), (req) => {
      if (req.method === "GET" && req.path === sessionPath) {
        return Promise.resolve(failure(409, "session_pending", "Prepare it.", true));
      }
      if (req.method === "POST" && req.path === `${sessionPath}/prepare`) {
        prepared += 1;
        return Promise.resolve({ status: 202, body: { schema_version: 1, revision: "r", data: job(`job-${prepared}`) } });
      }
      if (req.method === "GET" && req.path.startsWith("jobs/")) {
        return Promise.resolve(failure(404, "job_not_found", "This processing job is unavailable."));
      }
      return undefined;
    });
    const store = storeFor(transport);
    const done = store.init();
    await vi.advanceTimersByTimeAsync(10_000);
    await done;
    expect(prepared).toBe(2);
    const s = store.getState();
    expect(s.session.status).toBe("error");
    expect(s.session.error?.retryable).toBe(true);
    expect(statusReport(s)?.action).toEqual({ kind: "retry", pane: "session" });
  });
});

describe("store: panes", () => {
  it("rejected battle sets comparison rejected with reasons and clears panes", async () => {
    const { store } = fixtureStore();
    await store.init();
    expect(store.getState().reference.data).not.toBeNull();
    await store.selectZone(1);
    expect(store.getState().zone.status).toBe("ready");
    await store.selectOfficial("B");
    const s = store.getState();
    expect(s.selection).toEqual({ mode: "official", battle: "B" });
    expect(s.comparison.status).toBe("rejected");
    expect(s.comparison.data?.status).toBe("rejected");
    expect(s.comparison.data?.reasons.length).toBeGreaterThan(0);
    expect(s.comparison.message).toBe(s.comparison.data?.reasons[0].message);
    for (const pane of [s.reference, s.distance, s.elapsed, s.zone]) {
      expect(pane.status).toBe("unavailable");
      expect(pane.data).toBeNull();
      expect(pane.message).toBeNull();
    }
    expect(s.zoneId).toBeNull();
    expect(s.revision).toBe("synthetic-v1");
  });

  it("swapRoles requests swapped lap order", async () => {
    const { store, calls } = fixtureStore();
    await store.init();
    await store.swapRoles();
    const post = calls.filter((c) => c.method === "POST").at(-1);
    expect(post?.body).toEqual({ mode: "free", lap_a: LAP_B, lap_b: LAP_A });
    const s = store.getState();
    expect(s.selection).toEqual({ mode: "free", lap_a: LAP_B, lap_b: LAP_A });
    expect(s.comparison.data?.comparison_id).toBe("synthetic-swapped-v1");
    expect(s.comparison.data?.roles.A?.lap_id).toBe(LAP_B);
    expect(s.distance.data?.comparison_id).toBe("synthetic-swapped-v1");
    await store.swapRoles();
    expect(store.getState().comparison.data?.comparison_id).toBe("synthetic-free-v1");
  });

  it("swapRoles does nothing when a role is missing", async () => {
    const { store, calls } = fixtureStore();
    await store.init();
    await store.selectOfficial("B");
    const before = calls.length;
    await store.swapRoles();
    expect(calls.length).toBe(before);
  });

  it("zone fetch only on selectZone, once per comparison", async () => {
    const { store, paths } = fixtureStore();
    await store.init();
    expect(paths().some((p) => p.includes("/zones/"))).toBe(false);
    await store.selectZone(1);
    expect(store.getState().zoneId).toBe(1);
    expect(store.getState().zone.status).toBe("ready");
    expect(store.getState().zone.data?.zone_id).toBe(1);
    expect(paths().filter((p) => p.includes("/zones/1"))).toHaveLength(1);
    await store.selectZone(null);
    expect(store.getState().zone.status).toBe("idle");
    await store.selectZone(1);
    expect(store.getState().zone.status).toBe("ready");
    expect(paths().filter((p) => p.includes("/zones/1"))).toHaveLength(1);
    // Changing the pair resets the zone selection.
    await store.selectOfficial("B");
    expect(store.getState().zoneId).toBeNull();
  });

  it("setInspection stores a finite range or null", async () => {
    const { store } = fixtureStore();
    await store.init();
    store.setInspection([120, 480]);
    expect(store.getState().inspection).toEqual([120, 480]);
    store.setInspection([Number.NaN, 10]);
    expect(store.getState().inspection).toBeNull();
    store.setInspection([1, 2]);
    store.setInspection(null);
    expect(store.getState().inspection).toBeNull();
  });
});

describe("store: progressive loading and jobs", () => {
  it("progressive: timing visible while reference pending", async () => {
    const { store, paths } = fixtureStore({ asJobs: true });
    const done = store.init();
    await flush();
    let s = store.getState();
    expect(s.job?.state).toBe("running");
    expect(s.job?.comparison_id).toBe("synthetic-comparison-v1");
    expect(s.comparison.status).toBe("limited");
    expect(s.comparison.data?.timing_delta).not.toBeNull();
    expect(s.reference.status).toBe("loading");
    expect(s.reference.message).toBe("Processing comparison");
    expect(s.reference.data).toBeNull();
    expect(s.distance.status).toBe("loading");
    expect(s.elapsed.status).toBe("loading");
    expect(paths().some((p) => p.startsWith("GET references/"))).toBe(false);

    await vi.advanceTimersByTimeAsync(800); // reference and registration ready
    s = store.getState();
    expect(s.reference.status).toBe("ready");
    expect(s.reference.data).not.toBeNull();
    expect(s.distance.status).toBe("loading");
    expect(s.distance.message).toBe("Processing comparison");

    await vi.advanceTimersByTimeAsync(10_000);
    await done;
    s = store.getState();
    expect(s.job?.state).toBe("succeeded");
    expect(s.reference.status).toBe("ready");
    expect(s.distance.status).toBe("ready");
    expect(s.elapsed.status).toBe("ready");
    // Each ready part is fetched once, however many polls report it.
    expect(paths().filter((p) => p.startsWith("GET references/"))).toHaveLength(1);
    expect(paths().filter((p) => p.includes("axis=distance"))).toHaveLength(1);
    expect(paths().filter((p) => p.includes("axis=elapsed"))).toHaveLength(1);
    expect(paths().some((p) => p.startsWith("DELETE"))).toBe(false);
  });

  it("stale job result is ignored after reselect and the job is never cancelled", async () => {
    const { store, paths } = fixtureStore({ asJobs: true });
    const first = store.init();
    await vi.advanceTimersByTimeAsync(900);
    expect(store.getState().comparison.data?.comparison_id).toBe("synthetic-comparison-v1");
    expect(store.getState().reference.status).toBe("ready");

    const second = store.selectOfficial("B");
    let s = store.getState();
    expect(s.comparison.data).toBeNull();
    expect(s.reference.data).toBeNull();
    expect(s.job).toBeNull();

    await vi.advanceTimersByTimeAsync(30_000);
    await Promise.all([first, second]);
    s = store.getState();
    expect(s.selection).toEqual({ mode: "official", battle: "B" });
    expect(s.comparison.status).toBe("rejected");
    expect(s.comparison.data?.comparison_id).toBe("synthetic-rejected-v1");
    expect(s.reference.data).toBeNull();
    expect(s.distance.data).toBeNull();
    expect(s.elapsed.data).toBeNull();
    expect(paths().some((p) => p.startsWith("DELETE"))).toBe(false);
    // The superseded job is not polled after the switch.
    expect(paths().filter((p) => p === "GET jobs/synthetic-comparison-v1")).toHaveLength(1);
  });

  it("a late part response for a superseded selection is dropped", async () => {
    let release: (() => void) | undefined;
    const held = new Promise<void>((resolve) => {
      release = resolve;
    });
    const inner = fixtureTransport(fixture);
    const transport: Transport = async (req) => {
      if (req.path === "references/synthetic-reference-v1") await held;
      return inner(req);
    };
    const store = storeFor(transport);
    const first = store.init();
    await flush();
    expect(store.getState().reference.status).toBe("loading");
    const second = store.selectOfficial("B");
    await flush();
    release?.();
    await Promise.all([first, second]);
    const s = store.getState();
    expect(s.comparison.status).toBe("rejected");
    expect(s.reference.status).toBe("unavailable");
    expect(s.reference.data).toBeNull();
  });

  it("stale series with wrong axis or comparison_id is dropped", async () => {
    const inner = fixtureTransport(fixture);
    const transport: Transport = async (req) => {
      const res = await inner(req);
      const body = res.body as { data: Record<string, unknown> };
      if (req.path.includes("axis=distance")) {
        return { status: 200, body: { ...body, data: { ...body.data, axis: "elapsed" } } };
      }
      if (req.path.includes("axis=elapsed")) {
        return {
          status: 200,
          body: { ...body, data: { ...body.data, comparison_id: "some-other-comparison" } },
        };
      }
      return res;
    };
    const store = storeFor(transport);
    await store.init();
    const s = store.getState();
    expect(s.distance.data).toBeNull();
    expect(s.distance.status).toBe("error");
    expect(s.elapsed.data).toBeNull();
    expect(s.elapsed.status).toBe("error");
    expect(s.reference.status).toBe("ready");
    expect(s.comparison.status).toBe("limited");
  });

  it("a part whose revision differs from the summary is not applied", async () => {
    const inner = fixtureTransport(fixture);
    const transport: Transport = async (req) => {
      const res = await inner(req);
      if (req.path.startsWith("references/")) {
        return { status: 200, body: { ...(res.body as object), revision: "older" } };
      }
      return res;
    };
    const store = storeFor(transport);
    await store.init();
    expect(store.getState().reference.data).toBeNull();
    expect(store.getState().reference.status).toBe("error");
    expect(store.getState().distance.status).toBe("ready");
  });

  it("job failure marks unfinished panes error and retry resubmits", async () => {
    const failedJob = (): Job => ({
      job_id: "synthetic-comparison-v1",
      kind: "comparison",
      session_id: SESSION,
      comparison_id: "synthetic-comparison-v1",
      state: "failed",
      stage: "registering",
      message: "Processing stopped.",
      result_url: null,
      availability: { timing: "ready", reference: "ready", distance: "pending" },
      error: {
        code: "processing_failed",
        message: "Registration failed.",
        retryable: true,
        details: null,
      },
      retry_after_ms: null,
    });
    let jobGets = 0;
    const { transport, calls } = spy(
      fixtureTransport(fixture, { asJobs: true }),
      (req) => {
        if (req.method === "GET" && req.path === "jobs/synthetic-comparison-v1") {
          jobGets += 1;
          if (jobGets === 1) {
            return Promise.resolve({
              status: 200,
              body: { schema_version: 1, revision: "synthetic-v1", data: failedJob() },
            });
          }
        }
        return undefined;
      },
    );
    const store = storeFor(transport);
    const done = store.init();
    await vi.advanceTimersByTimeAsync(2000);
    await done;
    let s = store.getState();
    expect(s.job?.state).toBe("failed");
    expect(s.comparison.status).toBe("limited"); // usable preview summary is kept
    expect(s.distance.status).toBe("error");
    expect(s.distance.error?.code).toBe("processing_failed");
    expect(s.distance.error?.retryable).toBe(true);
    expect(s.elapsed.status).toBe("error");
    // The sentence is written once, by the status area; the pane keeps the error for its retry.
    expect(s.distance.message).toBeNull();
    expect(s.distance.error?.message).toBe("Registration failed.");
    expect(statusReport(s)).toMatchObject({
      label: "Temporarily unavailable",
      message: "Could not load circuit map.",
      // One message and one Retry for the whole failure: the first part that failed carries it.
      action: { kind: "retry", pane: "reference" },
    });
    for (const pane of [s.reference, s.distance, s.elapsed]) expect(pane.message).toBeNull();

    const retry = store.retry("distance");
    await vi.advanceTimersByTimeAsync(10_000);
    await retry;
    s = store.getState();
    expect(calls.filter((c) => c.method === "POST")).toHaveLength(2);
    expect(s.distance.status).toBe("ready");
    expect(s.job?.state).toBe("succeeded");
  });

  it("retries transient poll failures up to three times and then marks panes error", async () => {
    const outage = (n: number) => (req: TransportRequest, count: number) => {
      void count;
      if (req.method === "GET" && req.path.startsWith("jobs/")) {
        outageSeen += 1;
        if (outageSeen <= n) return Promise.resolve(failure(503, "provider_unavailable", "Down.", true));
      }
      return undefined;
    };
    let outageSeen = 0;

    // Two failures: the store resumes the same job and completes.
    let s1 = spy(fixtureTransport(fixture, { asJobs: true }), outage(2));
    let store = storeFor(s1.transport);
    let done = store.init();
    await vi.advanceTimersByTimeAsync(60_000);
    await done;
    expect(store.getState().job?.state).toBe("succeeded");
    expect(store.getState().distance.status).toBe("ready");
    expect(s1.paths("POST")).toHaveLength(1);

    // Four consecutive failures: three retries are used, then panes go to error.
    outageSeen = 0;
    s1 = spy(fixtureTransport(fixture, { asJobs: true }), outage(99));
    store = storeFor(s1.transport);
    done = store.init();
    await vi.advanceTimersByTimeAsync(60_000);
    await done;
    const s = store.getState();
    expect(s1.paths().filter((p) => p.startsWith("GET jobs/"))).toHaveLength(4);
    expect(s.comparison.status).toBe("limited"); // preview summary stays usable
    expect(s.reference.status).toBe("error");
    expect(s.reference.error?.retryable).toBe(true);
    expect(s1.paths().some((p) => p.startsWith("DELETE"))).toBe(false);
  });

  it("a non-retryable poll failure goes straight to error", async () => {
    const { transport, paths } = spy(fixtureTransport(fixture, { asJobs: true }), (req) =>
      req.method === "GET" && req.path.startsWith("jobs/")
        ? Promise.resolve(failure(403, "origin_not_allowed", "Not permitted."))
        : undefined,
    );
    const store = storeFor(transport);
    const done = store.init();
    await vi.advanceTimersByTimeAsync(10_000);
    await done;
    expect(paths().filter((p) => p.startsWith("GET jobs/"))).toHaveLength(1);
    expect(paths("POST")).toHaveLength(1);
    expect(store.getState().reference.status).toBe("error");
    expect(store.getState().reference.error?.status).toBe(403);
  });

  it("requests a comparison again, once, when a backend restart lost its job", async () => {
    let lost = 1;
    const { transport, paths } = spy(fixtureTransport(fixture, { asJobs: true }), (req) => {
      if (req.method === "GET" && req.path.startsWith("jobs/") && lost > 0) {
        lost -= 1;
        return Promise.resolve(failure(404, "job_not_found", "This processing job is unavailable."));
      }
      return undefined;
    });
    const store = storeFor(transport);
    const done = store.init();
    await vi.advanceTimersByTimeAsync(30_000);
    await done;
    expect(paths("POST")).toHaveLength(2);
    expect(store.getState().job?.state).toBe("succeeded");
    expect(store.getState().reference.status).toBe("ready");
    expect(paths().some((p) => p.startsWith("DELETE"))).toBe(false);
  });

  it("shows a ready comparison the automatic request returns under a new comparison id", async () => {
    const key = `/sessions/${SESSION}/comparison?mode=official&battle=A`;
    const original = fixture.responses[key] as { data: { comparison_id: string } };
    const replacement = structuredClone(original);
    replacement.data.comparison_id = "synthetic-comparison-reissued";
    let posts = 0;
    let lost = 1;
    const { transport } = spy(fixtureTransport(fixture, { asJobs: true }), (req) => {
      if (req.method === "POST" && req.path === `sessions/${SESSION}/comparison`) {
        posts += 1;
        return posts === 2 ? Promise.resolve({ status: 200, body: replacement }) : undefined;
      }
      if (req.method === "GET" && req.path.startsWith("jobs/") && lost > 0) {
        lost -= 1;
        return Promise.resolve(failure(404, "job_not_found", "This processing job is unavailable."));
      }
      return undefined;
    });
    const store = storeFor(transport);
    const done = store.init();
    await vi.advanceTimersByTimeAsync(30_000);
    await done;
    expect(posts).toBe(2);
    const s = store.getState();
    // Battle A is limited in the fixture; what matters is that the reissued comparison is shown.
    expect(s.comparison.status).toBe("limited");
    expect(s.comparison.data?.comparison_id).toBe("synthetic-comparison-reissued");
    expect(s.reference.status).toBe("ready");
  });

  it("offers a retry when the job is lost again after the automatic request", async () => {
    const { transport, paths } = spy(fixtureTransport(fixture, { asJobs: true }), (req) =>
      req.method === "GET" && req.path.startsWith("jobs/")
        ? Promise.resolve(failure(404, "job_not_found", "This processing job is unavailable."))
        : undefined,
    );
    const store = storeFor(transport);
    const done = store.init();
    await vi.advanceTimersByTimeAsync(30_000);
    await done;
    expect(paths("POST")).toHaveLength(2);
    const s = store.getState();
    expect(s.reference.status).toBe("error");
    expect(s.reference.error?.retryable).toBe(true);
    expect(statusReport(s)?.action).toEqual({ kind: "retry", pane: "reference" });
  });

  it("dispose stops polling and further updates", async () => {
    const { store, paths } = fixtureStore({ asJobs: true });
    const listener = vi.fn();
    store.subscribe(listener);
    const done = store.init();
    await vi.advanceTimersByTimeAsync(900);
    store.dispose();
    const calls = listener.mock.calls.length;
    const requests = paths().length;
    await vi.advanceTimersByTimeAsync(30_000);
    await done;
    expect(listener.mock.calls.length).toBe(calls);
    expect(paths().length).toBe(requests);
    expect(paths().some((p) => p.startsWith("DELETE"))).toBe(false);
  });
});

describe("url selection", () => {
  it("url round trip", async () => {
    const { store } = fixtureStore();
    await store.init();
    await store.selectZone(1);
    let query = writeUrlSelection(store.getState());
    expect(readUrlSelection(query)).toEqual({
      session: SESSION,
      mode: "official",
      battle: "A",
      zone: 1,
    });
    expect(readUrlSelection(`?${query}`)).toEqual(readUrlSelection(query));

    await store.selectFree(LAP_A, LAP_B);
    query = writeUrlSelection(store.getState());
    expect(readUrlSelection(query)).toEqual({
      session: SESSION,
      mode: "free",
      lapA: LAP_A,
      lapB: LAP_B,
    });
    expect(query).not.toContain("zone");
    expect(query.startsWith("?")).toBe(false);
  });

  it("readUrlSelection ignores invalid values", () => {
    expect(readUrlSelection("")).toEqual({});
    expect(readUrlSelection("mode=official&battle=A")).toEqual({});
    expect(readUrlSelection("session=s&mode=official&battle=Z&zone=-3")).toEqual({
      session: "s",
      mode: "official",
    });
    expect(readUrlSelection("session=s&mode=free&lapA=x")).toEqual({
      session: "s",
      mode: "official",
    });
    expect(readUrlSelection("session=s&zone=2.5")).toEqual({ session: "s", mode: "official" });
    expect(
      writeUrlSelection({
        sessionId: null,
        selection: null,
        zoneId: null,
      } as unknown as TracksideState),
    ).toBe("");
  });

  it("opens the selection given by the URL when it is valid", async () => {
    const { store, calls } = fixtureStore(undefined, {
      initial: { session: SESSION, mode: "free", lapA: LAP_B, lapB: LAP_A, zone: 1 },
    });
    await store.init();
    const s = store.getState();
    expect(s.selection).toEqual({ mode: "free", lap_a: LAP_B, lap_b: LAP_A });
    expect(s.comparison.data?.comparison_id).toBe("synthetic-swapped-v1");
    expect(s.zoneId).toBe(1);
    expect(s.zone.status).toBe("ready");
    expect(calls.find((c) => c.method === "POST")?.body).toEqual({
      mode: "free",
      lap_a: LAP_B,
      lap_b: LAP_A,
    });
  });

  it("falls back to the default when the URL does not match the catalogue or laps", async () => {
    const unknown = fixtureStore(undefined, { initial: { session: "nope", mode: "official", battle: "B" } });
    await unknown.store.init();
    expect(unknown.store.getState().sessionId).toBe(SESSION);
    expect(unknown.store.getState().selection).toEqual({ mode: "official", battle: "A" });

    const badLaps = fixtureStore(undefined, {
      initial: { session: SESSION, mode: "free", lapA: "x:1:1", lapB: "x:2:1" },
    });
    await badLaps.store.init();
    expect(badLaps.store.getState().selection).toEqual({ mode: "official", battle: "A" });
  });

  it("keeps a rejected default battle selected with its reasons", async () => {
    const { store } = fixtureStore(undefined, {
      initial: { session: SESSION, mode: "official", battle: "B" },
    });
    await store.init();
    expect(store.getState().selection).toEqual({ mode: "official", battle: "B" });
    expect(store.getState().comparison.status).toBe("rejected");
  });
});

describe("useTrackside", () => {
  it("selects a slice of the store state", async () => {
    const { store } = fixtureStore();
    await store.init();
    const render = () =>
      renderToString(
        createElement(function Probe() {
          const id = useTrackside(store, (s) => s.sessionId);
          const status = useTrackside(store, (s) => s.comparison.status);
          return createElement("p", null, `${id}|${status}`);
        }),
      );
    expect(render()).toContain(`${SESSION}|limited`);
  });

  it("exposes TracksideError instances on failed panes", async () => {
    const { store } = fixtureStore({ failOnce: ["catalog"] });
    await store.init();
    expect(store.getState().catalogue.error).toBeInstanceOf(TracksideError);
  });
});

describe("store: review fixes", () => {
  const SUMMARY_PATH = `sessions/${SESSION}/comparison?mode=official&battle=A`;

  it("I1: a failed part is not re-requested on every poll tick; retry requests it once more", async () => {
    const { transport, paths } = spy(fixtureTransport(fixture, { asJobs: true }), (req) =>
      req.path.includes("axis=distance")
        ? Promise.resolve(failure(500, "serving_failure", "Distance traces failed."))
        : undefined,
    );
    const store = storeFor(transport);
    const seen: string[] = [];
    store.subscribe(() => {
      const status = store.getState().distance.status;
      if (seen.at(-1) !== status) seen.push(status);
    });
    const done = store.init();
    await vi.advanceTimersByTimeAsync(30_000);
    await done;
    expect(store.getState().job?.state).toBe("succeeded");
    expect(store.getState().distance.status).toBe("error");
    expect(paths().filter((p) => p.includes("axis=distance"))).toHaveLength(1);
    // Once it fails it stays failed: no loading flicker back.
    expect(seen.slice(seen.indexOf("error"))).toEqual(["error"]);
    expect(store.getState().elapsed.status).toBe("ready");

    await store.retry("distance");
    expect(paths().filter((p) => p.includes("axis=distance"))).toHaveLength(2);
    expect(store.getState().distance.status).toBe("error");
  });

  it("I2: a prepareSession that resolves after a reselect leaves the new selection untouched", async () => {
    const other = "2025_Other_Grand_Prix";
    const catalogue = catalogueWith([
      { session_id: SESSION, season: 2026, availability: "ready" },
      { session_id: other, season: 2025, availability: "ready" },
    ]);
    let release: (() => void) | undefined;
    const held = new Promise<void>((resolve) => {
      release = resolve;
    });
    const inner = fixtureTransport(fixture);
    const lateJob: Job = {
      job_id: "late-job",
      kind: "session",
      session_id: other,
      comparison_id: null,
      state: "running",
      stage: "loading",
      message: "Late job message.",
      result_url: null,
      availability: {},
      error: null,
      retry_after_ms: 500,
    };
    const { transport, paths } = spy(async (req) => {
      if (req.path === "catalog") return { status: 200, body: catalogue };
      if (req.path === `sessions/${other}`) {
        return failure(409, "session_pending", "Not prepared.", true);
      }
      if (req.path === `sessions/${other}/prepare`) {
        await held; // ignores the abort signal on purpose
        return { status: 202, body: { schema_version: 1, revision: "synthetic-v1", data: lateJob } };
      }
      return inner(req);
    });
    const store = storeFor(transport);
    await store.init();
    expect(store.getState().sessionId).toBe(SESSION);
    const first = store.selectSession(other);
    await flush();
    expect(store.getState().session.status).toBe("loading");
    const second = store.selectSession(SESSION);
    await flush();
    release?.();
    await vi.advanceTimersByTimeAsync(5000);
    await Promise.all([first, second]);
    const s = store.getState();
    expect(s.sessionId).toBe(SESSION);
    expect(s.session.status).toBe("ready");
    expect(s.session.message).toBeNull();
    expect(s.job).toBeNull();
    expect(s.comparison.data?.comparison_id).toBe("synthetic-comparison-v1");
    expect(paths().some((p) => p.includes("jobs/late-job"))).toBe(false);
  });

  it("M7: elapsed carrying a reference is accepted while the summary has none, then reloads once", async () => {
    let jobGets = 0;
    const inner = fixtureTransport(fixture, { asJobs: true });
    const { transport, paths } = spy(async (req) => {
      const res = await inner(req);
      const body = res.body as { data: Record<string, unknown> };
      if (req.method === "GET" && req.path.startsWith("jobs/")) {
        jobGets += 1;
        if (jobGets === 1) {
          // Live-backend order: elapsed is ready before the reference association.
          return {
            status: 200,
            body: {
              ...body,
              data: {
                ...body.data,
                availability: {
                  timing: "ready",
                  reference: "pending",
                  distance: "pending",
                  elapsed: "ready",
                  observations: "pending",
                },
              },
            },
          };
        }
      }
      if (req.path === SUMMARY_PATH && jobGets < 2) {
        return { status: 200, body: { ...body, data: { ...body.data, reference_id: null } } };
      }
      return res;
    });
    const store = storeFor(transport);
    const done = store.init();
    await vi.advanceTimersByTimeAsync(800);
    let s = store.getState();
    expect(s.comparison.data?.reference_id).toBeNull();
    expect(s.elapsed.status).toBe("ready");
    expect(s.elapsed.data?.reference_id).toBe("synthetic-reference-v1");
    expect(s.reference.status).toBe("loading");
    expect(paths().filter((p) => p.includes("axis=elapsed"))).toHaveLength(1);

    await vi.advanceTimersByTimeAsync(30_000);
    await done;
    s = store.getState();
    expect(s.comparison.data?.reference_id).toBe("synthetic-reference-v1");
    expect(s.elapsed.status).toBe("ready");
    expect(s.reference.status).toBe("ready");
    expect(s.distance.status).toBe("ready");
    // Loaded once without the reference association, once after it appeared.
    expect(paths().filter((p) => p.includes("axis=elapsed"))).toHaveLength(2);
  });

  it("M7: elapsed without a reference is accepted when the summary has one", async () => {
    const inner = fixtureTransport(fixture);
    const transport: Transport = async (req) => {
      const res = await inner(req);
      if (req.path.includes("axis=elapsed")) {
        const body = res.body as { data: Record<string, unknown> };
        return { status: 200, body: { ...body, data: { ...body.data, reference_id: null } } };
      }
      return res;
    };
    const store = storeFor(transport);
    await store.init();
    expect(store.getState().elapsed.status).toBe("ready");
    expect(store.getState().elapsed.data?.reference_id).toBeNull();
  });

  function progressiveElapsedTransport(onRegisteredElapsed?: () => ReturnType<Transport> | undefined): Transport {
    let polls = 0;
    const inner = fixtureTransport(fixture, { asJobs: true });
    return async (req) => {
      const response = await inner(req);
      const body = response.body as { data: Record<string, unknown> };
      if (req.method === "GET" && req.path.startsWith("jobs/") && ++polls <= 2) {
        return {
          ...response,
          body: { ...body, data: {
            ...body.data,
            stage: polls === 1 ? "calibrating" : "registering",
            availability: { elapsed: "ready", reference: polls === 1 ? "pending" : "ready", distance: "pending" },
          } },
        };
      }
      if ((req.path === SUMMARY_PATH && polls < 2) || (req.path.includes("axis=elapsed") && polls < 3)) {
        return { ...response, body: { ...body, data: { ...body.data, reference_id: null } } };
      }
      if (req.path.includes("axis=elapsed")) return onRegisteredElapsed?.() ?? response;
      return response;
    };
  }

  it("replaces progressive elapsed telemetry after the registration is published", async () => {
    const store = storeFor(progressiveElapsedTransport());
    const done = store.init();
    await vi.advanceTimersByTimeAsync(1600);
    expect(store.getState().reference.status).toBe("ready");
    expect(store.getState().elapsed.data?.reference_id).toBeNull();
    await vi.advanceTimersByTimeAsync(30_000);
    await done;
    expect(store.getState().elapsed.data?.reference_id).toBe("synthetic-reference-v1");
  });

  it("waits for alignment metadata before exposing progressive distance telemetry", async () => {
    const inner = fixtureTransport(fixture, { asJobs: true });
    let polls = 0;
    let releaseAlignment: () => void = () => {};
    const held = new Promise<void>((resolve) => { releaseAlignment = resolve; });
    const { transport, paths } = spy(async (req) => {
      const response = await inner(req);
      const body = response.body as { data: Record<string, unknown> };
      if (req.method === "GET" && req.path.startsWith("jobs/") && ++polls <= 2) {
        return { ...response, body: { ...body, data: {
          ...body.data,
          availability: {
            timing: "ready", reference: "ready", elapsed: "ready",
            distance: polls === 1 ? "pending" : "ready", observations: "pending",
          },
        } } };
      }
      if (req.path === SUMMARY_PATH) {
        if (polls < 2) {
          return { ...response, body: { ...body, data: {
            ...body.data,
            reference_id: polls ? body.data.reference_id : null,
            alignment: { A: "unavailable", B: "unavailable" },
            availability: {
              timing: "ready", reference: polls ? "ready" : "pending",
              elapsed: polls ? "ready" : "pending", distance: "pending", observations: "pending",
            },
          } } };
        }
        await held;
        return { ...response, body: { ...body, data: {
          ...body.data, alignment: { A: "approximate", B: "speed_scaled" },
        } } };
      }
      if (req.path.includes("axis=elapsed") && polls < 2) {
        return { ...response, body: { ...body, data: { ...body.data, reference_id: null } } };
      }
      return response;
    });
    const store = storeFor(transport);
    const done = store.init();
    await vi.advanceTimersByTimeAsync(1600);
    const beforeAlignment = store.getState();
    const distanceRequestsBeforeAlignment = paths().filter((p) => p.includes("axis=distance")).length;
    releaseAlignment();
    await flush();
    const afterAlignment = store.getState();
    await vi.advanceTimersByTimeAsync(30_000);
    await done;

    expect(beforeAlignment.job?.availability.distance).toBe("ready");
    expect(beforeAlignment.reference.status).toBe("ready");
    expect(beforeAlignment.distance.data).toBeNull();
    expect(distanceRequestsBeforeAlignment).toBe(0);
    expect(beforeAlignment.elapsed.status).toBe("ready");
    expect(beforeAlignment.elapsed.data?.reference_id).toBeNull();
    expect(afterAlignment.job?.state).toBe("running");
    expect(afterAlignment.distance.status).toBe("ready");
    expect(alignmentNote(afterAlignment.comparison.data?.alignment)).toBe("Approximate alignment");
    expect(afterAlignment.elapsed.data?.reference_id).toBe("synthetic-reference-v1");
    expect(paths().filter((p) => p.includes("axis=distance"))).toHaveLength(1);
  });

  it("ignores an older preview that arrives after the final summary", async () => {
    const inner = fixtureTransport(fixture, { asJobs: true });
    let resolvePreview: () => void = () => {};
    const held = new Promise<void>((resolve) => { resolvePreview = resolve; });
    let heldPreview = false;
    const transport: Transport = async (req) => {
      const reply = await inner(req);
      if (req.path !== SUMMARY_PATH || heldPreview) return reply;
      heldPreview = true;
      const body = reply.body as { data: Record<string, unknown> };
      await held;
      return { ...reply, body: { ...body, data: {
        ...body.data, reference_id: null,
        availability: { timing: "ready", elapsed: "ready", reference: "pending" },
      } } };
    };
    const store = storeFor(transport);
    const done = store.init();
    await vi.advanceTimersByTimeAsync(30_000);
    expect(heldPreview).toBe(true);
    expect(store.getState().comparison.data?.reference_id).toBe("synthetic-reference-v1");
    resolvePreview();
    await done;
    expect(store.getState().comparison.data?.reference_id).toBe("synthetic-reference-v1");
  });

  it("resubmits the comparison when a failed part needs its package rebuilt", async () => {
    const inner = fixtureTransport(fixture);
    let needsRepair = true;
    let posts = 0;
    const transport: Transport = async (req) => {
      if (req.method === "POST" && req.path.endsWith("/comparison")) {
        posts += 1;
        if (posts > 1) needsRepair = false;
      }
      if (needsRepair && req.path.includes("/zones/1")) {
        return failure(503, "package_incomplete", "This comparison part needs to be processed again.", true);
      }
      return inner(req);
    };
    const store = storeFor(transport);
    await store.init();
    await store.selectZone(1);
    expect(store.getState().zone.error?.code).toBe("package_incomplete");
    await store.retry("zone");
    expect(posts).toBe(2);
    expect(store.getState().zoneId).toBe(1);
    expect(store.getState().zone.status).toBe("ready");
  });

  it("keeps progressive elapsed telemetry readable through an enrichment failure and retry", async () => {
    let enrichmentRequests = 0;
    const { transport, paths } = spy(progressiveElapsedTransport(() => {
      enrichmentRequests += 1;
      if (enrichmentRequests === 1) {
        return Promise.resolve(failure(503, "processing_failed", "Registered replay could not be loaded.", true));
      }
      return undefined;
    }));
    const store = storeFor(transport);
    const done = store.init();
    await vi.advanceTimersByTimeAsync(1600);
    const baseElapsed = store.getState().elapsed.data;
    expect(baseElapsed?.reference_id).toBeNull();

    const seenElapsed = [baseElapsed];
    const unsubscribe = store.subscribe(() => seenElapsed.push(store.getState().elapsed.data));
    await vi.advanceTimersByTimeAsync(30_000);
    await done;
    expect(enrichmentRequests).toBe(1);
    expect(store.getState().elapsed).toMatchObject({
      status: "error",
      error: { code: "processing_failed", retryable: true },
      message: null,
    });
    expect(store.getState().elapsed.data).toBe(baseElapsed);

    const before = paths().length;
    await store.retry("elapsed");
    unsubscribe();
    expect(enrichmentRequests).toBe(2);
    expect(paths().slice(before)).toEqual(["GET comparisons/synthetic-comparison-v1/series?axis=elapsed"]);
    expect(seenElapsed).not.toContain(null);
    expect(store.getState().elapsed).toMatchObject({
      status: "ready",
      data: { reference_id: "synthetic-reference-v1" },
      error: null,
    });
  });

  it("M7: a different non-null reference is still a mismatch once the summary names one", async () => {
    const inner = fixtureTransport(fixture);
    const transport: Transport = async (req) => {
      const res = await inner(req);
      if (req.path.includes("axis=elapsed")) {
        const body = res.body as { data: Record<string, unknown> };
        return {
          status: 200,
          body: { ...body, data: { ...body.data, reference_id: "other-reference" } },
        };
      }
      return res;
    };
    const store = storeFor(transport);
    await store.init();
    expect(store.getState().elapsed.status).toBe("error");
    expect(store.getState().elapsed.data).toBeNull();
  });

  it("M3: selectZone before the summary exists is recorded and loaded once the summary arrives", async () => {
    let release: (() => void) | undefined;
    const held = new Promise<void>((resolve) => {
      release = resolve;
    });
    const inner = fixtureTransport(fixture);
    const { transport, paths } = spy(async (req) => {
      if (req.method === "POST" && req.path.endsWith("/comparison")) await held;
      return inner(req);
    });
    const store = storeFor(transport);
    const done = store.init();
    await flush();
    expect(store.getState().comparison.status).toBe("loading");
    await store.selectZone(1);
    expect(store.getState().zoneId).toBe(1);
    expect(store.getState().zone.status).toBe("loading");
    expect(paths().some((p) => p.includes("/zones/"))).toBe(false);
    release?.();
    await done;
    const s = store.getState();
    expect(s.zoneId).toBe(1);
    expect(s.zone.status).toBe("ready");
    expect(s.zone.data?.zone_id).toBe(1);
    expect(paths().filter((p) => p.includes("/zones/1"))).toHaveLength(1);
    // A selection change still clears it.
    await store.selectOfficial("B");
    expect(store.getState().zoneId).toBeNull();
  });

  it("M2: 409 comparison_pending on the preview summary is retried quietly", async () => {
    let tries = 0;
    const { transport } = spy(fixtureTransport(fixture, { asJobs: true }), (req) => {
      if (req.method === "GET" && req.path === SUMMARY_PATH) {
        tries += 1;
        if (tries <= 2) {
          return Promise.resolve(failure(409, "comparison_pending", "Not written yet.", true));
        }
      }
      return undefined;
    });
    const store = storeFor(transport);
    const done = store.init();
    await vi.advanceTimersByTimeAsync(30_000);
    await done;
    const s = store.getState();
    expect(s.connection).toBe("connected");
    expect(s.comparison.status).toBe("limited");
    expect(s.reference.status).toBe("ready");
  });

  it("M2: 403 real_data_disabled on the preview summary sets connection disabled", async () => {
    const { transport } = spy(fixtureTransport(fixture, { asJobs: true }), (req) =>
      req.method === "GET" && req.path === SUMMARY_PATH
        ? Promise.resolve(failure(403, "real_data_disabled", "Real data access is disabled."))
        : undefined,
    );
    const store = storeFor(transport);
    const done = store.init();
    await flush();
    expect(store.getState().connection).toBe("disabled");
    await vi.advanceTimersByTimeAsync(30_000);
    await done;
  });

  it("M5: setInspection with an identical range does not notify", async () => {
    const { store } = fixtureStore();
    await store.init();
    const listener = vi.fn();
    store.subscribe(listener);
    store.setInspection([10, 20]);
    expect(listener).toHaveBeenCalledTimes(1);
    store.setInspection([10, 20]);
    expect(listener).toHaveBeenCalledTimes(1);
    store.setInspection([10, 21]);
    expect(listener).toHaveBeenCalledTimes(2);
    store.setInspection(null);
    store.setInspection(null);
    expect(listener).toHaveBeenCalledTimes(3);
  });
});

describe("store: details before lap telemetry", () => {
  const sessionPath = `sessions/${SESSION}`;
  const final = fixture.responses[`/${sessionPath}`] as { revision: string; data: SessionDetails };
  const preview = {
    schema_version: 1,
    revision: "preview-v1",
    data: {
      ...final.data,
      session: {
        ...final.data.session,
        availability: "limited",
        reasons: [{ code: "telemetry_pending", message: "Lap telemetry is still being checked." }],
      },
      laps: final.data.laps.map((l) => ({ ...l, telemetry: "unknown" })),
    },
  };
  const job = (state: Job["state"], extra: Partial<Job> = {}): Job => ({
    job_id: "session-job",
    kind: "session",
    session_id: SESSION,
    comparison_id: null,
    state,
    stage: state === "succeeded" ? "complete" : "acquiring",
    message: "m",
    result_url: null,
    availability: {},
    error: null,
    retry_after_ms: 500,
    ...extra,
  });
  const url = `/api/trackside/v1/${sessionPath}`;

  /** A cold session: its job previews on the second poll and ends as `end` on poll `last`. */
  function cold(end: Job, last = 6) {
    let polls = 0;
    let finished = false;
    const s = spy(fixtureTransport(fixture), (req) => {
      if (req.method === "GET" && req.path === sessionPath) {
        if (finished && end.state === "succeeded") return undefined;
        if (polls >= 2 && !finished) return Promise.resolve({ status: 200, body: preview });
        return Promise.resolve(failure(409, "session_pending", "Prepare this session to see its laps.", true));
      }
      if (req.method === "POST" && req.path === `${sessionPath}/prepare`) {
        return Promise.resolve({ status: 202, body: { schema_version: 1, revision: "r", data: job("queued") } });
      }
      if (req.method === "GET" && req.path === "jobs/session-job") {
        polls += 1;
        if (polls >= last) finished = true;
        const data = finished ? end : job("running", polls >= 2 ? { result_url: url } : {});
        return Promise.resolve({ status: 200, body: { schema_version: 1, revision: "r", data } });
      }
      return undefined;
    });
    return { ...s, polls: () => polls };
  }

  it("shows the details while lap telemetry is read, then the final details", async () => {
    const { transport, paths } = cold(job("succeeded", { result_url: url, retry_after_ms: null }));
    const store = storeFor(transport);
    const done = store.init();
    await vi.advanceTimersByTimeAsync(1200);
    let s = store.getState();
    expect(s.session.status).toBe("limited");
    expect(s.session.data?.session.reasons.map((r) => r.code)).toEqual(["telemetry_pending"]);
    expect(s.session.data?.laps.every((l) => l.telemetry === "unknown")).toBe(true);
    // The comparison is already requested: it waits for the same load on the backend.
    expect(paths("POST").some((p) => p.includes("/comparison"))).toBe(true);
    await vi.advanceTimersByTimeAsync(10_000);
    await done;
    s = store.getState();
    expect(s.session.status).toBe("ready");
    expect(s.session.data?.session.reasons).toEqual([]);
    expect(s.session.data?.laps.some((l) => l.telemetry === "available")).toBe(true);
    expect(s.revision).not.toBe("preview-v1");
    expect(paths("POST").filter((p) => p === `POST ${sessionPath}/prepare`)).toHaveLength(1);
  });

  it("says the session failed when its load fails after the details were shown", async () => {
    const error = { code: "provider_unavailable", message: "Historical timing is temporarily unavailable.", retryable: true, details: null };
    const { transport } = cold(job("failed", { error, retry_after_ms: null }));
    const store = storeFor(transport);
    void store.init();
    await vi.advanceTimersByTimeAsync(1200);
    expect(store.getState().session.status).toBe("limited");
    await vi.advanceTimersByTimeAsync(10_000);
    const s = store.getState();
    expect(s.session.status).toBe("error");
    expect(s.session.error?.code).toBe("provider_unavailable");
  });

  it("stops following a session's load once another session is chosen", async () => {
    const other = "2026_Other_Grand_Prix";
    const base = cold(job("succeeded", { result_url: url, retry_after_ms: null }), 1000);
    const transport: Transport = async (req) => {
      if (req.path === "catalog") {
        return { status: 200, body: catalogueWith([{ session_id: SESSION }, { session_id: other, availability: "unavailable" }]) };
      }
      return base.transport(req);
    };
    const store = storeFor(transport);
    void store.init();
    await vi.advanceTimersByTimeAsync(1200);
    expect(store.getState().session.status).toBe("limited");
    void store.selectSession(other);
    await flush();
    const polled = base.polls();
    await vi.advanceTimersByTimeAsync(10_000);
    expect(base.polls()).toBe(polled);
    expect(store.getState().sessionId).toBe(other);
  });

  /** Another viewer's load is already running: the first details request gets the early
   * details, and the load ends as `end` on poll `last`. */
  function joined(end: Job, last = 4) {
    let polls = 0;
    let finished = false;
    const s = spy(fixtureTransport(fixture), (req) => {
      if (req.method === "GET" && req.path === sessionPath) {
        if (finished && end.state === "succeeded") return undefined;
        if (finished) {
          return Promise.resolve(failure(409, "session_pending", "Prepare this session to see its laps.", true));
        }
        return Promise.resolve({ status: 200, body: preview });
      }
      if (req.method === "POST" && req.path === `${sessionPath}/prepare`) {
        return Promise.resolve({ status: 202, body: { schema_version: 1, revision: "r", data: job("running", { result_url: url }) } });
      }
      if (req.method === "GET" && req.path === "jobs/session-job") {
        polls += 1;
        if (polls >= last) finished = true;
        const data = finished ? end : job("running", { result_url: url });
        return Promise.resolve({ status: 200, body: { schema_version: 1, revision: "r", data } });
      }
      return undefined;
    });
    return { ...s, polls: () => polls };
  }

  it("follows another viewer's load to its final details when the details came early", async () => {
    // Codex release review: details from the first request are provisional; without a load
    // to follow, they stayed on screen with telemetry pending for good.
    const { transport, paths } = joined(job("succeeded", { result_url: url, retry_after_ms: null }));
    const store = storeFor(transport);
    const done = store.init();
    await flush();
    await vi.advanceTimersByTimeAsync(50);
    expect(store.getState().session.data?.session.reasons.map((r) => r.code)).toEqual(["telemetry_pending"]);
    await vi.advanceTimersByTimeAsync(10_000);
    await done;
    const s = store.getState();
    expect(s.session.status).toBe("ready");
    expect(s.session.data?.session.reasons).toEqual([]);
    expect(paths("POST").filter((p) => p === `POST ${sessionPath}/prepare`)).toHaveLength(1);
  });

  it("says the session failed when the joined load fails", async () => {
    const error = { code: "provider_unavailable", message: "Historical timing is temporarily unavailable.", retryable: true, details: null };
    const { transport } = joined(job("failed", { error, retry_after_ms: null }));
    const store = storeFor(transport);
    void store.init();
    await vi.advanceTimersByTimeAsync(10_000);
    const s = store.getState();
    expect(s.session.status).toBe("error");
    expect(s.session.error?.code).toBe("provider_unavailable");
  });

  it("keeps the load wanted, under the newest selection, while the battle changes", async () => {
    const { transport, calls } = cold(job("succeeded", { result_url: url, retry_after_ms: null }), 12);
    const store = storeFor(transport);
    void store.init();
    await vi.advanceTimersByTimeAsync(1200);
    void store.selectOfficial("B");
    await vi.advanceTimersByTimeAsync(1500);
    const latest = calls.filter((c) => c.path === "jobs/session-job").at(-1)!;
    const generations = calls.map((c) => generationOf(c.signal)).filter((g) => g !== undefined) as number[];
    expect(generationOf(latest.signal)).toBe(Math.max(...generations));
    await vi.advanceTimersByTimeAsync(10_000);
    expect(store.getState().session.data?.session.reasons).toEqual([]);
  });
});
