/**
 * Marks unfinished surfaces honestly, so nothing reads as a finished
 * feature or as real data. `stage` records the internal M10 build stage
 * that delivers the surface; it is not shown to visitors.
 */

import styles from "./BuildNote.module.css";

interface BuildNoteProps {
  stage: number;
  /** Label for the note; "In development" unless the surface is not unfinished. */
  tag?: string;
  children: React.ReactNode;
}

export function BuildNote({ children, tag = "In development" }: BuildNoteProps) {
  return (
    <p className={styles.note}>
      <span className={styles.tag}>{tag}</span>
      <span>{children}</span>
    </p>
  );
}
