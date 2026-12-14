"use client";

import { useTrackside } from "@/lib/trackside/store";
import type { TracksideStore } from "@/lib/trackside/store";

import styles from "./SyntheticLabel.module.css";

/**
 * Persistent and visible whenever any loaded payload carries provenance.data_kind "synthetic".
 * Synthetic data is for development only: it must never be mistaken for a real session.
 */
export function SyntheticLabel({ store }: { store: TracksideStore }) {
  const synthetic = useTrackside(store, (s) => s.synthetic);
  if (!synthetic) return null;
  return (
    <p className={styles.label} data-testid="synthetic-label">
      Synthetic development data
    </p>
  );
}
