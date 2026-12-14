"use client";

import type { CSSProperties } from "react";

import type { Comparison, Lap, Role, TimingValue } from "@/lib/trackside/contract";
import { lapTime, sectorTime, signedMs } from "@/lib/trackside/format";
import { BURGUNDY, PORCELAIN, contrast } from "@/lib/trackside/identity/resolve";
import { useTrackside } from "@/lib/trackside/store";
import type { TracksideStore } from "@/lib/trackside/store";
import { durationLabel, timingProvenance } from "@/lib/trackside/workstation";
import type { Provenance } from "@/lib/trackside/workstation";

import type { PairView, RoleView } from "./pair";
import { PaneState } from "./PaneState";
import { RoleKey } from "./RoleKey";
import styles from "./TimingBoard.module.css";

const LARGE_TEXT_CONTRAST = 3;

/** Official qualifying timing for the pair. Differences are the backend's, A minus B. */
export function TimingBoard({ store, pair }: { store: TracksideStore; pair: PairView }) {
  const pane = useTrackside(store, (s) => s.comparison);
  const data = pane.data;

  if ((pane.status === "ready" || pane.status === "limited") && data && data.roles.A && data.roles.B) {
    return <Board data={data} pair={pair} />;
  }

  // A battle that cannot be compared shows only the pane's own state here; its reason is written
  // once, in the workstation status area.
  return (
    <section className={styles.board} data-state={pane.status}>
      <h2 className="visually-hidden">Official timing</h2>
      <PaneState
        pane={pane}
        title="Official timing"
        idleText="Official lap times and differences appear when a battle or two laps are chosen."
        onRetry={() => void store.retry("comparison")}
      />
    </section>
  );
}

function Board({ data, pair }: { data: Comparison; pair: PairView }) {
  const A = data.roles.A!;
  const B = data.roles.B!;
  const delta = data.timing_delta;
  const ranks = data.classification?.ranks;

  // One quiet caption per column; a value is marked only where its source differs from it.
  const sourceA = columnSource(A);
  const sourceB = columnSource(B);
  const marks = new Map<string, string>();
  for (const [role, source] of [[A, sourceA], [B, sourceB]] as const) {
    for (const v of [role.timing.lap, ...role.timing.sectors]) {
      const p = timingProvenance(v);
      if (p && p.source !== source?.source) marks.set(p.mark, p.description);
    }
  }
  const lapDelta = delta?.lap_ms ?? null;
  const direction =
    lapDelta === null || Math.round(lapDelta) === 0 ? "Level" : lapDelta < 0 ? "A faster" : "B faster";

  return (
    <section className={styles.board} data-state={data.status}>
      <h2 className="visually-hidden">Official timing</h2>
      {/* Keyed so a new comparison crossfades in (opacity only) instead of jumping. */}
      <div key={`${data.comparison_id}|${A.lap_id}|${B.lap_id}`} className={styles.fade}>
        <table className={styles.table}>
          <caption className="visually-hidden">
            Official lap and sector times in seconds, with the difference role A minus role B.
          </caption>
          <thead>
            <tr>
              <th scope="col" className={styles.corner}>
                <span className="visually-hidden">Measure</span>
              </th>
              <ColumnHead role="A" view={pair.A} rank={ranks?.A ?? null} source={sourceA} />
              <th scope="col" className={styles.deltaHead}>
                <span className={styles.deltaLabel}>
                  <span aria-hidden="true">Δ A − B</span>
                  <span className="visually-hidden">Difference, A minus B</span>
                </span>
              </th>
              <ColumnHead role="B" view={pair.B} rank={ranks?.B ?? null} source={sourceB} />
            </tr>
          </thead>
          <tbody>
            <tr className={styles.lapRow}>
              <th scope="row" className={styles.rowHead}>
                Lap
              </th>
              <TimeCell role="A" value={A.timing.lap} view={pair.A} column={sourceA} big span={telemetrySpan(pair.A)} />
              <td className={styles.deltaCell}>
                <span className={styles.deltaBig} data-unavailable={lapDelta === null ? true : undefined}>
                  {signedMs(lapDelta)}
                  {lapDelta !== null && <span className={styles.deltaUnit}>s</span>}
                </span>
                {lapDelta !== null && <span className={styles.direction}>{direction}</span>}
              </td>
              <TimeCell role="B" value={B.timing.lap} view={pair.B} column={sourceB} big span={telemetrySpan(pair.B)} />
            </tr>
            {[0, 1, 2].map((i) => (
              <tr key={i} className={styles.sectorRow}>
                <th scope="row" className={styles.rowHead}>{`S${i + 1}`}</th>
                <TimeCell role="A" value={A.timing.sectors[i]} view={pair.A} column={sourceA} sector />
                <td className={styles.deltaCell}>
                  <span className={styles.deltaSmall}>{signedMs(delta?.sector_ms[i] ?? null)}</span>
                </td>
                <TimeCell role="B" value={B.timing.sectors[i]} view={pair.B} column={sourceB} sector />
              </tr>
            ))}
          </tbody>
        </table>
        <p className={styles.note}>
          Seconds. Δ is A minus B: negative means A is faster.
          {[...marks].map(([mark, description]) => (
            <span key={mark}>
              {" "}
              <b className={styles.legendMark}>{mark}</b> {description}.
            </span>
          ))}
        </p>
        {data.status === "limited" && data.reasons.length > 0 && (
          <details className={styles.note}>
            <summary className={styles.limited}>Timing and coverage notes</summary>
            <ul className={styles.reasons}>
              {data.reasons.map((r) => <li key={r.code}>{r.message}</li>)}
            </ul>
          </details>
        )}
      </div>
    </section>
  );
}

