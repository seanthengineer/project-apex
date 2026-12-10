import styles from "./CarStage.module.css";

/**
 * Provisional car stage for M10 Stage 1.
 *
 * Reserves the landing composition for the 2026-generation carbon-fibre
 * car built in Stage 2. It deliberately draws no car outline and no
 * dimensions: only the drafting frame (registration marks, ground datum,
 * centreline) the real scene will sit in. Nothing here is a vehicle claim.
 */
export function CarStage() {
  return (
    <figure className={styles.stage} aria-labelledby="car-stage-caption">
      <svg
        className={styles.frame}
        viewBox="0 0 1200 420"
        preserveAspectRatio="none"
        aria-hidden="true"
        focusable="false"
      >
        {/* Upper registration marks (the cards occupy the lower corners) */}
        <g className={styles.reg}>
          <path d="M24 64 V24 H64" />
          <path d="M1136 24 H1176 V64" />
        </g>
        {/* Ground datum and centreline */}
        <path className={styles.datum} d="M0 318 H1200" />
        <path className={styles.centre} d="M600 40 V380" />
        {/* Datum ticks at tenths of the frame */}
        <g className={styles.ticks}>
          {Array.from({ length: 11 }, (_, i) => (
            <path key={i} d={`M${120 + i * 96} 318 V${i % 5 === 0 ? 332 : 326}`} />
          ))}
        </g>
      </svg>

      <div className={styles.label}>
        <p className={styles.labelTitle}>Car scene in development</p>
        <p className={styles.labelBody}>
          The 2026-generation carbon-fibre car and its entrance are built in
          Stage 2. This frame holds its place.
        </p>
      </div>

      <figcaption id="car-stage-caption" className="visually-hidden">
        Provisional placeholder for the landing car scene. No car is shown yet.
      </figcaption>
    </figure>
  );
}
