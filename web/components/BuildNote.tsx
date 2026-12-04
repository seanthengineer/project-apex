/**
 * Marks provisional surfaces honestly during the staged M10 build.
 * Every instance names what is not built yet and which stage delivers it,
 * so nothing reads as a finished feature or as real data.
 */

import styles from "./BuildNote.module.css";

interface BuildNoteProps {
  stage: number;
  children: React.ReactNode;
}

export function BuildNote({ stage, children }: BuildNoteProps) {
  return (
    <p className={styles.note}>
      <span className={styles.tag}>Stage {stage}</span>
      <span>{children}</span>
    </p>
  );
}
