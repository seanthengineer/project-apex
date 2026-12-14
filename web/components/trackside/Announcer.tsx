"use client";

import { jobLabel, statusReport } from "@/lib/trackside/status";
import { useTrackside } from "@/lib/trackside/store";
import type { TracksideStore } from "@/lib/trackside/store";
import { stageMessage } from "@/lib/trackside/workstation";

/**
 * A polite live region that reads the current stage ("Processing comparison", "Comparison
 * ready.", an error). Visually hidden: the panes and the status area show the same words.
 */
export function Announcer({ store }: { store: TracksideStore }) {
  const state = useTrackside(store, (s) => s);
  const { connection, session, comparison, job } = state;
  const report = statusReport(state);
  // Only a job that is still working has a stage worth announcing, in the status vocabulary
  // ("Downloading telemetry"), never the backend's sentence.
  const jobMessage = job && (job.state === "queued" || job.state === "running") ? jobLabel(job) : null;
  const general = stageMessage({
    connection,
    catalogueMessage: connection === "error" ? report?.message ?? null : null,
    sessionStatus: session.status,
    sessionMessage: session.status === "error" || session.status === "unavailable" ? report?.message ?? null : null,
    comparisonStatus: comparison.status,
    comparisonMessage: comparison.status === "rejected" || comparison.status === "error" || comparison.status === "unavailable"
      ? report?.message ?? null : null,
    jobMessage,
  });
  const partFailure = (comparison.status === "ready" || comparison.status === "limited") && report?.action?.kind === "retry";
  const text = partFailure ? report.message ?? general : general;
  return (
    <div className="visually-hidden" role="status" aria-live="polite" aria-atomic="true" data-testid="announcer">
      {text}
    </div>
  );
}
