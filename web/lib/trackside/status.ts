// Plain status language for the Trackside workstation.
//
// One vocabulary maps job stages, job states and pane states to seven labels. A failure or an
// unavailability message is written once, by `statusReport`, for the workstation status area.
// Every other pane shows only its own short state word and never copies that sentence.
//
// Pure functions of the store state: no React, no DOM.

import type { Comparison, Job, SessionDetails } from "./contract";
import type { TracksideError } from "./client";
import type { PaneName, PaneStatus, TracksideState } from "./store";

export const STATUS = {
  loading: "Loading",
  downloading: "Downloading telemetry",
  processing: "Processing comparison",
  available: "Available",
  partial: "Partially available",
  temporary: "Temporarily unavailable",
  source: "Source data unavailable",
} as const;

export type StatusLabel = (typeof STATUS)[keyof typeof STATUS];

/** The single disclaimer of the workstation, shown once. */
export const DISCLAIMER =
  "Telemetry and comparative measurements may be approximate due to source sampling and alignment limitations.";

type JobLike = Pick<Job, "kind" | "state" | "stage" | "error">;

/**
 * The label for a job, whatever message the backend wrote. Downloading is the acquisition stage.
 * A comparison job that is working reads "Processing comparison"; a session or catalogue job
 * reads "Loading". A finished job is "Available". A job that stopped is "Temporarily unavailable",
 * except when its error code says the source has no data (see `SOURCE_ABSENT_CODES`).
 */
export function jobLabel(job: JobLike | null | undefined): StatusLabel | null {
  if (!job) return null;
  switch (job.state) {
    case "succeeded":
      return STATUS.available;
    case "failed":
      return errorLabel(job.error);
    case "cancelled":
      return STATUS.temporary;
    default:
      break;
  }
  if (job.stage === "acquiring") return STATUS.downloading;
  if (job.stage === "complete") return STATUS.available;
  return job.kind === "comparison" ? STATUS.processing : STATUS.loading;
}

/**
 * Error and reason codes that mean the source itself has no usable data. Only these read
 * "Source data unavailable". Every other failure, retryable or not, reads "Temporarily
 * unavailable": an internal processing failure is never presented as missing source data.
 */
export const SOURCE_ABSENT_CODES: ReadonlySet<string> = new Set([
  "historical_timing_missing",
  "no_usable_laps",
]);

/** The label for an error: "Source data unavailable" for a code in `SOURCE_ABSENT_CODES`, else temporary. */
export function errorLabel(error: Pick<TracksideError, "code"> | null | undefined): StatusLabel {
  return error && SOURCE_ABSENT_CODES.has(error.code) ? STATUS.source : STATUS.temporary;
}

/** The word a pane shows for its own state. It never carries a copied failure sentence. */
export function paneWord(status: PaneStatus, retryable = true): string {
  switch (status) {
    case "idle":
      return "Waiting";
    case "loading":
      return STATUS.loading;
    case "ready":
      return STATUS.available;
    case "limited":
      return STATUS.partial;
    case "error":
      return retryable ? STATUS.temporary : "Unavailable";
    case "unavailable":
    case "rejected":
      return "Unavailable";
  }
}

export type StatusAction = { kind: "retry"; pane: PaneName } | { kind: "free" };

export type StatusReport = {
  label: StatusLabel;
  tone: "notice" | "problem";
  /** The one sentence for this state, or null when the label says it all. */
  message: string | null;
  action: StatusAction | null;
};

const PART_NAMES = {
  reference: "circuit map",
  distance: "distance alignment",
  elapsed: "elapsed telemetry",
  zone: "corner measurements",
} as const;

type Part = keyof typeof PART_NAMES;
const PARTS: Part[] = ["reference", "distance", "elapsed", "zone"];

function listJoin(items: string[]): string {
  if (items.length <= 1) return items.join("");
  return `${items.slice(0, -1).join(", ")} and ${items[items.length - 1]}`;
}

/**
 * What the status area says about the workstation now, or null when there is nothing to say.
 * Priority: catalogue, session, comparison, then the parts of a comparison that did load.
 * A message appears here and nowhere else.
 */
