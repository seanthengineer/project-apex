import { NotOnHome } from "./NotOnHome";
import styles from "./SiteFooter.module.css";

/**
 * Site footer. On the homepage (Stage 2f) it is the attribution line alone,
 * small and centred, closing the page over the pinned car scene; the other
 * routes also show the build label.
 */
export function SiteFooter() {
  return (
    <footer className={styles.footer}>
      <div className={styles.inner}>
        <p>
          Project APEX. Independent engineering research using public Formula 1
          timing and telemetry via FastF1. Not affiliated with Formula 1 or the
          FIA.
        </p>
        <NotOnHome>
          <p className={styles.build}>Development build, M10 Stage 1</p>
        </NotOnHome>
      </div>
    </footer>
  );
}
