import type { Role, ZoneObservations } from "@/lib/trackside/contract";
import { UNAVAILABLE } from "@/lib/trackside/format";
import { isApproximate, pairReading } from "@/lib/trackside/observations";
import { ValueMark, reading } from "./EvidenceMark";
import { downstreamAtOffsets } from "./CornerInspector";
import type { PairView } from "./pair";
import styles from "./Observations.module.css";

const ROLES = ["A", "B"] as const;

/** Discrete supported stations, with reported ranges. No lines imply speeds between them. */
export function DownstreamChart({ data, pair }: { data: ZoneObservations; pair: PairView }) {
  const rows = downstreamAtOffsets(data);
  const points = rows.flatMap((row, index) => ROLES.flatMap((role) => {
    const m = row[role];
    if (!m || m.unit !== "km/h" || m.evidence_level === "unavailable") return [];
    const value = m.value;
    const low = m.range_low;
    const high = m.range_high;
    if (value === null && (low === null || high === null)) return [];
    return [{ index, role, value, low, high, approx: m.evidence_level === "exploratory" }];
  }));
  const values = points.flatMap(({ value, low, high }) => [value, low, high].filter((v): v is number => v !== null));
  const lo = Math.max(0, Math.floor(Math.min(...values) / 20) * 20);
  const hi = Math.max(lo + 20, Math.ceil(Math.max(...values) / 20) * 20);
  const y = (value: number) => 118 - (100 * (value - lo)) / (hi - lo);
  const x = (index: number) => 68 + index * 65;
  const code = (role: Role) => pair[role]?.identity.code ?? role;

  return (
    <>
      {points.length > 0 && (
        <svg className={styles.downstreamPlot} role="img" aria-label="Recorded downstream speed by exit offset in kilometres per hour. Values and ranges are listed below." viewBox="0 0 440 152">
          {[lo, (lo + hi) / 2, hi].map((n) => (
            <g key={n} className={styles.plotAxis}>
              <line x1="43" x2="423" y1={y(n)} y2={y(n)} />
              <text x="36" y={y(n)} textAnchor="end" dominantBaseline="central">{n}</text>
            </g>
          ))}
          {points.map(({ index, role, value, low, high, approx }) => {
            const cx = x(index) + (role === "A" ? -6 : 6);
            const colour = pair[role]?.style?.colour ?? "var(--porcelain)";
            return (
              <g key={`${index}:${role}`} fill={approx ? "none" : colour} stroke={colour}>
                {low !== null && high !== null && (
                  <path d={`M${cx - 4} ${y(low)}h8 M${cx} ${y(low)}V${y(high)} M${cx - 4} ${y(high)}h8`} fill="none" />
                )}
                {value !== null && (role === "A"
                  ? <circle cx={cx} cy={y(value)} r="4" />
                  : <rect x={cx - 4} y={y(value) - 4} width="8" height="8" />)}
              </g>
            );
          })}
          {rows.map(({ offsetM }, index) => (
            <text className={styles.plotLabel} key={offsetM} x={x(index)} y="142" textAnchor="middle">{offsetM} m</text>
          ))}
        </svg>
      )}
      <table className={styles.table}>
        <caption className="visually-hidden">Downstream speed at registered offsets from the zone exit.</caption>
        <thead><tr><th scope="col">From exit</th><th scope="col">{code("A")}</th><th scope="col">{code("B")}</th><th scope="col">A − B</th></tr></thead>
        <tbody>
          {rows.map(({ offsetM, A, B, pair }) => (
            <tr key={offsetM}><th scope="row">+{offsetM} m</th><td>{reading(A)}{isApproximate(A) && reading(A) !== UNAVAILABLE && <ValueMark level="exploratory" />}</td><td>{reading(B)}{isApproximate(B) && reading(B) !== UNAVAILABLE && <ValueMark level="exploratory" />}</td><td>{pairReading(pair).text}{pairReading(pair).kind === "exploratory" && <ValueMark level="exploratory" />}</td></tr>
          ))}
        </tbody>
      </table>
    </>
  );
}
