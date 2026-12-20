import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { bindGeneration } from "./intent";
import {
  createClient,
  defaultTransport,
  httpTransport,
  pollJob,
  selectionQuery,
  TracksideError,
} from "./client";
import type { Transport } from "./client";
import type { Envelope, FixtureFile, Job } from "./contract";
import { fixtureTransport } from "./fixtureTransport";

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

function job(overrides: Partial<Job> = {}): Job {
  return {
    job_id: "job-1",
    kind: "comparison",
    session_id: SESSION,
    comparison_id: "synthetic-comparison-v1",
    state: "running",
    stage: "calibrating",
    message: "Preparing the circuit reference.",
    result_url: null,
    availability: { timing: "ready", reference: "pending" },
    error: null,
    retry_after_ms: 750,
    ...overrides,
  };
}

function jobEnvelope(data: Job): Envelope<Job> {
  return { schema_version: 1, revision: "r1", data };
}

type Call = { method: string; path: string; body?: unknown; signal?: AbortSignal };

function scripted(responses: Array<{ status: number; body: unknown }>) {
  const calls: Call[] = [];
  const transport: Transport = async (req) => {
    calls.push(req);
    const next = responses.shift();
    if (!next) throw new Error("scripted transport exhausted");
    return next;
  };
  return { transport, calls };
}