/**
 * The source that stands for a role's column: the lap time's source, else the first available
 * sector's. It is not a majority vote: a value whose source differs from it carries a mark.
 */
function columnSource(lap: Lap): Provenance | null {
  for (const v of [lap.timing.lap, ...lap.timing.sectors]) {
    const p = timingProvenance(v);
    if (p) return p;
  }
  return null;
}

function ColumnHead({
  role,
  view,
  rank,
  source,
}: {
  role: Role;
  view: RoleView | null;
  rank: number | null;
  source: Provenance | null;
}) {
  return (
    <th scope="col" className={styles.colHead} data-role={role}>
      <span className={styles.colHeadInner}>
        <RoleKey style={view?.style ?? null} />
        <span className={styles.colCode}>
          <span className="visually-hidden">{`Role ${role}, `}</span>
          {view?.identity.code ?? role}
        </span>
        {rank !== null && <span className={styles.rank}>{`P${rank}`}</span>}
      </span>
      {source && (
        <span className={styles.caption} data-testid={`column-source-${role}`}>
          {source.caption}
        </span>
      )}
    </th>
  );
}

/**
 * The span the car samples cover, for a lap with no official lap time. It is never called a lap
 * time. Null when the lap has a provider lap time or no duration is known.
 */
function telemetrySpan(view: RoleView | null): string | null {
  const d = view?.duration;
  if (!d || d.basis !== "telemetry_coverage" || view?.lap.timing.lap.value_ms != null) return null;
  return `${durationLabel(d.basis)} ${lapTime(d.value_ms)}`;
}

function TimeCell({
  role,
  value,
  view,
  column,
  big = false,
  sector = false,
  span = null,
}: {
  role: Role;
  value: TimingValue;
  view: RoleView | null;
  /** The column's shared source: only a value that differs from it carries a visible mark. */
  column: Provenance | null;
  big?: boolean;
  sector?: boolean;
  /** "Telemetry span 1:23.456", shown under an unavailable lap time. */
  span?: string | null;
}) {
  const text = sector ? sectorTime(value.value_ms) : lapTime(value.value_ms);
  const unavailable = value.value_ms === null;
  const provenance = timingProvenance(value);
  const timing = view?.style?.colour ?? view?.identity.timingColour;
  // The official colour is never altered: a numeral too dark for the burgundy stays porcelain
  // and the colour key carries the identity instead.
  const coloured = big && timing !== undefined && contrast(timing, BURGUNDY) >= LARGE_TEXT_CONTRAST;
  const vars = { "--timing": coloured ? timing : PORCELAIN } as CSSProperties;
  return (
    <td className={styles.timeCell} data-role={role} data-size={big ? "big" : "small"} style={vars}>
      <span className={styles.timeInner}>
        <span className={big ? styles.timeBig : styles.timeSmall} data-unavailable={unavailable ? "true" : undefined}>
          {text}
        </span>
        {provenance && provenance.source !== column?.source && (
          <span className={styles.mark} data-source={value.source} aria-hidden="true" title={provenance.description}>
            {provenance.mark}
          </span>
        )}
        {span && (
          <span className={styles.span} data-testid={`telemetry-span-${role}`}>
            {span}
          </span>
        )}
        {/* Every value keeps its full description for assistive technology. */}
        {provenance && (
          <span className="visually-hidden" data-provenance={value.source}>
            {` (${provenance.description})`}
          </span>
        )}
      </span>
    </td>
  );
}
