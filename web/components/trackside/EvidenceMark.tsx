import type { Measurement } from "@/lib/trackside/contract";
import { measurement } from "@/lib/trackside/format";
import { APPROXIMATE_MARK, recordReading } from "@/lib/trackside/observations";
import styles from "./Observations.module.css";

/** The full evidence level, as the technical detail names it. */
export function EvidenceMark({ level }: { level: Measurement["evidence_level"] }) {
  return <span className={styles.evidence} data-level={level}>{level[0].toUpperCase() + level.slice(1)}</span>;
}

/**
 * The quiet mark beside a value in the tables. A measured value carries none. An approximate
 * (exploratory) one reads "Approx."; a supported one keeps its own word. Not a warning block.
 */
export function ValueMark({ level }: { level: Measurement["evidence_level"] | null | undefined }) {
  if (!level || level === "measured" || level === "unavailable") return null;
  const text = level === "exploratory" ? APPROXIMATE_MARK : level[0].toUpperCase() + level.slice(1);
  return <span className={styles.evidence} data-level={level}>{text}</span>;
}

export function observationRange(record: Measurement): string | null {
  if (record.evidence_level === "unavailable" || record.range_low === null || record.range_high === null) return null;
  return `${measurement(record.range_low, record.unit, record.resolution)} to ${measurement(record.range_high, record.unit, record.resolution)}`;
}

export { recordReading as reading };
