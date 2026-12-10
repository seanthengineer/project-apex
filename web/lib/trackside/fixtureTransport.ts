// A Transport that serves the synthetic contracts/trackside/v1/fixtures/workstation.json as if it
// were the backend: GET responses, POST comparison as 200 or as a progressing 202 job, one-shot
// failures and 404 for anything the fixture does not hold. It never touches the network.

import { abortError, selectionQuery } from "./client";
import type { Transport } from "./client";
import type { Envelope, FailureEnvelope, Job, Selection } from "./contract";

export type FixtureFile = {
  label: string;
  /** Keys are API paths relative to /api/trackside/v1 (a leading slash is allowed), query included. */
  responses: Record<string, unknown>;
  /** A sample retryable failure envelope. */
  error: FailureEnvelope;
};

export type FixtureOptions = {
  /** Artificial delay applied to every request; aborting the signal ends it early. */
  latencyMs?: number;
  /** POST comparison answers 202 with a job that advances on each GET /jobs/{id}. */
  asJobs?: boolean;
  /** Paths whose first request returns the fixture error with HTTP 503. */
  failOnce?: string[];
};

const AVAILABILITY_KEYS = ["timing", "reference", "distance", "elapsed", "observations"] as const;
type AvailabilityKey = (typeof AVAILABILITY_KEYS)[number];

// How many availability parts are final at each step, with the stage and message shown there.
// Step 0 is the shape of the fixture job (timing ready, reference still pending).
const STEPS: ReadonlyArray<{ stage: Job["stage"]; message: string; ready: number }> = [
  { stage: "calibrating", message: "Preparing the circuit reference.", ready: 1 },
  { stage: "registering", message: "Registering both laps on the reference.", ready: 2 },
  { stage: "registering", message: "Distance traces are ready.", ready: 3 },
  { stage: "qualifying", message: "Elapsed traces are ready.", ready: 4 },
];

type Reply = { status: number; body: unknown };

function notFound(): Reply {
  return {
    status: 404,
    body: {
      schema_version: 1,
      error: {
        code: "path_not_found",
        message: "Unknown Trackside endpoint.",
        retryable: false,
        details: null,
      },
    },
  };
}

/** Decode path segments and query values, and order the query, so equivalent URLs compare equal. */
function canonical(raw: string): string {
  const trimmed = raw.replace(/^\/+/, "");
  const cut = trimmed.indexOf("?");
  const pathPart = cut === -1 ? trimmed : trimmed.slice(0, cut);
  const query = cut === -1 ? "" : trimmed.slice(cut + 1);
  const decode = (s: string) => {
    try {
      return decodeURIComponent(s);
    } catch {
      return s;
    }
  };
  const segments = pathPart.split("/").map(decode).join("/");
  const pairs = [...new URLSearchParams(query).entries()]
    .map(([k, v]) => `${k}=${v}`)
    .sort();
  return pairs.length ? `${segments}?${pairs.join("&")}` : segments;
}

function pause(ms: number, signal?: AbortSignal): Promise<void> {
  if (signal?.aborted) return Promise.reject(abortError(signal));
  if (ms <= 0) return Promise.resolve();
  return new Promise((resolve, reject) => {
    const onAbort = () => {
      clearTimeout(timer);
      reject(abortError(signal));
    };
    const timer = setTimeout(() => {
      signal?.removeEventListener("abort", onAbort);
      resolve();
    }, ms);
    signal?.addEventListener("abort", onAbort, { once: true });
  });
}

function isSelection(body: unknown): body is Selection {
  if (typeof body !== "object" || body === null) return false;
  const s = body as Record<string, unknown>;
  if (s.mode === "official") return typeof s.battle === "string";
  return s.mode === "free" && typeof s.lap_a === "string" && typeof s.lap_b === "string";
}

type JobRun = { job: Job; finalAvailability: Job["availability"]; polls: number; query: string };

