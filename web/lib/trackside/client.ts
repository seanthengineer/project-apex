// Typed Trackside v1 client. Everything goes through a Transport, so the same client runs over
// the real proxy (httpTransport) or the synthetic fixture (fixtureTransport). Requests use
// relative URLs under /api/trackside/v1 only.

import type {
  Catalogue,
  Comparison,
  Envelope,
  FixtureFile,
  Job,
  Reference,
  Selection,
  Series,
  SessionDetails,
  ZoneObservations,
} from "./contract";
import { intentHeaders } from "./intent";


export type { Envelope, Role, Selection } from "./contract";

export type TransportRequest = {
  method: "GET" | "POST" | "DELETE";
  /** Path relative to /api/trackside/v1, without a leading slash, query string included. */
  path: string;
  body?: unknown;
  signal?: AbortSignal;
};
export type Transport = (req: TransportRequest) => Promise<{ status: number; body: unknown }>;

export class TracksideError extends Error {
  status: number;
  code: string;
  retryable: boolean;
  details: Record<string, string> | null;

  constructor(
    status: number,
    code: string,
    message: string,
    retryable = false,
    details: Record<string, string> | null = null,
  ) {
    super(message);
    this.name = "TracksideError";
    this.status = status;
    this.code = code;
    this.retryable = retryable;
    this.details = details;
  }
}

export type Outcome<T> =
  | { kind: "ready"; envelope: Envelope<T> }
  | { kind: "job"; job: Job };

export type Axis = "distance" | "elapsed";

export interface TracksideClient {
  catalogue(signal?: AbortSignal): Promise<Envelope<Catalogue>>;
  refreshCatalogue(signal?: AbortSignal): Promise<Outcome<Catalogue>>;
  session(sessionId: string, signal?: AbortSignal): Promise<Envelope<SessionDetails>>;
  prepareSession(sessionId: string, signal?: AbortSignal): Promise<Outcome<SessionDetails>>;
  comparison(
    sessionId: string,
    selection: Selection,
    signal?: AbortSignal,
  ): Promise<Envelope<Comparison>>;
  submitComparison(
    sessionId: string,
    selection: Selection,
    signal?: AbortSignal,
  ): Promise<Outcome<Comparison>>;
  reference(referenceId: string, signal?: AbortSignal): Promise<Envelope<Reference>>;
  series(comparisonId: string, axis: Axis, signal?: AbortSignal): Promise<Envelope<Series>>;
  zone(
    comparisonId: string,
    zoneId: number,
    signal?: AbortSignal,
  ): Promise<Envelope<ZoneObservations>>;
  /** Current state of a job (unwrapped from its envelope). */
  job(jobId: string, signal?: AbortSignal): Promise<Job>;
  /** Cooperative, shared cancellation. Abandoning a selection must not call this. */
  cancelJob(jobId: string, signal?: AbortSignal): Promise<Job>;
}

const API_ROOT = "/api/trackside/v1/";
const FIXTURE_URL = "/trackside/fixtures/workstation.json";

/** `mode=official&battle=A` or `mode=free&lap_a=..&lap_b=..` with each value URI-encoded. */
export function selectionQuery(s: Selection): string {
  if (s.mode === "official") return `mode=official&battle=${encodeURIComponent(s.battle)}`;
  return `mode=free&lap_a=${encodeURIComponent(s.lap_a)}&lap_b=${encodeURIComponent(s.lap_b)}`;
}

