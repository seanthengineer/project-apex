import styles from "./home.module.css";

const ZONES_X = ["1", "2", "3", "4", "5", "6", "7", "8"];
const ZONES_Y = ["A", "B", "C", "D", "E"];

/**
 * The drafting sheet that returns over the resting car when the research
 * statement takes the screen (M10 Stage 2f). Decorative drafting conventions
 * only: grid paper, a sheet border with zone references, centre lines, one
 * construction arc (the corner arc of the APEX mark) with its centre mark, and
 * a detail balloon. No dimension carries a value: nothing here is a
 * measurement of this car or of any other. Its opacity and drawing follow --q
 * (HomeHero); it is hidden while --q is 0, so it costs nothing above the fold.
 */
export function Blueprint() {
  return (
    <div className={styles.blueprint} aria-hidden="true" data-testid="home-blueprint">
      <div className={styles.paper} />
      <div className={styles.sheet}>
        <span className={styles.zonesX}>
          {ZONES_X.map((z) => (
            <span key={z}>{z}</span>
          ))}
        </span>
        <span className={styles.zonesY}>
          {ZONES_Y.map((z) => (
            <span key={z}>{z}</span>
          ))}
        </span>
      </div>
      <svg className={styles.draft} viewBox="0 0 1600 1000" focusable="false">
        {/* Centre lines (long dash, dot): the construction axes of the arc. */}
        <g data-d="axis">
          <path d="M700 690H1560" />
          <path d="M1150 250V940" />
        </g>
        {/* The corner arc of the APEX mark, set out from its centre. */}
        <g data-d="draw">
          <path pathLength={1} d="M780 690A370 370 0 0 1 1520 690" />
          <path pathLength={1} d="M880 690A270 270 0 0 1 1420 690" />
          <path pathLength={1} d="M1150 690L888 428" />
          <path pathLength={1} d="M1150 690L1412 428" />
        </g>
        <g data-d="mark">
          <circle cx="1150" cy="690" r="9" />
          <path d="M1128 690H1172M1150 668V712" />
        </g>
        {/* Detail balloon: this close-up is a detail view of the whole car. */}
        <g data-d="balloon">
          <path pathLength={1} d="M1295 352L1360 290H1440" />
          <circle cx="1466" cy="290" r="26" />
          <text x="1466" y="298" textAnchor="middle">
            A
          </text>
        </g>
      </svg>
    </div>
  );
}
