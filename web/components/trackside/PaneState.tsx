import type { ReactNode } from "react";

import { paneWord, STATUS } from "@/lib/trackside/status";
import type { Pane } from "@/lib/trackside/store";

import styles from "./PaneState.module.css";

type Props = {
  /** The pane this frame reflects: its status, stage label and error. */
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
 * One pane's loading, error, unavailable or unconnected state: a hairline frame with its own
 * short state word. Static (no spinner or shimmer), and always the same size as the instrument
 * that replaces it, so nothing jumps when data arrives.
 *
 * A failure or unavailability sentence is never repeated here: the workstation status area says it
 * once, and this frame shows only the state word ("Unavailable", "Temporarily unavailable").
 */
export function PaneState({ pane, title, idleText, readyText, variant = "plain", onRetry, children }: Props) {
  const { status } = pane;
  if ((status === "ready" || status === "limited") && children) return <>{children}</>;

  const retryable = pane.error?.retryable !== false;
  const word = paneWord(status, retryable);

  let message: string | null;
  switch (status) {
    case "idle":
      message = idleText;
      break;
    case "loading":
      // The running job's label ("Downloading telemetry"), unless it only repeats the state word.
      message = pane.message === STATUS.downloading || pane.message === STATUS.processing ? pane.message : null;
      break;
    case "ready":
    case "limited":
      message = readyText || `${title} is ready.`;
      break;
    default:
      message = null;
  }
  const canRetry = status === "error" && pane.error?.retryable === true && onRetry;

  return (
    <div className={styles.frame} data-variant={variant} data-status={status}>
      <p className={styles.stage}>{word}</p>
      {message && <p className={styles.message}>{message}</p>}
      {canRetry && (
        <button type="button" className={styles.retry} onClick={onRetry}>
          Retry
        </button>
      )}
    </div>
  );
}