describe("client", () => {
  it("parses envelopes", async () => {
    const client = createClient(fixtureTransport(fixture));
    const catalogue = await client.catalogue();
    expect(catalogue.schema_version).toBe(1);
    expect(catalogue.revision).toBe("synthetic-v1");
    expect(catalogue.data.sessions[0].session_id).toBe(SESSION);

    const reference = await client.reference("synthetic-reference-v1");
    expect(reference.data.reference_id).toBe("synthetic-reference-v1");

    const series = await client.series("synthetic-comparison-v1", "distance");
    expect(series.data.axis).toBe("distance");

    const zone = await client.zone("synthetic-comparison-v1", 1);
    expect(zone.data.zone_id).toBe(1);

    const comparison = await client.comparison(SESSION, { mode: "official", battle: "A" });
    expect(comparison.data.comparison_id).toBe("synthetic-comparison-v1");
  });

  it("maps error envelope to TracksideError (status, code, retryable)", async () => {
    const { transport } = scripted([{ status: 503, body: fixture.error }]);
    const error = await createClient(transport)
      .catalogue()
      .then(
        () => null,
        (e: unknown) => e,
      );
    expect(error).toBeInstanceOf(TracksideError);
    const failure = error as TracksideError;
    expect(failure.status).toBe(503);
    expect(failure.code).toBe("provider_unavailable");
    expect(failure.retryable).toBe(true);
    expect(failure.message).toBe("Synthetic temporary provider failure.");
  });

  it("maps an unparseable body to a TracksideError and wraps network failures", async () => {
    const html = scripted([{ status: 502, body: null }]);
    const bad = (await createClient(html.transport)
      .catalogue()
      .catch((e: unknown) => e)) as TracksideError;
    expect(bad).toBeInstanceOf(TracksideError);
    expect(bad.status).toBe(502);
    expect(bad.code).toBe("invalid_response");

    const offline: Transport = async () => {
      throw new TypeError("fetch failed");
    };
    const network = (await createClient(offline)
      .catalogue()
      .catch((e: unknown) => e)) as TracksideError;
    expect(network).toBeInstanceOf(TracksideError);
    expect(network.status).toBe(0);
    expect(network.code).toBe("network_error");
    expect(network.retryable).toBe(true);
  });

  it("rejects an unsupported schema version", async () => {
    const { transport } = scripted([
      { status: 200, body: { schema_version: 2, revision: "x", data: {} } },
    ]);
    const error = (await createClient(transport)
      .catalogue()
      .catch((e: unknown) => e)) as TracksideError;
    expect(error).toBeInstanceOf(TracksideError);
    expect(error.code).toBe("invalid_response");
  });

  it("POST comparison 202 returns job outcome", async () => {
    const client = createClient(fixtureTransport(fixture, { asJobs: true }));
    const outcome = await client.submitComparison(SESSION, { mode: "official", battle: "A" });
    expect(outcome.kind).toBe("job");
    if (outcome.kind !== "job") throw new Error("expected a job");
    expect(outcome.job.comparison_id).toBe("synthetic-comparison-v1");
    expect(outcome.job.session_id).toBe(SESSION);
    expect(outcome.job.state).toBe("running");

    const direct = createClient(fixtureTransport(fixture));
    const ready = await direct.submitComparison(SESSION, { mode: "official", battle: "A" });
    expect(ready.kind).toBe("ready");
    if (ready.kind !== "ready") throw new Error("expected a ready envelope");
    expect(ready.envelope.data.comparison_id).toBe("synthetic-comparison-v1");
  });

  it("sends the selection body and the right verbs", async () => {
    const { transport, calls } = scripted([
      { status: 200, body: fixture.responses["/catalog"] },
      { status: 202, body: jobEnvelope(job()) },
      { status: 202, body: jobEnvelope(job()) },
      { status: 200, body: jobEnvelope(job({ state: "cancelled" })) },
    ]);
    const client = createClient(transport);
    await client.refreshCatalogue();
    await client.submitComparison(SESSION, { mode: "free", lap_a: LAP_A, lap_b: LAP_B });
    await client.prepareSession(SESSION);
    await client.cancelJob("job-1");
    expect(calls.map((c) => [c.method, c.path])).toEqual([
      ["POST", "catalog/refresh"],
      ["POST", `sessions/${SESSION}/comparison`],
      ["POST", `sessions/${SESSION}/prepare`],
      ["DELETE", "jobs/job-1"],
    ]);
    expect(calls[1].body).toEqual({ mode: "free", lap_a: LAP_A, lap_b: LAP_B });
  });

  it("forwards the signal and rejects with a plain AbortError, not a TracksideError", async () => {
    const controller = new AbortController();
    controller.abort();
    const client = createClient(fixtureTransport(fixture, { latencyMs: 5 }));
    const error = await client.catalogue(controller.signal).catch((e: unknown) => e);
    expect(error).not.toBeInstanceOf(TracksideError);
    expect((error as Error).name).toBe("AbortError");

    const seen: Array<AbortSignal | undefined> = [];
    const probe: Transport = async (req) => {
      seen.push(req.signal);
      return { status: 200, body: fixture.responses["/catalog"] };
    };
    const live = new AbortController();
    await createClient(probe).catalogue(live.signal);
    expect(seen[0]).toBe(live.signal);
  });

  it("selectionQuery encodes lap ids", () => {
    expect(selectionQuery({ mode: "official", battle: "A" })).toBe("mode=official&battle=A");
    expect(selectionQuery({ mode: "free", lap_a: "s:91:8", lap_b: "s:92:9" })).toBe(
      "mode=free&lap_a=s%3A91%3A8&lap_b=s%3A92%3A9",
    );
    expect(selectionQuery({ mode: "free", lap_a: "a b&c=d", lap_b: "é/1" })).toBe(
      "mode=free&lap_a=a%20b%26c%3Dd&lap_b=%C3%A9%2F1",
    );
  });
});

