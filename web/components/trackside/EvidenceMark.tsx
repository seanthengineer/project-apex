import type { Measurement } from "@/lib/trackside/contract";
import { measurement, UNAVAILABLE } from "@/lib/trackside/format";
import { pairReading } from "@/lib/trackside/observations";
import styles from "./Observations.module.css";

export function EvidenceMark({ level }: { level: Measurement["evidence_level"] }) {
  return <span className={styles.evidence} data-level={level}>{level[0].toUpperCase() + level.slice(1)}</span>;
}

export function observationRange(record: Measurement): string | null {
  if (record.evidence_level === "unavailable" || record.range_low === null || record.range_high === null) return null;
  return `${measurement(record.range_low, record.unit, record.resolution)} to ${measurement(record.range_high, record.unit, record.resolution)}`;
}

export function reading(record: Measurement | null, pair = false): string {
  if (pair) return pairReading(record).text;
  if (!record || record.evidence_level === "unavailable") return UNAVAILABLE;
  if (record.evidence_level === "exploratory") return observationRange(record) ?? UNAVAILABLE;
  return measurement(record.value, record.unit, record.resolution);
}