function selectionBody(s: Selection) {
  return s.mode === "official"
    ? { mode: s.mode, battle: s.battle }
    : { mode: s.mode, lap_a: s.lap_a, lap_b: s.lap_b };
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

/** True for the standard AbortError raised by fetch, AbortSignal and the fixture transport. */
export function isAbortError(error: unknown): boolean {
  return (
    typeof error === "object" &&
    error !== null &&
    (error as { name?: unknown }).name === "AbortError"
  );
}

/** The abort reason when it is already an AbortError, otherwise a fresh standard one. */
export function abortError(signal?: AbortSignal): Error {
  const reason: unknown = signal?.reason;
  if (reason instanceof Error && reason.name === "AbortError") return reason;
  return new DOMException("The operation was aborted.", "AbortError");
}

function failureFrom(status: number, body: unknown): TracksideError {
  if (isRecord(body) && isRecord(body.error) && typeof body.error.code === "string") {
    const { code, message, retryable, details } = body.error;
    return new TracksideError(
      status,
      code,
      typeof message === "string" ? message : "Trackside request failed.",
      retryable === true,
      isRecord(details) ? (details as Record<string, string>) : null,
    );
  }
  return new TracksideError(
    status,
    "invalid_response",
    `Trackside returned an unreadable response (HTTP ${status}).`,
    // 429 is the reverse proxy's rate limit: wait and try again.
    status >= 500 || status === 0 || status === 429,
  );
}

function asEnvelope<T>(status: number, body: unknown): Envelope<T> {
  if (
    isRecord(body) &&
    body.schema_version === 1 &&
    typeof body.revision === "string" &&
    isRecord(body.data)
  ) {
    return body as unknown as Envelope<T>;
  }
  throw new TracksideError(
    status,
    "invalid_response",
    "Trackside returned a response this version of the interface cannot read.",
  );
}

export function createClient(transport: Transport): TracksideClient {
  async function send(req: TransportRequest): Promise<{ status: number; body: unknown }> {
    let res: { status: number; body: unknown };
    try {
      res = await transport(req);
    } catch (error) {
      // An abort must reach the caller untouched so it can be ignored.
      if (isAbortError(error) || error instanceof TracksideError) throw error;
      throw new TracksideError(0, "network_error", "Trackside could not be reached.", true);
    }
    if (res.status < 200 || res.status >= 300) throw failureFrom(res.status, res.body);
    return res;
  }

  async function envelope<T>(req: TransportRequest): Promise<Envelope<T>> {
    const res = await send(req);
    return asEnvelope<T>(res.status, res.body);
  }

  async function outcome<T>(req: TransportRequest): Promise<Outcome<T>> {
    const res = await send(req);
    const parsed = asEnvelope<T>(res.status, res.body);
    if (res.status === 202) {
      const job = parsed.data as unknown as Job;
      if (typeof job.job_id !== "string" || typeof job.state !== "string") {
        throw new TracksideError(res.status, "invalid_response", "Trackside returned an unreadable job.");
      }
      return { kind: "job", job };
    }
    return { kind: "ready", envelope: parsed };
  }

  const id = encodeURIComponent;

  return {
    catalogue: (signal) => envelope<Catalogue>({ method: "GET", path: "catalog", signal }),
    refreshCatalogue: (signal) =>
      outcome<Catalogue>({ method: "POST", path: "catalog/refresh", signal }),
    session: (sessionId, signal) =>
      envelope<SessionDetails>({ method: "GET", path: `sessions/${id(sessionId)}`, signal }),
    prepareSession: (sessionId, signal) =>
      outcome<SessionDetails>({
        method: "POST",
        path: `sessions/${id(sessionId)}/prepare`,
        signal,
      }),
    comparison: (sessionId, selection, signal) =>
      envelope<Comparison>({
        method: "GET",
        path: `sessions/${id(sessionId)}/comparison?${selectionQuery(selection)}`,
        signal,
      }),
    submitComparison: (sessionId, selection, signal) =>
      outcome<Comparison>({
        method: "POST",
        path: `sessions/${id(sessionId)}/comparison`,
        body: selectionBody(selection),
        signal,
      }),
    reference: (referenceId, signal) =>
      envelope<Reference>({ method: "GET", path: `references/${id(referenceId)}`, signal }),
    series: (comparisonId, axis, signal) =>
      envelope<Series>({
        method: "GET",
        path: `comparisons/${id(comparisonId)}/series?axis=${axis}`,
        signal,
      }),
    zone: (comparisonId, zoneId, signal) =>
      envelope<ZoneObservations>({
        method: "GET",
        path: `comparisons/${id(comparisonId)}/zones/${zoneId}`,
        signal,
      }),
    job: async (jobId, signal) =>
      (await envelope<Job>({ method: "GET", path: `jobs/${id(jobId)}`, signal })).data,
    cancelJob: async (jobId, signal) =>
      (await envelope<Job>({ method: "DELETE", path: `jobs/${id(jobId)}`, signal })).data,
  };
}

const TERMINAL: ReadonlySet<Job["state"]> = new Set(["succeeded", "failed", "cancelled"]);
const DEFAULT_POLL_MS = 750;
const MIN_POLL_MS = 400;
const MAX_POLL_MS = 4000;

function pollDelay(job: Job): number {
  const hint = job.retry_after_ms;
  const wanted = typeof hint === "number" && Number.isFinite(hint) ? hint : DEFAULT_POLL_MS;
  return Math.min(MAX_POLL_MS, Math.max(MIN_POLL_MS, wanted));
}

function sleep(ms: number, signal: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    if (signal.aborted) {
      reject(abortError(signal));
      return;
    }
    const onAbort = () => {
      clearTimeout(timer);
      reject(abortError(signal));
    };
    const timer = setTimeout(() => {
      signal.removeEventListener("abort", onAbort);
      resolve();
    }, ms);
    signal.addEventListener("abort", onAbort, { once: true });
  });
}