describe("pollJob", () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  function pollHarness(states: Job[]) {
    const responses = states.map((data) => ({ status: 200, body: jobEnvelope(data) }));
    const { transport, calls } = scripted(responses);
    const stamps: number[] = [];
    const wrapped: Transport = async (req) => {
      stamps.push(Date.now());
      return transport(req);
    };
    return { client: createClient(wrapped), calls, stamps };
  }

  it("waits retry_after_ms (clamped 400..4000) and resolves on succeeded|failed|cancelled", async () => {
    for (const terminal of ["succeeded", "failed", "cancelled"] as const) {
      const { client, calls, stamps } = pollHarness([
        job({ retry_after_ms: 10 }),
        job({ retry_after_ms: 99999 }),
        job({ retry_after_ms: null }),
        job({ retry_after_ms: 1200 }),
        job({ state: terminal, stage: "complete", retry_after_ms: null }),
      ]);
      const progress: Job[] = [];
      const controller = new AbortController();
      const start = Date.now();
      const promise = pollJob(client, job({ retry_after_ms: 10 }), {
        signal: controller.signal,
        onProgress: (j) => progress.push(j),
      });
      await vi.advanceTimersByTimeAsync(400 + 400 + 4000 + 750 + 1200 + 5);
      const final = await promise;
      expect(final.state).toBe(terminal);
      expect(calls).toHaveLength(5);
      expect(calls.every((c) => c.method === "GET" && c.path === "jobs/job-1")).toBe(true);
      expect(progress).toHaveLength(5);
      // First wait honours the job passed in (10 ms, clamped up to 400), then each polled job's own hint.
      expect(stamps.map((t) => t - start)).toEqual([400, 800, 4800, 5550, 6750]);
    }
  });

  it("returns immediately when the job is already terminal", async () => {
    const { client, calls } = pollHarness([]);
    const onProgress = vi.fn();
    const done = job({ state: "succeeded", stage: "complete", retry_after_ms: null });
    const final = await pollJob(client, done, {
      signal: new AbortController().signal,
      onProgress,
    });
    expect(final).toBe(done);
    expect(calls).toHaveLength(0);
    expect(onProgress).not.toHaveBeenCalled();
  });

  it("keeps polling while cancelling", async () => {
    const { client, calls } = pollHarness([
      job({ state: "cancelling" }),
      job({ state: "cancelled", stage: "complete", retry_after_ms: null }),
    ]);
    const promise = pollJob(client, job(), {
      signal: new AbortController().signal,
      onProgress: () => {},
    });
    await vi.advanceTimersByTimeAsync(2000);
    expect((await promise).state).toBe("cancelled");
    expect(calls).toHaveLength(2);
  });

  it("aborting pollJob stops polling and never sends DELETE", async () => {
    const { client, calls } = pollHarness([job(), job(), job(), job()]);
    const controller = new AbortController();
    const onProgress = vi.fn();
    const promise = pollJob(client, job(), { signal: controller.signal, onProgress });
    const outcome = promise.then(
      () => null,
      (e: unknown) => e,
    );
    await vi.advanceTimersByTimeAsync(800); // one poll completes
    expect(calls).toHaveLength(1);
    controller.abort();
    await vi.advanceTimersByTimeAsync(20_000);
    const error = await outcome;
    expect((error as Error).name).toBe("AbortError");
    expect(error).not.toBeInstanceOf(TracksideError);
    expect(calls).toHaveLength(1);
    expect(calls.some((c) => c.method === "DELETE")).toBe(false);
  });

  it("rejects at once when the signal is already aborted", async () => {
    const { client, calls } = pollHarness([job()]);
    const controller = new AbortController();
    controller.abort();
    const error = await pollJob(client, job(), {
      signal: controller.signal,
      onProgress: () => {},
    }).catch((e: unknown) => e);
    expect((error as Error).name).toBe("AbortError");
    expect(calls).toHaveLength(0);
  });
});