export function fixtureTransport(f: FixtureFile, o: FixtureOptions = {}): Transport {
  const responses = new Map<string, unknown>(
    Object.entries(f.responses).map(([key, value]) => [canonical(key), value]),
  );
  const pendingFailures = new Set((o.failOnce ?? []).map(canonical));
  const jobs = new Map<string, JobRun>();

  const ok = (body: unknown): Reply => ({ status: 200, body });

  function availabilityAt(final: Job["availability"], ready: number): Job["availability"] {
    const out: Partial<Record<AvailabilityKey, "pending" | "ready" | "unavailable">> = {};
    AVAILABILITY_KEYS.forEach((key, index) => {
      out[key] = index < ready ? (final?.[key] ?? "ready") : "pending";
    });
    return out;
  }

  function startJob(
    comparisonId: string,
    sessionId: string,
    final: Job["availability"],
    query: string,
  ): Reply {
    const template = responses.get("jobs/synthetic-comparison-v1") as Envelope<Job> | undefined;
    const base: Job = template?.data ?? {
      job_id: comparisonId,
      kind: "comparison",
      session_id: sessionId,
      comparison_id: comparisonId,
      state: "running",
      stage: "calibrating",
      message: STEPS[0].message,
      result_url: null,
      availability: {},
      error: null,
      retry_after_ms: 750,
    };
    const job: Job = {
      ...base,
      job_id: comparisonId,
      session_id: sessionId,
      comparison_id: comparisonId,
      state: "running",
      stage: STEPS[0].stage,
      message: STEPS[0].message,
      result_url: null,
      availability: availabilityAt(final, STEPS[0].ready),
      error: null,
    };
    jobs.set(job.job_id, { job, finalAvailability: final, polls: 0, query });
    return {
      status: 202,
      body: { schema_version: 1, revision: template?.revision ?? "fixture", data: job },
    };
  }

  function advanceJob(run: JobRun): Job {
    run.polls += 1;
    const step = STEPS[run.polls];
    const previous = run.job;
    run.job = step
      ? {
          ...previous,
          state: "running",
          stage: step.stage,
          message: step.message,
          availability: availabilityAt(run.finalAvailability, step.ready),
          result_url: null,
        }
      : {
          ...previous,
          state: "succeeded",
          stage: "complete",
          message: "Ready.",
          availability: availabilityAt(run.finalAvailability, AVAILABILITY_KEYS.length),
          result_url: `/api/trackside/v1/sessions/${encodeURIComponent(previous.session_id ?? "")}/comparison?${run.query}`,
          retry_after_ms: null,
        };
    return run.job;
  }

  return async ({ method, path, body, signal }) => {
    await pause(o.latencyMs ?? 0, signal);
    if (signal?.aborted) throw abortError(signal);

    const key = canonical(path);
    const route = key.split("?")[0];
    if (method !== "DELETE" && (pendingFailures.has(key) || pendingFailures.has(route))) {
      pendingFailures.delete(key);
      pendingFailures.delete(route);
      return { status: 503, body: f.error };
    }

    if (method === "GET") {
      const jobMatch = /^jobs\/([^/]+)$/.exec(key);
      const run = jobMatch ? jobs.get(jobMatch[1]) : undefined;
      if (run) {
        return ok({ schema_version: 1, revision: "fixture", data: advanceJob(run) });
      }
      return responses.has(key) ? ok(responses.get(key)) : notFound();
    }

    if (method === "DELETE") {
      const jobMatch = /^jobs\/([^/]+)$/.exec(key);
      const run = jobMatch ? jobs.get(jobMatch[1]) : undefined;
      if (!run) return notFound();
      if (!["succeeded", "failed", "cancelled"].includes(run.job.state)) {
        run.job = { ...run.job, state: "cancelled", message: "Processing cancelled.", retry_after_ms: null };
      }
      return ok({ schema_version: 1, revision: "fixture", data: run.job });
    }

    // POST
    if (key === "catalog/refresh") {
      const catalogue = responses.get("catalog");
      return catalogue ? ok(catalogue) : notFound();
    }
    const prepare = /^sessions\/([^/]+)\/prepare$/.exec(key);
    if (prepare) {
      const details = responses.get(`sessions/${prepare[1]}`);
      return details ? ok(details) : notFound();
    }
    const submit = /^sessions\/([^/]+)\/comparison$/.exec(key);
    if (submit && isSelection(body)) {
      const query = selectionQuery(body);
      const comparisonKey = canonical(`sessions/${submit[1]}/comparison?${query}`);
      const envelope = responses.get(comparisonKey) as
        | Envelope<{ comparison_id: string; session_id: string; availability: Job["availability"] }>
        | undefined;
      if (!envelope) return notFound();
      if (!o.asJobs) return ok(envelope);
      return startJob(
        envelope.data.comparison_id,
        envelope.data.session_id,
        envelope.data.availability,
        query,
      );
    }
    return notFound();
  };
}