export function statusReport(s: TracksideState): StatusReport | null {
  if (s.connection === "error") {
    const err = s.catalogue.error;
    return {
      label: errorLabel(err),
      tone: "problem",
      message: s.catalogue.message ?? "Trackside could not load its list of sessions.",
      action: err?.retryable ? { kind: "retry", pane: "catalogue" } : null,
    };
  }
  if (s.connection !== "connected") return null;

  const session = s.session;
  if (session.status === "loading") {
    return { label: jobLabel(s.job) ?? STATUS.loading, tone: "notice", message: null, action: null };
  }
  if (session.status === "unavailable") {
    // No error means the catalogue itself marks the session as having no source data.
    const label = session.error ? errorLabel(session.error) : STATUS.source;
    return { label, tone: "notice", message: session.message ?? session.error?.message ?? null, action: null };
  }
  if (session.status === "error") {
    const err = session.error;
    return {
      label: errorLabel(err),
      tone: "problem",
      message: session.message ?? err?.message ?? null,
      action: err?.retryable ? { kind: "retry", pane: "session" } : null,
    };
  }
  const comparison = s.comparison;
  if (comparison.status === "rejected" && !s.preferFree) {
    const official = s.selection?.mode === "official";
    return {
      label: STATUS.partial,
      tone: "notice",
      message: comparison.data?.reasons[0]?.message ?? comparison.message ?? null,
      action: official && s.session.data ? { kind: "free" } : null,
    };
  }
  if (comparison.status === "error") {
    const err = comparison.error;
    return {
      label: errorLabel(err),
      tone: "problem",
      message: comparison.message ?? err?.message ?? null,
      action: err?.retryable ? { kind: "retry", pane: "comparison" } : null,
    };
  }
  if (comparison.status === "unavailable") {
    return { label: errorLabel(comparison.error), tone: "notice", message: comparison.message, action: null };
  }

  if (comparison.status === "ready" || comparison.status === "limited") {
    const failedPart = PARTS.find((part) => {
      if (part === "zone" && s.zoneId === null) return false;
      return s[part].status === "error";
    });
    if (failedPart) {
      const err = s[failedPart].error;
      const hasElapsed = failedPart === "elapsed" && s.elapsed.data !== null;
      return {
        label: hasElapsed ? STATUS.partial : errorLabel(err),
        tone: hasElapsed ? "notice" : "problem",
        message: hasElapsed ? "Elapsed telemetry is available. Replay positions need a refresh." : err?.message ?? null,
        action: err?.retryable ? { kind: "retry", pane: failedPart } : null,
      };
    }
    const missing = PARTS.filter((part) => {
      if (part === "zone" && s.zoneId === null) return false;
      return s[part].status === "unavailable";
    });
    if (missing.length > 0) {
      return {
        label: STATUS.partial,
        tone: "notice",
        message: `Unavailable for this pair: ${listJoin(missing.map((part) => PART_NAMES[part]))}.`,
        action: null,
      };
    }
  }
  return session.status === "limited"
    ? { label: STATUS.partial, tone: "notice", message: session.message, action: null }
    : null;
}

/** How a role's distance axis was obtained, from `Comparison.alignment`. Unknown values read as unavailable. */
export type AlignmentKind = "research" | "approximate" | "speed_scaled" | "unavailable";

const APPROXIMATE: ReadonlySet<string> = new Set(["approximate", "speed_scaled"]);

/**
 * A short note when a role's alignment is approximate or speed-scaled, else null. Both roles:
 * "Approximate alignment". One role: "Approximate alignment, role A".
 */
export function alignmentNote(alignment: Comparison["alignment"] | null | undefined): string | null {
  if (!alignment) return null;
  const roles = (["A", "B"] as const).filter((role) => APPROXIMATE.has(alignment[role]));
  if (roles.length === 0) return null;
  if (roles.length === 2) return "Approximate alignment";
  return `Approximate alignment, role ${roles[0]}`;
}

/** True when the comparison has no distance axis for a role (elapsed time only). */
export function distanceUnavailable(alignment: Comparison["alignment"] | null | undefined): boolean {
  if (!alignment) return false;
  return alignment.A === "unavailable" && alignment.B === "unavailable";
}

/** Which battles were built from the provider classification, for the one short label. */
export const PROVIDER_CLASSIFICATION = "Provider classification";

export function derivationLabel(battle: SessionDetails["battles"][number]): string | null {
  return battle.derivation === "provider_fallback" ? PROVIDER_CLASSIFICATION : null;
}
