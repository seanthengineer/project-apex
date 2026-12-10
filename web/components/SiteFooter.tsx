import styles from "./SiteFooter.module.css";

/**
 * Site footer: the attribution line alone, small and centred.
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
      </div>
    </footer>
  );
}
