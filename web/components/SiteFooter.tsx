import styles from "./SiteFooter.module.css";
import { BackgroundMotion } from "./Environment";

/**
 * Site attribution and the persistent background-motion preference.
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
        <BackgroundMotion />
      </div>
    </footer>
  );
}