/**
 * Poll a job until it is succeeded, failed or cancelled and resolve with that final job.
 * Waits the job's retry_after_ms (clamped to 400..4000 ms, default 750) before every poll and
 * calls onProgress with each polled job. Aborting the signal rejects with a standard AbortError
 * and simply stops polling: the shared job is never cancelled from here.
 */
export async function pollJob(
  client: TracksideClient,
  job: Job,
  o: { signal: AbortSignal; onProgress: (j: Job) => void },
): Promise<Job> {
  let current = job;
  while (!TERMINAL.has(current.state)) {
    await sleep(pollDelay(current), o.signal);
    current = await client.job(current.job_id, o.signal);
    if (o.signal.aborted) throw abortError(o.signal);
    o.onProgress(current);
  }
  return current;
}

export const httpTransport: Transport = async ({ method, path, body, signal }) => {
  const res = await fetch(API_ROOT + path, {
    method,
    headers: {
      Accept: "application/json",
      ...(body === undefined ? {} : { "Content-Type": "application/json" }),
      ...intentHeaders(signal),
    },
    body: body === undefined ? undefined : JSON.stringify(body),
    cache: "no-store",
    signal,
  });
  // Reading the body can also be aborted; that AbortError must propagate.
  const text = await res.text();
  let parsed: unknown = null;
  try {
    parsed = text ? JSON.parse(text) : null;
  } catch {
    parsed = null;
  }
  return { status: res.status, body: parsed };
};

/** Fixture transport when NEXT_PUBLIC_TRACKSIDE_FIXTURE is "1", otherwise the HTTP transport. */
export function defaultTransport(): Transport {
  if (process.env.NEXT_PUBLIC_TRACKSIDE_FIXTURE !== "1") return httpTransport;
  // The contract fixture is fetched at runtime on first use, so it never reaches a bundle. Its
  // route (app/trackside/fixtures) answers 404 in every build made without fixture mode.
  let ready: Promise<Transport> | null = null;
  return async (req) => {
    ready ??= (async () => {
      const [{ fixtureTransport }, res] = await Promise.all([
        import("./fixtureTransport"),
        fetch(FIXTURE_URL, { cache: "no-store" }),
      ]);
      if (!res.ok) throw new Error(`Fixture request failed with HTTP ${res.status}.`);
      return fixtureTransport((await res.json()) as FixtureFile, { latencyMs: 120 });
    })();
    try {
      return await (await ready)(req);
    } catch (error) {
      // A failed load may be retried; request-level failures must not discard the loaded fixture.
      if (!isAbortError(error) && !(error instanceof TracksideError)) ready = null;
      throw error;
    }
  };
}
