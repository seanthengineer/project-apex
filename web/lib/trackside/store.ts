// Trackside workstation store: selection, progressive per-pane loading, job polling and
// stale-response protection. A plain external store (no DOM, no window) that components read
// through `useTrackside` (useSyncExternalStore).
//
// Rules that hold everywhere below:
// - Every selection bumps a generation token and aborts the previous AbortController. An async
//   result is applied only while its generation is current AND, where it carries them, its
//   revision, comparison_id, reference_id and axis match the active comparison.
// - Which parts load is driven by availability (the running job's, else the summary's), never by
//   job.result_url. Each part is fetched once per (comparison, revision, reference) key.
// - Abandoning a selection only stops polling. The shared job is never cancelled from here.

import { useSyncExternalStore } from "react";

import { abortError, isAbortError, pollJob, TracksideError } from "./client";
import type { Outcome, TracksideClient } from "./client";
import type {
  Catalogue,
  Comparison,
  Envelope,
  Job,
  Reference,
  Selection,
  Series,
  SessionDetails,
  SessionSummary,
  ZoneObservations,
} from "./contract";
import { bindGeneration, nextGeneration } from "./intent";
import { jobLabel } from "./status";
import { telemetryPending } from "./workstation";

export type PaneStatus =
  | "idle"
  | "loading"
  | "ready"
  | "limited"
  | "unavailable"
  | "rejected"
  | "error";

export type Pane<T> = {
  status: PaneStatus;
  data: T | null;
  error: TracksideError | null;
  message: string | null;
};

export type TracksideState = {
  connection: "connecting" | "connected" | "disabled" | "error";
  catalogue: Pane<Catalogue>;
  sessionId: string | null;
  session: Pane<SessionDetails>;
  selection: Selection | null;
  comparison: Pane<Comparison>;
  job: Job | null;
  reference: Pane<Reference>;
  distance: Pane<Series>;
  elapsed: Pane<Series>;
  zoneId: number | null;
  zone: Pane<ZoneObservations>;
  inspection: [number, number] | null;
  /** True after the user chose Free Comparison from a battle that could not be identified. */
  preferFree: boolean;
  /** True when any loaded payload carries provenance.data_kind === "synthetic". */
  synthetic: boolean;
  /** Revision of the most specific loaded record: comparison, else session, else catalogue. */
  revision: string | null;
};

export type PaneName =
  | "catalogue"
  | "session"
  | "comparison"
  | "reference"
  | "distance"
  | "elapsed"
  | "zone";

export type UrlSelection = {
  session: string;
  mode: "official" | "free";
  battle?: "A" | "B" | "C";
  lapA?: string;
  lapB?: string;
  zone?: number;
};

export interface TracksideStore {
  getState(): TracksideState;
  subscribe(listener: () => void): () => void;
  /** Load the catalogue, then the default or URL selection. Idempotent. */
  init(): Promise<void>;
  selectSeason(season: number): Promise<void>;
  selectSession(sessionId: string): Promise<void>;
  selectOfficial(code: "A" | "B" | "C"): Promise<void>;
  /** Leave the current battle and show Free Comparison for the open session, with no laps chosen. */
  showFree(): void;
  selectFree(lapA: string, lapB: string): Promise<void>;
  /** Request the current pair with its two laps in the opposite roles (a free comparison). */
  swapRoles(): Promise<void>;
  /** Fetch observations for a zone, or clear the selection with null. */
  selectZone(zoneId: number | null): Promise<void>;
  setInspection(range: [number, number] | null): void;
  /** Re-request what failed: the original comparison request, or only the failed part. */
  retry(pane: PaneName): Promise<void>;
  /** Stop all work and notifications. Never cancels a shared job. */
  dispose(): void;
}

// ---------------------------------------------------------------------------------------------
// URL selection

const BATTLES: ReadonlySet<string> = new Set(["A", "B", "C"]);

/** Parse `session`, `mode`, `battle` or `lapA`/`lapB`, and `zone`. Invalid values are dropped. */
export function readUrlSelection(search: string): Partial<UrlSelection> {
  const q = new URLSearchParams(search);
  const session = q.get("session");
  if (!session) return {};
  const out: Partial<UrlSelection> = { session };
  const lapA = q.get("lapA");
  const lapB = q.get("lapB");
  if (q.get("mode") === "free" && lapA && lapB) {
    out.mode = "free";
    out.lapA = lapA;
    out.lapB = lapB;
  } else {
    out.mode = "official";
    const battle = q.get("battle");
    if (battle && BATTLES.has(battle)) out.battle = battle as "A" | "B" | "C";
  }
  const zone = q.get("zone");
  if (zone && /^\d{1,9}$/.test(zone)) out.zone = Number(zone);
  return out;
}

/**
 * The query string (no leading "?") that describes the current selection. The store never
 * touches `window`; the UI layer passes this to history.replaceState.
 */
export function writeUrlSelection(s: TracksideState): string {
  if (!s.sessionId) return "";
  const q = new URLSearchParams();
  q.set("session", s.sessionId);
  const sel = s.selection;
  if (sel?.mode === "free") {
    q.set("mode", "free");
    q.set("lapA", sel.lap_a);
    q.set("lapB", sel.lap_b);
  } else if (sel) {
    q.set("mode", "official");
    q.set("battle", sel.battle);
  }
  if (sel && s.zoneId !== null) q.set("zone", String(s.zoneId));
  return q.toString();
}

// ---------------------------------------------------------------------------------------------
// Panes

