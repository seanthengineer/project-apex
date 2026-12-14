import type { RoleStyle } from "@/lib/trackside/identity/resolve";

import styles from "./RoleKey.module.css";

/**
 * The colour key for one role: a short line (dashed for a role that cannot be told apart by
 * colour) with its marker (circle for A, square for B). The official timing colour is drawn
 * unaltered; a porcelain halo sits beneath it when the style asks for an outline. The driver
 * code is always printed beside it by the caller.
 */
export function RoleKey({ style }: { style: RoleStyle | null }) {
  if (!style) return <span className={styles.empty} aria-hidden="true" />;
  const halo = "rgb(245 241 235 / 0.85)";
  const marker =
    style.marker === "circle" ? (
      <>
        {style.outline && <circle cx="14" cy="6" r="5.25" fill={halo} />}
        <circle cx="14" cy="6" r="3.75" fill={style.colour} />
      </>
    ) : (
      <>
        {style.outline && <rect x="8.75" y="0.75" width="10.5" height="10.5" fill={halo} />}
        <rect x="10.25" y="2.25" width="7.5" height="7.5" fill={style.colour} />
      </>
    );
  return (
    <svg className={styles.key} viewBox="0 0 28 12" width="28" height="12" aria-hidden="true" focusable="false">
      {style.outline && (
        <line x1="0" y1="6" x2="28" y2="6" stroke={halo} strokeWidth="5" strokeDasharray={style.dash === "dashed" ? "5 3" : undefined} />
      )}
      <line x1="0" y1="6" x2="28" y2="6" stroke={style.colour} strokeWidth="2" strokeDasharray={style.dash === "dashed" ? "5 3" : undefined} />
      {marker}
    </svg>
  );
}
