import {
  ARC_CIRCLE,
  ARC_X0,
  ARC_X1,
  TERMINAL_PATH,
  arcThickness,
  arcY,
  polygonPath,
  type Point,
} from "@/lab/mark/geometry";
import styles from "./gallery.module.css";

/**
 * The card's drawing: the corner arc of the APEX mark, set out as a drafting
 * construction. The full arc is a dashed guide with three radii running down
 * towards its distant centre; every chapter has a station tick along it; the
 * blade is drawn as far as this chapter has taken the research (f in [0, 1]).
 * M01 draws the hairline start; the latest chapter completes the blade and
 * its amber terminal. All geometry is the mark's own (reference logo pixel
 * frame); nothing here is measured data.
 */

const { cx, cy, r } = ARC_CIRCLE;
const angle = (x: number) => Math.atan2(arcY(x) - cy, x - cx);
const A0 = angle(ARC_X0);
const A1 = angle(ARC_X1);
const BOTTOM = 268;

const onArc = (f: number, rr: number = r): Point => {
  const a = A0 + (A1 - A0) * f;
  return [cx + rr * Math.cos(a), cy + rr * Math.sin(a)];
};
const f1 = (v: number) => v.toFixed(1);

function bladeTo(f: number, n = 40): string {
  const outer: Point[] = [];
  const inner: Point[] = [];
  for (let i = 0; i <= n; i++) {
    const u = (f * i) / n;
    const half = arcThickness(u) / 2;
    outer.push(onArc(u, r + half));
    inner.push(onArc(u, r - half));
  }
  return polygonPath([...outer, ...inner.reverse()]);
}

/** A radius from the arc at f down towards the centre, cut at the drawing's lower edge. */
function radius(f: number): string {
  const [x, y] = onArc(f);
  const t = (BOTTOM - y) / (cy - y);
  return `M${f1(x)} ${f1(y)}L${f1(x + (cx - x) * t)} ${BOTTOM}`;
}

function tick(f: number, len: number): string {
  const [x0, y0] = onArc(f, r - len / 2);
  const [x1, y1] = onArc(f, r + len / 2);
  return `M${f1(x0)} ${f1(y0)}L${f1(x1)} ${f1(y1)}`;
}

const GUIDE = `M${ARC_X0 - 50} ${f1(arcY(ARC_X0 - 50))}A${r} ${r} 0 0 1 ${ARC_X1 + 36} ${f1(arcY(ARC_X1 + 36))}`;
const CREST_F = (Math.atan2(-1, 0) - A0) / (A1 - A0);

export function CardArc({ f, stations, terminal = false }: { f: number; stations: number[]; terminal?: boolean }) {
  const [ex, ey] = onArc(f);
  return (
    <svg
      className={styles.cardArc}
      viewBox={`92 48 430 ${BOTTOM - 48}`}
      preserveAspectRatio="xMidYMid meet"
      aria-hidden="true"
      focusable="false"
    >
      <g className={styles.cardArcGuide}>
        <path d={GUIDE} />
        <path d={radius(0)} />
        <path d={radius(1)} />
      </g>
      <path className={styles.cardArcAxis} d={radius(CREST_F)} />
      {stations.map((sf) => (
        <path
          key={sf}
          className={styles.cardArcTick}
          data-passed={sf <= f + 1e-6 || undefined}
          d={tick(sf, sf <= f + 1e-6 ? 12 : 8)}
        />
      ))}
      <path className={styles.cardArcBlade} d={bladeTo(f)} />
      {terminal ? (
        <path className={styles.cardArcTerminal} d={TERMINAL_PATH} />
      ) : (
        <>
          <circle className={styles.cardArcRing} cx={ex} cy={ey} r={10} />
          <circle className={styles.cardArcNode} cx={ex} cy={ey} r={4.2} />
        </>
      )}
    </svg>
  );
}