function idle<T>(): Pane<T> {
  return { status: "idle", data: null, error: null, message: null };
}
function loading<T>(message: string | null = null): Pane<T> {
  return { status: "loading", data: null, error: null, message };
}
function ready<T>(data: T, status: PaneStatus = "ready", message: string | null = null): Pane<T> {
  return { status, data, error: null, message };
}
function unavailable<T>(message: string | null): Pane<T> {
  return { status: "unavailable", data: null, error: null, message };
}
/**
 * A failed pane. A pane that is a part of a comparison (reference, distance, elapsed, zone) keeps
 * the error for its retry but carries no copy of the sentence: the status area says it once.
 */
function failed<T>(error: TracksideError, status: PaneStatus = "error", copyMessage = true): Pane<T> {
  return { status, data: null, error, message: copyMessage ? error.message : null };
}

function samePane(a: Pane<unknown>, b: Pane<unknown>): boolean {
  return (
    a.status === b.status && a.data === b.data && a.error === b.error && a.message === b.message
  );
}

function isPane(value: unknown): value is Pane<unknown> {
  return (
    typeof value === "object" &&
    value !== null &&
    "status" in value &&
    "data" in value &&
    "message" in value
  );
}

function initialState(): TracksideState {
  return {
    connection: "connecting",
    catalogue: idle(),
    sessionId: null,
    session: idle(),
    selection: null,
    comparison: idle(),
    job: null,
    reference: idle(),
    distance: idle(),
    elapsed: idle(),
    zoneId: null,
    zone: idle(),
    inspection: null,
    preferFree: false,
    synthetic: false,
    revision: null,
  };
}

function isSynthetic(s: TracksideState): boolean {
  const kinds = [
    s.catalogue.data?.provenance,
    s.session.data?.provenance,
    s.comparison.data?.provenance,
    s.reference.data?.provenance,
    s.distance.data?.provenance,
    s.elapsed.data?.provenance,
    ...(s.zone.data ? [...s.zone.data.observations, ...s.zone.data.downstream] : []).map(
      (m) => m.provenance,
    ),
  ];
  return kinds.some((p) => p?.data_kind === "synthetic");
}

// ---------------------------------------------------------------------------------------------
// Errors and polling

const TERMINAL: ReadonlySet<Job["state"]> = new Set(["succeeded", "failed", "cancelled"]);
const MAX_POLL_RETRIES = 3;
const DEFAULT_RETRY_WAIT_MS = 1000;
const MAX_RETRY_WAIT_MS = 4000;

function asTracksideError(error: unknown): TracksideError {
  if (error instanceof TracksideError) return error;
  return new TracksideError(0, "unexpected_error", "Trackside could not load this view.", true);
}

function jobError(job: Job): TracksideError {
  if (job.error) {
    const { code, message, retryable, details } = job.error;
    return new TracksideError(0, code, message, retryable, details);
  }
  if (job.state === "cancelled") {
    return new TracksideError(0, "job_cancelled", "Processing was cancelled before it finished.", true);
  }
  return new TracksideError(0, "job_failed", "Processing did not complete.", true);
}

/** The backend no longer knows the job, as after a restart: the request must be made again. */
function lostJob(error: unknown): boolean {
  return error instanceof TracksideError && error.code === "job_not_found";
}

/**
 * A lost job that could not be recovered automatically is still worth one more manual try.
 * It is a transient server failure (503), not a missing resource: a 404 would read as
 * "unavailable" and offer no retry.
 */
function lostJobError(error: TracksideError): TracksideError {
  return new TracksideError(503, error.code, error.message, true, error.details);
}

/** This deployment serves no Trackside data: real data is off, or the server is misconfigured. */
function disabledError(error: TracksideError): boolean {
  return (error.status === 403 && error.code === "real_data_disabled") || error.code === "trackside_misconfigured";
}

/** 422 known-but-ineligible selection: rejected. 403 and 404: unavailable. Anything else: error. */
function statusForRequest(error: TracksideError): PaneStatus {
  if (error.status === 422) return "rejected";
  if (error.status === 403 || error.status === 404) return "unavailable";
  return "error";
}

