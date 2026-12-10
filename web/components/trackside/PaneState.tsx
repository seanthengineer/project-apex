import type { ReactNode } from "react";

import type { Pane, PaneStatus } from "@/lib/trackside/store";

import styles from "./PaneState.module.css";

const STAGE_WORD: Record<PaneStatus, string> = {
  idle: "Waiting",
  loading: "Loading",
  ready: "Ready",
  limited: "Limited",
  unavailable: "Unavailable",
  rejected: "Not comparable",
  error: "Could not load",
};

type Props = {
  /** The pane this frame reflects: its status, stage message and error. */
  pane: Pick<Pane<unknown>, "status" | "message" | "error">;
  /** Plain name of what the pane will show, used in default messages. */
  title: string;
  /** Shown while nothing has been asked for. */
  idleText: string;
  /** Shown once the pane is ready and no instrument has replaced this placeholder yet. */
  readyText?: string;
  /** Instrument-face (recessed well) or plain (directly on the burgundy). */
  variant?: "well" | "plain";
  onRetry?: () => void;
  /** An instrument that replaces the placeholder once the pane has data. */
  children?: ReactNode;
};

/**
 * One pane's loading, error, unavailable or unconnected state: a hairline frame with a stage
 * message. Static (no spinner or shimmer), and always the same size as the instrument that
 * replaces it, so nothing jumps when data arrives.
 */
export function PaneState({ pane, title, idleText, readyText, variant = "plain", onRetry, children }: Props) {
  const { status } = pane;
  if ((status === "ready" || status === "limited") && children) return <>{children}</>;

  let message: string;
  switch (status) {
    case "idle":
      message = idleText;
      break;
    case "loading":
      message = pane.message ?? `Loading ${title.toLowerCase()}.`;
      break;
    case "ready":
    case "limited":
      message = (status === "limited" && pane.message) || readyText || `${title} is ready.`;
      break;
    default:
      message = pane.message ?? pane.error?.message ?? "Unavailable.";
  }
  const canRetry = status === "error" && pane.error?.retryable === true && onRetry;

  return (
    <div className={styles.frame} data-variant={variant} data-status={status}>
      <p className={styles.stage}>{STAGE_WORD[status]}</p>
      <p className={styles.message}>{message}</p>
      {canRetry && (
        <button type="button" className={styles.retry} onClick={onRetry}>
          Retry
        </button>
      )}
    </div>
  );
}
