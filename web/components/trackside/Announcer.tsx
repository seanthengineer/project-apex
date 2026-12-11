"use client";

import { jobLabel } from "@/lib/trackside/status";
import { useTrackside } from "@/lib/trackside/store";
import type { TracksideStore } from "@/lib/trackside/store";
import { stageMessage } from "@/lib/trackside/workstation";

/**
 * A polite live region that reads the current stage ("Processing comparison", "Comparison
 * ready.", an error). Visually hidden: the panes and the status area show the same words.
 */
export function Announcer({ store }: { store: TracksideStore }) {
  const connection = useTrackside(store, (s) => s.connection);
  const catalogueMessage = useTrackside(store, (s) => s.catalogue.message);
  const sessionStatus = useTrackside(store, (s) => s.session.status);
  const sessionMessage = useTrackside(store, (s) => s.session.message);
  const comparisonStatus = useTrackside(store, (s) => s.comparison.status);
  const comparisonMessage = useTrackside(store, (s) => s.comparison.message);
  // Only a job that is still working has a stage worth announcing, in the status vocabulary
  // ("Downloading telemetry"), never the backend's sentence.
  const jobMessage = useTrackside(store, (s) =>
    s.job && (s.job.state === "queued" || s.job.state === "running") ? jobLabel(s.job) : null,
  );
  const text = stageMessage({
    connection,
    catalogueMessage,
    sessionStatus,
    sessionMessage,
    comparisonStatus,
    comparisonMessage,
    jobMessage,
  });
  return (
    <div className="visually-hidden" role="status" aria-live="polite" aria-atomic="true" data-testid="announcer">
      {text}
    </div>
  );
}
