/**
 * Marks unfinished surfaces honestly, so nothing reads as a finished
 * feature or as real data. `stage` records the internal M10 build stage
 * that delivers the surface; it is not shown to visitors.
 */

import styles from "./BuildNote.module.css";

interface BuildNoteProps {
  stage: number;
  children: React.ReactNode;
}

export function BuildNote({ children }: BuildNoteProps) {
  return (
    <p className={styles.note}>
      <span className={styles.tag}>In development</span>
      <span>{children}</span>
    </p>
  );
}