function waitFor(ms: number, signal: AbortSignal): Promise<void> {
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

function retryWait(job: Job): number {
  const hint = job.retry_after_ms;
  if (typeof hint === "number" && Number.isFinite(hint) && hint > 0) {
    return Math.min(MAX_RETRY_WAIT_MS, hint);
  }
  return DEFAULT_RETRY_WAIT_MS;
}

/**
 * pollJob that survives transient failures: a retryable TracksideError waits retry_after_ms (or
 * one second) and resumes polling the same job, at most three times in a row.
 */
async function pollResilient(
  client: TracksideClient,
  job: Job,
  signal: AbortSignal,
  onProgress: (j: Job) => void,
): Promise<Job> {
  let current = job;
  let failures = 0;
  for (;;) {
    try {
      return await pollJob(client, current, {
        signal,
        onProgress: (j) => {
          current = j;
          failures = 0;
          onProgress(j);
        },
      });
    } catch (error) {
      if (signal.aborted || isAbortError(error)) throw error;
      if (error instanceof TracksideError && error.retryable && failures < MAX_POLL_RETRIES) {
        failures += 1;
        await waitFor(retryWait(current), signal);
        continue;
      }
      throw error;
    }
  }
}

// ---------------------------------------------------------------------------------------------
// Session choice

/**
 * Lower is better. `restricted` is no longer emitted by the backend; an old record that still
 * carries it opens like a discoverable session. Any value not listed ranks after the known ones
 * and is still opened.
 */
const AVAILABILITY_RANK: Record<string, number> = {
  ready: 0,
  limited: 1,
  discoverable: 2,
  restricted: 2,
  temporarily_inaccessible: 3,
  unavailable: 5,
};
const UNKNOWN_RANK = 4;

function rankOf(s: SessionSummary): number {
  return AVAILABILITY_RANK[s.availability] ?? UNKNOWN_RANK;
}

/** Best openable session: ready first, then newest season, then catalogue order. */
function bestSession(sessions: SessionSummary[]): SessionSummary | null {
  let best: SessionSummary | null = null;
  for (const s of sessions) {
    if (
      !best ||
      rankOf(s) < rankOf(best) ||
      (rankOf(s) === rankOf(best) && s.season > best.season)
    ) {
      best = s;
    }
  }
  return best;
}

/**
 * Only a session with genuinely no source data is never requested. A session an older backend
 * marked restricted, or one with a value this frontend does not know, is opened like any other.
 */
function blocked(s: SessionSummary): boolean {
  return s.availability === "unavailable";
}

function sameSelection(a: Selection | null, b: Selection): boolean {
  if (!a || a.mode !== b.mode) return false;
  if (a.mode === "official" && b.mode === "official") return a.battle === b.battle;
  if (a.mode === "free" && b.mode === "free") return a.lap_a === b.lap_a && a.lap_b === b.lap_b;
  return false;
}

// ---------------------------------------------------------------------------------------------
// The store

type Patch = Partial<Omit<TracksideState, "synthetic" | "revision">>;
type Part = "reference" | "distance" | "elapsed" | "zone";
type Availability = Comparison["availability"];

/** Identifies one selection. Every async continuation checks it before touching state. */
type Token = { gen: number; signal: AbortSignal };

/** One comparison being loaded. */
type Run = Token & {
  sessionId: string;
  selection: Selection;
  jobId: string | null;
  job: Job | null;
  jobActive: boolean;
  /** Set when the processing job failed or was cancelled: a retry resubmits the request. */
  failed: boolean;
  comparisonId: string | null;
  summary: Envelope<Comparison> | null;
  refreshed: boolean;
  /** Key of the payload currently shown for each part. */
  loaded: Partial<Record<Part, string>>;
  zoneData: ZoneObservations | null;
  inflight: Map<string, Promise<void>>;
  /** `${part}|${key}` of fetches that failed. Only retry() or an explicit zone pick clears them. */
  failedKeys: Set<string>;
  /** Set once the request was submitted again after the backend lost its job. */
  resubmitted: boolean;
};

export function createTracksideStore(
  client: TracksideClient,
  o: { initial?: Partial<UrlSelection> } = {},
): TracksideStore {
  let state = initialState();
  const revs: { catalogue: string | null; session: string | null; comparison: string | null } = {
    catalogue: null,
    session: null,
    comparison: null,
  };
  const listeners = new Set<() => void>();
  let disposed = false;
  let generation = 0;
  let controller = new AbortController();
  let active: Run | null = null;
  let initial: Partial<UrlSelection> | null = o.initial?.session ? o.initial : null;
  let initPromise: Promise<void> | null = null;
  // The open session's load, followed after its details arrived early (lap telemetry still
  // being read). Bound to the newest generation, so the load stays wanted while the visitor
  // stays on the session; aborted when another session opens.
  let watch: AbortController | null = null;

  // ----- state plumbing

  function commit(next: TracksideState) {
    next.synthetic = isSynthetic(next);
    next.revision = revs.comparison ?? revs.session ?? revs.catalogue;
    state = next;
    for (const listener of [...listeners]) listener();
  }

  function set(patch: Patch) {
    if (disposed) return;
    const next = { ...state, ...patch };
    const keys = Object.keys(patch) as Array<keyof Patch>;
    const changed = keys.some((k) => {
      const a: unknown = state[k];
      const b: unknown = next[k];
      return isPane(a) && isPane(b) ? !samePane(a, b) : !Object.is(a, b);
    });
    if (changed) commit(next);
  }

  function setPart(part: Part, pane: Pane<unknown>) {
    set({ [part]: pane } as Patch);
  }

  function begin(): Token {
    // Page-wide, so the backend can tell this tab's newest selection from the ones it left.
    generation = nextGeneration();
    controller.abort();
    controller = new AbortController();
    bindGeneration(controller.signal, generation);
    if (watch) bindGeneration(watch.signal, generation);
    active = null;
    return { gen: generation, signal: controller.signal };
  }

  const live = (t: Token) => !disposed && t.gen === generation && !t.signal.aborted;

  function resetComparison() {
    revs.comparison = null;
    set({
      selection: null,
      comparison: idle(),
      job: null,
      reference: idle(),
      distance: idle(),
      elapsed: idle(),
      zoneId: null,
      zone: idle(),
      inspection: null,
      preferFree: false,
    });
  }

  // ----- catalogue and session

  function stopWatch() {
    watch?.abort();
    watch = null;
  }

  async function loadCatalogue(): Promise<void> {
    const token = begin();
    stopWatch();
    revs.catalogue = null;
    revs.session = null;
    set({
      connection: "connecting",
      catalogue: loading(),
      sessionId: null,
      session: idle(),
    });
    resetComparison();

    let env: Envelope<Catalogue>;
    try {
      env = await client.catalogue(token.signal);
    } catch (error) {
      if (!live(token) || isAbortError(error)) return;
      const err = asTracksideError(error);
      const disabled = disabledError(err);
      set({
        connection: disabled ? "disabled" : "error",
        catalogue: failed(err, disabled ? "unavailable" : "error"),
      });
      return;
    }
    if (!live(token)) return;
    revs.catalogue = env.revision;
    set({ connection: "connected", catalogue: ready(env.data) });

    const wanted = initial;
    initial = null;
    const sessions = env.data.sessions;
    const fromUrl = wanted?.session
      ? sessions.find((s) => s.session_id === wanted.session)
      : undefined;
    const target = fromUrl ?? bestSession(sessions);
    if (!target) return;
    await openSession(token, target, fromUrl ? wanted : null);
  }

  type Fetched = {
    env: Envelope<SessionDetails>;
    /** Set when the details came before the lap telemetry: the load, still running. */
    rest: Promise<Job> | null;
    /** The controller `rest` is polled under. */
    ctl: AbortController | null;
  };

  async function fetchSession(token: Token, sessionId: string): Promise<Fetched> {
    try {
      const env = await client.session(sessionId, token.signal);
      if (!telemetryPending(env.data)) return { env, rest: null, ctl: null };
      // Early details of a load someone else started: join that load, so its end
      // replaces them (or reports its failure).
      return await joinSession(token, sessionId, env);
    } catch (error) {
      if (!(error instanceof TracksideError && error.status === 409 && error.code === "session_pending")) {
        throw error;
      }
    }
    for (let attempt = 0; ; attempt += 1) {
      const outcome = await client.prepareSession(sessionId, token.signal);
      // A client that ignores abort may resolve after the selection changed.
      if (!live(token)) throw abortError(token.signal);
      if (outcome.kind === "ready") return { env: outcome.envelope, rest: null, ctl: null };
      set({ job: outcome.job, session: loading(jobLabel(outcome.job)) });

      // Polled under its own signal: the selection's until early details arrive, the
      // session's after (see `watch`).
      const own = new AbortController();
      bindGeneration(own.signal, token.gen);
      let early = false;
      const follow = () => {
        if (!early) own.abort();
      };
      token.signal.addEventListener("abort", follow, { once: true });
      let asking = false;
      let offer: (value: Envelope<SessionDetails>) => void = () => {};
      const offered = new Promise<Envelope<SessionDetails>>((resolve) => {
        offer = resolve;
      });
      const polled = pollResilient(client, outcome.job, own.signal, (j) => {
        if (early || !live(token) || j.job_id !== outcome.job.job_id) return;
        set({ job: j, session: loading(jobLabel(j)) });
        // The load's details are readable before its lap telemetry: show them now.
        if (j.state === "running" && j.result_url && !asking) {
          asking = true;
          client.session(sessionId, own.signal).then(
            (env) => {
              if (telemetryPending(env.data)) offer(env);
              else asking = false;
            },
            () => {
              asking = false; // withdrawn, or not there yet: the load decides
            },
          );
        }
      });
      let won: { env: Envelope<SessionDetails> } | { final: Job };
      try {
        won = await Promise.race([
          offered.then((env) => ({ env })),
          polled.then((final) => ({ final })),
        ]);
      } catch (error) {
        token.signal.removeEventListener("abort", follow);
        // A backend restart forgets pending jobs: prepare once more, then let the visitor retry.
        if (!lostJob(error) || !live(token)) throw error;
        if (attempt === 0) continue;
        throw lostJobError(error as TracksideError);
      }
      if ("env" in won) {
        if (!live(token)) {
          own.abort();
          throw abortError(token.signal);
        }
        early = true;
        token.signal.removeEventListener("abort", follow);
        return { env: won.env, rest: polled, ctl: own };
      }
      token.signal.removeEventListener("abort", follow);
      own.abort(); // nothing left to follow
      if (won.final.state !== "succeeded") throw jobError(won.final);
      return { env: await client.session(sessionId, token.signal), rest: null, ctl: null };
    }
  }

  /** Early details already in hand: the running load behind them, followed from here. */
  async function joinSession(token: Token, sessionId: string, early: Envelope<SessionDetails>): Promise<Fetched> {
    const outcome = await client.prepareSession(sessionId, token.signal);
    if (!live(token)) throw abortError(token.signal);
    if (outcome.kind === "ready") return { env: outcome.envelope, rest: null, ctl: null };
    const own = new AbortController();
    bindGeneration(own.signal, token.gen);
    return { env: early, rest: pollResilient(client, outcome.job, own.signal, () => {}), ctl: own };
  }

  function showSession(env: Envelope<SessionDetails>) {
    revs.session = env.revision;
    const data = env.data;
    set({
      session: ready(
        data,
        data.session.availability === "limited" ? "limited" : "ready",
        data.session.availability === "limited" ? (data.session.reasons[0]?.message ?? null) : null,
      ),
    });
  }

  /** The rest of a load whose details came early: its final details, or its failure. */
  async function followSession(sessionId: string, fetched: Fetched, ctl: AbortController) {
    const early = fetched.env.revision;
    const current = () => !disposed && watch === ctl && !ctl.signal.aborted && state.sessionId === sessionId;
    let failure: TracksideError | null = null;
    try {
      const final = await fetched.rest!;
      if (!current()) return;
      if (final.state === "succeeded") {
        const env = await client.session(sessionId, ctl.signal);
        if (!current()) return;
        showSession(env);
        commit({ ...state });
        return;
      }
      failure = jobError(final);
    } catch (error) {
      if (!current() || isAbortError(error)) return;
      failure = lostJob(error) ? lostJobError(error as TracksideError) : asTracksideError(error);
    } finally {
      if (watch === ctl) watch = null;
    }
    // Only details that are still the early ones are replaced by the failure.
    if (failure && revs.session === early) {
      noteDisabled(failure);
      set({ session: failed(failure, failure.status === 403 || failure.status === 404 ? "unavailable" : "error") });
    }
  }

  async function openSession(
    token: Token,
    summary: SessionSummary,
    wanted: Partial<UrlSelection> | { selection: Selection; zone: number | null } | null,
  ): Promise<void> {
    revs.session = null;
    stopWatch();
    set({ sessionId: summary.session_id, session: loading() });
    resetComparison();
    if (blocked(summary)) {
      set({
        session: unavailable(summary.reasons[0]?.message ?? null),
      });
      return;
    }

    let fetched: Fetched;
    try {
      fetched = await fetchSession(token, summary.session_id);
    } catch (error) {
      if (!live(token) || isAbortError(error)) return;
      const err = asTracksideError(error);
      noteDisabled(err);
      set({
        job: null,
        session: failed(err, err.status === 403 || err.status === 404 ? "unavailable" : "error"),
      });
      return;
    }
    if (!live(token)) {
      fetched.ctl?.abort(); // a load followed for a selection that is no longer current
      return;
    }
    const env = fetched.env;
    set({ job: null });
    showSession(env);
    if (fetched.rest && fetched.ctl) {
      // The load's own controller is now the session's: re-bound to each newer selection.
      watch = fetched.ctl;
      bindGeneration(watch.signal, generation);
      void followSession(summary.session_id, fetched, fetched.ctl);
    }

    // Preferred selection: an explicit one (retry), else a valid URL one, else Official Battle A.
    let selection: Selection = { mode: "official", battle: "A" };
    let zone: number | null = null;
    if (wanted && "selection" in wanted) {
      selection = wanted.selection;
      zone = wanted.zone;
    } else if (wanted) {
      if (wanted.mode === "free" && wanted.lapA && wanted.lapB) {
        const ids = new Set(env.data.laps.map((l) => l.lap_id));
        if (ids.has(wanted.lapA) && ids.has(wanted.lapB)) {
          selection = { mode: "free", lap_a: wanted.lapA, lap_b: wanted.lapB };
        }
      } else if (wanted.battle) {
        selection = { mode: "official", battle: wanted.battle };
      }
      zone = wanted.zone ?? null;
    }
    await startComparison(token, summary.session_id, selection, zone);
  }

  function noteDisabled(err: TracksideError) {
    if (disabledError(err)) set({ connection: "disabled" });
  }

  // ----- comparison

  function currentAvailability(run: Run): Availability {
    if (run.jobActive && run.job) return run.job.availability;
    return run.summary?.data.availability ?? run.job?.availability ?? {};
  }

  function keyFor(run: Run, part: Part): string | null {
    const sum = run.summary;
    if (!sum) return null;
    const ref = sum.data.reference_id;
    const base = `${sum.data.comparison_id}|${sum.revision}`;
    switch (part) {
      case "reference":
      case "distance":
        return ref ? `${base}|${ref}` : null;
      case "elapsed": {
        // Wait for both publication and its alignment metadata before refreshing replay positions.
        const registering =
          currentAvailability(run).distance === "pending" || sum.data.availability.distance === "pending";
        return `${base}|${registering ? "-" : ref ?? "-"}`;
      }
      case "zone":
        return ref && state.zoneId !== null ? `${base}|${ref}|${state.zoneId}` : null;
    }
  }

  function partCurrent(run: Run, part: Part, key: string): boolean {
    return live(run) && active === run && keyFor(run, part) === key;
  }

  async function startComparison(
    token: Token,
    sessionId: string,
    selection: Selection,
    zone: number | null,
  ): Promise<void> {
    const run: Run = {
      ...token,
      sessionId,
      selection,
      jobId: null,
      job: null,
      jobActive: false,
      failed: false,
      comparisonId: null,
      summary: null,
      refreshed: false,
      loaded: {},
      zoneData: null,
      inflight: new Map(),
      failedKeys: new Set(),
      resubmitted: false,
    };
    active = run;
    revs.comparison = null;
    set({
      selection,
      comparison: loading(),
      job: null,
      reference: loading(),
      distance: loading(),
      elapsed: loading(),
      zoneId: zone,
      zone: zone === null ? idle() : loading(),
      inspection: null,
    });

    let outcome: Outcome<Comparison>;
    try {
      outcome = await client.submitComparison(sessionId, selection, run.signal);
    } catch (error) {
      if (!live(run) || isAbortError(error)) return;
      failRun(run, asTracksideError(error), "request");
      return;
    }
    if (!live(run)) return;
    if (outcome.kind === "ready") {
      applySummary(run, outcome.envelope);
    } else {
      await followJob(run, outcome.job);
    }
    await settle(run);
  }

  /** Wait for every started fetch, including ones started while waiting. */
  async function settle(run: Run): Promise<void> {
    while (run.inflight.size > 0) {
      await Promise.allSettled([...run.inflight.values()]);
    }
  }

  function track(run: Run, key: string, work: () => Promise<void>) {
    if (run.inflight.has(key)) return;
    const promise = work().finally(() => {
      if (run.inflight.get(key) === promise) run.inflight.delete(key);
    });
    run.inflight.set(key, promise);
  }

  /** The status label of the running job, never the backend sentence. */
  function pendingMessage(run: Run): string | null {
    return jobLabel(run.job);
  }

  /** Bring not-yet-loaded part panes in line with the authoritative availability. */
  function syncPanes(run: Run) {
    if (!live(run) || active !== run) return;
    const avail = currentAvailability(run);
    if (run.summary?.data.status === "rejected") return;
    const parts: Array<{ part: Part; flag: "reference" | "distance" | "elapsed" | "observations" }> = [
      { part: "reference", flag: "reference" },
      { part: "distance", flag: "distance" },
      { part: "elapsed", flag: "elapsed" },
    ];
    if (state.zoneId !== null) parts.push({ part: "zone", flag: "observations" });
    for (const { part, flag } of parts) {
      const pane = state[part] as Pane<unknown>;
      if (pane.status === "ready" || pane.status === "error") continue;
      const value = avail[flag];
      if (value === "unavailable") {
        setPart(part, unavailable(null));
      } else if (value === "ready") {
        if (pane.status !== "loading") setPart(part, loading());
      } else {
        setPart(part, loading(pendingMessage(run)));
      }
    }
  }

  function applySummary(run: Run, env: Envelope<Comparison>): void {
    if (!live(run) || active !== run) return;
    const d = env.data;
    if (d.session_id !== run.sessionId) return;
    if (run.comparisonId !== null && d.comparison_id !== run.comparisonId) return;

    const previous = run.summary;
    run.summary = env;
    run.comparisonId = d.comparison_id;
    revs.comparison = env.revision;
    if (previous && previous.revision !== env.revision) {
      // Everything fetched under the old revision is stale.
      run.loaded = {};
      run.zoneData = null;
      run.inflight.clear();
      set({
        reference: loading(),
        distance: loading(),
        elapsed: loading(),
        zone: state.zoneId === null ? idle() : loading(),
      });
    }
    const paneStatus: PaneStatus =
      d.status === "complete" ? "ready" : d.status === "limited" ? "limited" : "rejected";
    set({ comparison: ready(d, paneStatus, d.reasons[0]?.message ?? null) });

    // Refresh selection on a revision mismatch: one refetch of the catalogue and session.
    if (!run.refreshed && revs.session !== null && env.revision !== revs.session) {
      run.refreshed = true;
      track(run, "refresh-base", () => refreshBase(run));
    }

    if (d.status === "rejected") {
      // The reason lives on the comparison pane; the parts only say they are unavailable.
      set({
        reference: unavailable(null),
        distance: unavailable(null),
        elapsed: unavailable(null),
        zoneId: null,
        zone: unavailable(null),
      });
      return;
    }
    syncPanes(run);
    ensureParts(run);
  }

  async function refreshBase(run: Run): Promise<void> {
    const [catalogue, session] = await Promise.allSettled([
      client.catalogue(run.signal),
      client.session(run.sessionId, run.signal),
    ]);
    if (!live(run) || active !== run) return;
    if (catalogue.status === "fulfilled") {
      revs.catalogue = catalogue.value.revision;
      set({ catalogue: ready(catalogue.value.data) });
    }
    if (session.status === "fulfilled") {
      revs.session = session.value.revision;
      const data = session.value.data;
      set({
        session: ready(
          data,
          data.session.availability === "limited" ? "limited" : "ready",
          data.session.availability === "limited" ? (data.session.reasons[0]?.message ?? null) : null,
        ),
      });
    }
    // The exposed revision may change without any pane changing.
    commit({ ...state });
  }

  function failRun(run: Run, err: TracksideError, mode: "request" | "job") {
    if (!live(run) || active !== run) return;
    run.failed = true;
    noteDisabled(err);
    const status = mode === "request" ? statusForRequest(err) : "error";
    const dependent = status === "error" ? "error" : "unavailable";
    if (!run.summary) set({ comparison: failed(err, status) });
    for (const part of ["reference", "distance", "elapsed", "zone"] as const) {
      if (part === "zone" && state.zoneId === null) continue;
      const pane = state[part] as Pane<unknown>;
      if (pane.status === "ready") continue;
      setPart(part, dependent === "error" ? failed(err, "error", false) : unavailable(null));
    }
  }

  async function followJob(run: Run, job: Job): Promise<void> {
    run.jobActive = true;
    run.jobId = job.job_id;
    run.comparisonId = job.comparison_id;
    run.job = job;
    set({ job });
    onJobProgress(run, job);

    let final: Job;
    try {
      final = await pollResilient(client, job, run.signal, (j) => onJobProgress(run, j));
    } catch (error) {
      if (!live(run) || isAbortError(error)) return;
      run.jobActive = false;
      if (lostJob(error)) {
        if (!run.resubmitted) {
          await resubmit(run);
          return;
        }
        failRun(run, lostJobError(error as TracksideError), "job");
        return;
      }
      failRun(run, asTracksideError(error), "job");
      return;
    }
    if (!live(run) || active !== run) return;
    run.jobActive = false;
    run.job = final;
    set({ job: final });
    if (final.state !== "succeeded") {
      failRun(run, jobError(final), "job");
      return;
    }
    // Succeeded: fetch the final summary, check its revision, then the ready parts.
    let env: Envelope<Comparison>;
    try {
      env = await client.comparison(run.sessionId, run.selection, run.signal);
    } catch (error) {
      if (!live(run) || isAbortError(error)) return;
      failRun(run, asTracksideError(error), "request");
      return;
    }
    applySummary(run, env);
    if (!run.summary) {
      failRun(
        run,
        new TracksideError(200, "response_mismatch", "The comparison changed while it was loading. Retry to load it again.", true),
        "job",
      );
    }
  }

  /** Make the same request again after the backend lost its job; the backend shares one job per request. */
  async function resubmit(run: Run): Promise<void> {
    run.resubmitted = true;
    // A fresh request: the backend may answer under a new comparison id (a new revision).
    run.comparisonId = null;
    run.jobId = null;
    let outcome: Outcome<Comparison>;
    try {
      outcome = await client.submitComparison(run.sessionId, run.selection, run.signal);
    } catch (error) {
      if (!live(run) || isAbortError(error)) return;
      failRun(run, asTracksideError(error), "request");
      return;
    }
    if (!live(run) || active !== run) return;
    if (outcome.kind === "job") {
      await followJob(run, outcome.job);
      return;
    }
    applySummary(run, outcome.envelope);
    if (!run.summary) {
      failRun(
        run,
        new TracksideError(200, "response_mismatch", "The comparison changed while it was loading. Retry to load it again.", true),
        "request",
      );
    }
  }

  function onJobProgress(run: Run, j: Job) {
    if (!live(run) || active !== run) return;
    if (j.job_id !== run.jobId) return;
    if (run.comparisonId && j.comparison_id && j.comparison_id !== run.comparisonId) return;
    run.job = j;
    set({ job: j });
    if (TERMINAL.has(j.state)) return;
    syncPanes(run);
    const avail = j.availability;
    const anyReady = Object.values(avail).includes("ready");
    const summary = run.summary?.data;
    const needsReference =
      (avail.reference === "ready" || avail.distance === "ready") &&
      !summary?.reference_id;
    const needsAlignment =
      (avail.distance === "ready" || avail.distance === "unavailable") &&
      summary?.availability.distance !== avail.distance;
    if (anyReady && (!summary || needsReference || needsAlignment)) {
      track(run, "preview-summary", async () => {
        try {
          const env = await client.comparison(run.sessionId, run.selection, run.signal);
          if (run.jobActive) applySummary(run, env);
        } catch (error) {
          if (isAbortError(error) || !live(run) || !run.jobActive) return;
          const err = asTracksideError(error);
          // 409 comparison_pending is expected while the summary is not written yet; other
          // failures are transient here. Either way the next progress tick tries again.
          if (!(err.status === 409 && err.code === "comparison_pending")) noteDisabled(err);
        }
      });
    }
    ensureParts(run);
  }

  // ----- parts

  function ensureParts(run: Run) {
    if (!live(run) || active !== run || !run.summary) return;
    const sum = run.summary.data;
    if (sum.status === "rejected") return;
    const avail = currentAvailability(run);
    const ref = sum.reference_id;

    if (ref && avail.reference === "ready") launch(run, "reference", () => loadReference(run, ref));
    if (ref && avail.distance === "ready" && sum.availability.distance === "ready") {
      launch(run, "distance", () => loadSeries(run, "distance"));
    }
    if (avail.elapsed === "ready") launch(run, "elapsed", () => loadSeries(run, "elapsed"));
    if (ref && state.zoneId !== null && avail.observations === "ready") {
      launch(run, "zone", () => loadZone(run, ref, state.zoneId as number));
    }
  }

  function launch(run: Run, part: Part, work: () => Promise<void>) {
    const key = keyFor(run, part);
    if (key === null) return;
    // A failed key is not hammered on every poll tick; retry() clears it.
    if (run.failedKeys.has(`${part}|${key}`)) return;
    if (run.loaded[part] === key) {
      if (part === "zone" && run.zoneData && state.zone.status !== "ready") {
        setPart("zone", ready(run.zoneData));
      }
      return;
    }
    track(run, `${part}|${key}`, work);
  }

  function clearFailed(run: Run, part: Part) {
    for (const k of [...run.failedKeys]) if (k.startsWith(`${part}|`)) run.failedKeys.delete(k);
  }

  function mismatch(run: Run, part: Part, key: string) {
    if (!partCurrent(run, part, key)) return;
    run.failedKeys.add(`${part}|${key}`);
    setPart(
      part,
      failed(
        new TracksideError(
          200,
          "response_mismatch",
          "This view changed while it was loading. Retry to load it again.",
          true,
        ),
        "error",
        false,
      ),
    );
  }

  function partFailed(run: Run, part: Part, key: string, error: unknown) {
    if (isAbortError(error) || !partCurrent(run, part, key)) return;
    const err = asTracksideError(error);
    noteDisabled(err);
    run.failedKeys.add(`${part}|${key}`);
    // A transport failure during the registered refresh does not invalidate elapsed samples
    // already accepted for this comparison. A new selection or revision clears that pane.
    const retainedElapsed = part === "elapsed" && err.retryable && (err.status === 0 || err.status >= 500)
      ? state.elapsed.data : null;
    setPart(
      part,
      {
        ...failed(err, err.status === 403 || err.status === 404 ? "unavailable" : "error", false),
        data: retainedElapsed,
      },
    );
  }

  function markLoading(part: Part, run: Run) {
    const pane = state[part] as Pane<unknown>;
    if (pane.status !== "ready" || pane.data === null) {
      if (pane.status !== "loading") setPart(part, loading(pendingMessage(run)));
    }
  }

  async function loadReference(run: Run, referenceId: string): Promise<void> {
    const key = keyFor(run, "reference");
    if (key === null) return;
    markLoading("reference", run);
    let env: Envelope<Reference>;
    try {
      env = await client.reference(referenceId, run.signal);
    } catch (error) {
      partFailed(run, "reference", key, error);
      return;
    }
    if (!partCurrent(run, "reference", key)) return;
    if (env.data.reference_id !== referenceId || env.revision !== run.summary?.revision) {
      mismatch(run, "reference", key);
      return;
    }
    run.loaded.reference = key;
    setPart("reference", ready(env.data));
  }

  async function loadSeries(run: Run, axis: "distance" | "elapsed"): Promise<void> {
    const key = keyFor(run, axis);
    const comparisonId = run.summary?.data.comparison_id;
    if (key === null || !comparisonId) return;
    markLoading(axis, run);
    let env: Envelope<Series>;
    try {
      env = await client.series(comparisonId, axis, run.signal);
    } catch (error) {
      partFailed(run, axis, key, error);
      return;
    }
    if (!partCurrent(run, axis, key)) return;
    const ref = run.summary?.data.reference_id ?? null;
    const d = env.data;
    // Elapsed may be ready before the reference association: a series without a reference, one
    // naming the summary's reference, or any reference while the summary has none yet is fine
    // (elapsed reloads after registration finishes). Distance must name the reference.
    const referenceOk =
      axis === "elapsed"
        ? d.reference_id === null || ref === null || d.reference_id === ref
        : d.reference_id === ref;
    if (
      d.comparison_id !== comparisonId ||
      d.axis !== axis ||
      !referenceOk ||
      env.revision !== run.summary?.revision
    ) {
      mismatch(run, axis, key);
      return;
    }
    run.loaded[axis] = key;
    setPart(axis, ready(d));
  }

  async function loadZone(run: Run, referenceId: string, zoneId: number): Promise<void> {
    const key = keyFor(run, "zone");
    const comparisonId = run.summary?.data.comparison_id;
    if (key === null || !comparisonId) return;
    markLoading("zone", run);
    let env: Envelope<ZoneObservations>;
    try {
      env = await client.zone(comparisonId, zoneId, run.signal);
    } catch (error) {
      partFailed(run, "zone", key, error);
      return;
    }
    if (!partCurrent(run, "zone", key)) return;
    const d = env.data;
    if (
      d.comparison_id !== comparisonId ||
      d.reference_id !== referenceId ||
      d.zone_id !== zoneId ||
      env.revision !== run.summary?.revision
    ) {
      mismatch(run, "zone", key);
      return;
    }
    run.loaded.zone = key;
    run.zoneData = d;
    setPart("zone", ready(d));
  }

  // ----- public actions

  async function userSelection(selection: Selection): Promise<void> {
    const sessionId = state.sessionId;
    if (disposed || !sessionId || !state.session.data) return;
    if (sameSelection(state.selection, selection) && state.comparison.status !== "error") return;
    const token = begin();
    await startComparison(token, sessionId, selection, null);
  }

  const store: TracksideStore = {
    getState: () => state,

    subscribe(listener) {
      listeners.add(listener);
      return () => {
        listeners.delete(listener);
      };
    },

    init() {
      initPromise ??= disposed ? Promise.resolve() : loadCatalogue();
      return initPromise;
    },

    async selectSeason(season) {
      const sessions = state.catalogue.data?.sessions.filter((s) => s.season === season) ?? [];
      const target = bestSession(sessions);
      if (target) await store.selectSession(target.session_id);
    },

    async selectSession(sessionId) {
      if (disposed || !state.catalogue.data) return;
      if (sessionId === state.sessionId && state.session.status !== "error") return;
      const summary = state.catalogue.data.sessions.find((s) => s.session_id === sessionId);
      const token = begin();
      if (!summary) {
        stopWatch();
        set({ sessionId, session: unavailable("This session is not in the catalogue.") });
        resetComparison();
        return;
      }
      await openSession(token, summary, null);
    },

    selectOfficial: (code) => {
      set({ preferFree: false });
      return userSelection({ mode: "official", battle: code });
    },

    showFree() {
      if (disposed || !state.sessionId || !state.session.data) return;
      // Stop whatever the battle was doing and start from an empty pair in the same session.
      begin();
      resetComparison();
      set({ preferFree: true });
    },

    selectFree: (lapA, lapB) => userSelection({ mode: "free", lap_a: lapA, lap_b: lapB }),

    swapRoles() {
      const roles = state.comparison.data?.roles;
      const a = roles?.A?.lap_id;
      const b = roles?.B?.lap_id;
      if (!a || !b) return Promise.resolve();
      return userSelection({ mode: "free", lap_a: b, lap_b: a });
    },

    async selectZone(zoneId) {
      if (disposed) return;
      if (zoneId === null) {
        set({ zoneId: null, zone: idle() });
        return;
      }
      const run = active;
      if (!run) return;
      if (!run.summary) {
        // Recorded now; applySummary and the job ticks load it once the reference is known.
        set({ zoneId, zone: loading(pendingMessage(run)) });
        return;
      }
      if (run.summary.data.status === "rejected") {
        set({ zoneId: null, zone: unavailable(null) });
        return;
      }
      if (zoneId === state.zoneId && state.zone.status === "ready") return;
      clearFailed(run, "zone");
      set({ zoneId, zone: loading(pendingMessage(run)) });
      syncPanes(run);
      ensureParts(run);
      await settle(run);
    },

    setInspection(range) {
      if (disposed) return;
      const valid = range !== null && Number.isFinite(range[0]) && Number.isFinite(range[1]);
      const next: [number, number] | null = valid ? [range[0], range[1]] : null;
      const now = state.inspection;
      if (now === next || (now && next && now[0] === next[0] && now[1] === next[1])) return;
      set({ inspection: next });
    },

    async retry(pane) {
      if (disposed) return;
      if (pane === "catalogue") {
        const current = readUrlSelection(writeUrlSelection(state));
        if (current.session) initial = current;
        await loadCatalogue();
        return;
      }
      const sessionId = state.sessionId;
      const summary = state.catalogue.data?.sessions.find((s) => s.session_id === sessionId);
      if (pane === "session") {
        if (!summary) return;
        const wanted = state.selection ? { selection: state.selection, zone: state.zoneId } : null;
        await openSession(begin(), summary, wanted);
        return;
      }
      const run = active;
      if (run && run.summary && !run.failed && pane !== "comparison" &&
          state[pane].error?.code !== "package_incomplete") {
        // Only the failed part: drop its record and ask for it again.
        if (pane === "zone" && state.zoneId === null) return;
        delete run.loaded[pane];
        clearFailed(run, pane);
        setPart(pane, {
          ...loading(pendingMessage(run)),
          data: pane === "elapsed" ? state.elapsed.data : null,
        });
        ensureParts(run);
        await settle(run);
        return;
      }
      // Resubmit the original request.
      if (!sessionId || !state.selection || !state.session.data) return;
      const selection = state.selection;
      const zone = state.zoneId;
      await startComparison(begin(), sessionId, selection, zone);
    },

    dispose() {
      if (disposed) return;
      disposed = true;
      generation += 1;
      controller.abort();
      stopWatch();
      active = null;
      listeners.clear();
    },
  };

  return store;
}

// ---------------------------------------------------------------------------------------------
// React binding

/**
 * Subscribe a component to a slice of the store. `pick` must return a stable reference for
 * unchanged state (a pane, a field), not a freshly built object.
 */
export function useTrackside<T>(store: TracksideStore, pick: (s: TracksideState) => T): T {
  return useSyncExternalStore(
    store.subscribe,
    () => pick(store.getState()),
    () => pick(store.getState()),
  );
}