describe("fixtureTransport", () => {
  it("serves every fixture key and 404 path_not_found otherwise", async () => {
    const transport = fixtureTransport(fixture);
    const keys = Object.keys(fixture.responses);
    expect(keys.length).toBeGreaterThan(10);
    for (const key of keys) {
      const res = await transport({ method: "GET", path: key.replace(/^\//, "") });
      expect(res.status, key).toBe(200);
      expect(res.body, key).toEqual(fixture.responses[key]);
    }
    for (const missing of [
      "sessions/nope",
      "references/missing",
      "comparisons/synthetic-comparison-v1/series?axis=sideways",
      "nonsense",
    ]) {
      const res = await transport({ method: "GET", path: missing });
      expect(res.status, missing).toBe(404);
      expect(res.body).toMatchObject({
        schema_version: 1,
        error: { code: "path_not_found", retryable: false },
      });
    }
  });

  it("matches encoded lap ids and any query order", async () => {
    const transport = fixtureTransport(fixture);
    const encoded = `sessions/${SESSION}/comparison?${selectionQuery({
      mode: "free",
      lap_a: LAP_A,
      lap_b: LAP_B,
    })}`;
    const res = await transport({ method: "GET", path: encoded });
    expect(res.status).toBe(200);
    const reordered = await transport({
      method: "GET",
      path: `sessions/${SESSION}/comparison?battle=A&mode=official`,
    });
    expect(reordered.status).toBe(200);
  });

  it("POST prepare returns the session envelope; POST comparison as 200 when not jobs", async () => {
    const transport = fixtureTransport(fixture);
    const prepare = await transport({ method: "POST", path: `sessions/${SESSION}/prepare` });
    expect(prepare.status).toBe(200);
    expect(prepare.body).toEqual(fixture.responses[`/sessions/${SESSION}`]);
    const comparison = await transport({
      method: "POST",
      path: `sessions/${SESSION}/comparison`,
      body: { mode: "free", lap_a: LAP_B, lap_b: LAP_A },
    });
    expect(comparison.status).toBe(200);
    expect((comparison.body as Envelope<{ comparison_id: string }>).data.comparison_id).toBe(
      "synthetic-swapped-v1",
    );
    const unknown = await transport({
      method: "POST",
      path: `sessions/${SESSION}/comparison`,
      body: { mode: "free", lap_a: "no-such-lap", lap_b: LAP_B },
    });
    expect(unknown.status).toBe(404);
    // Battle C is a provider-classification battle in the fixture and is served like any other.
    const fallback = await transport({
      method: "POST",
      path: `sessions/${SESSION}/comparison`,
      body: { mode: "official", battle: "C" },
    });
    expect(fallback.status).toBe(200);
  });

  it("asJobs advances availability on each poll until succeeded with a result_url", async () => {
    const transport = fixtureTransport(fixture, { asJobs: true });
    const post = await transport({
      method: "POST",
      path: `sessions/${SESSION}/comparison`,
      body: { mode: "official", battle: "A" },
    });
    expect(post.status).toBe(202);
    const first = (post.body as Envelope<Job>).data;
    expect(first.comparison_id).toBe("synthetic-comparison-v1");
    expect(first.state).toBe("running");
    expect(first.result_url).toBeNull();

    const seen: Job[] = [];
    for (let i = 0; i < 8; i += 1) {
      const res = await transport({ method: "GET", path: `jobs/${first.job_id}` });
      expect(res.status).toBe(200);
      seen.push((res.body as Envelope<Job>).data);
    }
    const readyCount = (j: Job) =>
      Object.values(j.availability ?? {}).filter((v) => v === "ready").length;
    const counts = seen.map(readyCount);
    expect(counts).toEqual([...counts].sort((a, b) => a - b));
    expect(counts[0]).toBeGreaterThanOrEqual(readyCount(first));
    const done = seen.find((j) => j.state === "succeeded");
    expect(done).toBeDefined();
    expect(done?.stage).toBe("complete");
    expect(done?.result_url).toContain(`/sessions/${SESSION}/comparison?`);
    expect(seen.at(-1)?.state).toBe("succeeded");
    const finalAvailability = fixture.responses[
      `/sessions/${SESSION}/comparison?mode=official&battle=A`
    ] as Envelope<{ availability: Record<string, string> }>;
    expect(seen.at(-1)?.availability).toEqual(finalAvailability.data.availability);
    expect(seen.slice(0, -1).some((j) => j.state === "running")).toBe(true);
  });

  it("without a submitted job serves the static fixture job", async () => {
    const res = await fixtureTransport(fixture)({
      method: "GET",
      path: "jobs/synthetic-comparison-v1",
    });
    expect(res.status).toBe(200);
    expect(res.body).toEqual(fixture.responses["/jobs/synthetic-comparison-v1"]);
  });

  it("failOnce returns the fixture error with 503 first, then succeeds", async () => {
    const transport = fixtureTransport(fixture, { failOnce: ["catalog"] });
    const first = await transport({ method: "GET", path: "catalog" });
    expect(first.status).toBe(503);
    expect(first.body).toEqual(fixture.error);
    const second = await transport({ method: "GET", path: "catalog" });
    expect(second.status).toBe(200);
    expect(second.body).toEqual(fixture.responses["/catalog"]);
  });

  it("latency respects the abort signal", async () => {
    vi.useFakeTimers();
    try {
      const transport = fixtureTransport(fixture, { latencyMs: 500 });
      const controller = new AbortController();
      const pending = transport({ method: "GET", path: "catalog", signal: controller.signal }).catch(
        (e: unknown) => e as Error,
      );
      await vi.advanceTimersByTimeAsync(100);
      controller.abort();
      const error = await pending;
      expect((error as Error).name).toBe("AbortError");

      const ok = transport({ method: "GET", path: "catalog" });
      await vi.advanceTimersByTimeAsync(500);
      expect((await ok).status).toBe(200);
    } finally {
      vi.useRealTimers();
    }
  });
});

describe("httpTransport", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("calls fetch under /api/trackside/v1/ with no-store, the method, JSON body and signal", async () => {
    const fetchMock = vi.fn(async () => new Response(JSON.stringify({ ok: true }), { status: 202 }));
    vi.stubGlobal("fetch", fetchMock);
    const controller = new AbortController();
    const res = await httpTransport({
      method: "POST",
      path: `sessions/${SESSION}/comparison`,
      body: { mode: "official", battle: "A" },
      signal: controller.signal,
    });
    expect(res).toEqual({ status: 202, body: { ok: true } });
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe(`/api/trackside/v1/sessions/${SESSION}/comparison`);
    expect(init.method).toBe("POST");
    expect(init.cache).toBe("no-store");
    expect(init.body).toBe(JSON.stringify({ mode: "official", battle: "A" }));
    expect(init.signal).toBe(controller.signal);
    expect(new Headers(init.headers).get("content-type")).toBe("application/json");
  });

  it("states the tab and generation of the selection whose signal the request carries", async () => {
    const fetchMock = vi.fn(async () => Response.json({ ok: true }));
    vi.stubGlobal("fetch", fetchMock);
    const controller = new AbortController();
    bindGeneration(controller.signal, 41);
    await httpTransport({ method: "GET", path: "catalog", signal: controller.signal });
    await httpTransport({ method: "GET", path: "catalog" });
    const bound = new Headers((fetchMock.mock.calls[0] as unknown as [string, RequestInit])[1].headers);
    expect(bound.get("x-apex-generation")).toBe("41");
    expect(bound.get("x-apex-tab")).toMatch(/^[A-Za-z0-9-]{16,64}$/);
    const unbound = new Headers((fetchMock.mock.calls[1] as unknown as [string, RequestInit])[1].headers);
    expect(unbound.has("x-apex-generation")).toBe(false);
  });

  it("sends no body for GET and returns a null body for unreadable responses", async () => {
    const fetchMock = vi.fn(async () => new Response("<html>bad gateway</html>", { status: 502 }));
    vi.stubGlobal("fetch", fetchMock);
    const res = await httpTransport({ method: "GET", path: "catalog" });
    expect(res).toEqual({ status: 502, body: null });
    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("/api/trackside/v1/catalog");
    expect(init.body).toBeUndefined();
    expect(init.cache).toBe("no-store");
  });
});

describe("defaultTransport", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.unstubAllEnvs();
  });

  it("is the HTTP transport unless NEXT_PUBLIC_TRACKSIDE_FIXTURE is 1", () => {
    vi.stubEnv("NEXT_PUBLIC_TRACKSIDE_FIXTURE", "");
    expect(defaultTransport()).toBe(httpTransport);
  });

  it("fetches the vendored fixture once at runtime in fixture mode", async () => {
    vi.stubEnv("NEXT_PUBLIC_TRACKSIDE_FIXTURE", "1");
    const fetchMock = vi.fn(async () => Response.json(fixture));
    vi.stubGlobal("fetch", fetchMock);
    const client = createClient(defaultTransport());
    const first = await client.catalogue();
    await client.reference("synthetic-reference-v1");
    expect(first.data.sessions[0].session_id).toBe(SESSION);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect((fetchMock.mock.calls[0] as unknown as [string])[0]).toBe(
      "/trackside/fixtures/workstation.json",
    );
  });
});
