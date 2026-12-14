"use client";

import type { CSSProperties } from "react";

import type { Comparison, Role, TimingValue } from "@/lib/trackside/contract";
import { lapTime, sectorTime, signedMs, UNAVAILABLE } from "@/lib/trackside/format";
import { GROUND, PORCELAIN, contrast } from "@/lib/trackside/identity/resolve";
import { useTrackside } from "@/lib/trackside/store";
import type { TracksideStore } from "@/lib/trackside/store";
import { sectorResult, type SectorResult } from "@/lib/trackside/workstation";

import type { PairView, RoleView } from "./pair";
import { PaneState } from "./PaneState";
import { RoleKey } from "./RoleKey";
import styles from "./TimingBoard.module.css";

const LARGE_TEXT_CONTRAST = 3;
const DASH = "–";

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

  const reportedDelta = delta?.lap_ms ?? null;
  const lapDelta = lapTime(A.timing.lap.value_ms) !== UNAVAILABLE && lapTime(B.timing.lap.value_ms) !== UNAVAILABLE
    && Number.isFinite(reportedDelta) ? reportedDelta : null;
  const direction =
    lapDelta === null || Math.round(lapDelta) === 0 ? "Level" : lapDelta < 0 ? "A faster" : "B faster";
  const faster = lapDelta === null || Math.round(lapDelta) === 0 ? null : pair[lapDelta < 0 ? "A" : "B"]?.identity.code;

  return (
    <section className={styles.board} data-state={data.status}>
      <h2 className="visually-hidden">Official timing</h2>
      {/* Keyed so a new comparison crossfades in (opacity only) instead of jumping. */}
      <div key={`${data.comparison_id}|${A.lap_id}|${B.lap_id}`} className={styles.fade}>
        <table className={styles.table} role="table">
          <caption className="visually-hidden">
            Official lap and sector times in seconds, with the difference role A minus role B.
          </caption>
          <thead role="rowgroup">
            <tr role="row">
              <th scope="col" className={styles.corner}>
                <span className="visually-hidden">Measure</span>
              </th>
              <ColumnHead role="A" view={pair.A} rank={ranks?.A ?? null} />
              <th scope="col">
                <span className="visually-hidden">Difference, A minus B</span>
              </th>
              <ColumnHead role="B" view={pair.B} rank={ranks?.B ?? null} />
            </tr>
          </thead>
          <tbody role="rowgroup">
            <tr className={styles.lapRow} role="row">
              <th scope="row" className={styles.rowHead} role="rowheader">
                Lap
              </th>
              <TimeCell role="A" value={A.timing.lap} constructorColour={pair.A?.identity.identityColour} span={telemetrySpan(pair.A)} />
              <td className={styles.deltaCell} role="cell">
                <span className={styles.deltaBig} data-unavailable={lapDelta === null ? true : undefined}>
                  {lapDelta === null ? DASH : signedMs(lapDelta)}
                  {lapDelta !== null && <span className={styles.deltaUnit}>s</span>}
                </span>
                {lapDelta !== null && <span className={styles.direction} title={faster ? `${faster} (${direction})` : direction}>{faster ? `${faster} faster` : direction}</span>}
              </td>
              <TimeCell role="B" value={B.timing.lap} constructorColour={pair.B?.identity.identityColour} span={telemetrySpan(pair.B)} />
            </tr>
            {([0, 1, 2] as const).map((i) => {
              const a = A.timing.sectors[i];
              const b = B.timing.sectors[i];
              const difference = sectorTime(a.value_ms) !== UNAVAILABLE && sectorTime(b.value_ms) !== UNAVAILABLE
                ? signedMs(delta?.sector_ms[i] ?? null) : UNAVAILABLE;
              return <tr key={i} className={styles.sectorRow} role="row">
                <th scope="row" role="rowheader" className={styles.rowHead}>{`S${i + 1}`}</th>
                <TimeCell role="A" value={a} sector result={sectorResult(a.value_ms, b.value_ms)} />
                <td className={styles.deltaCell} role="cell">
                  <span className={styles.deltaSmall}>{difference === UNAVAILABLE ? DASH : difference}</span>
                </td>
                <TimeCell role="B" value={b} sector result={sectorResult(b.value_ms, a.value_ms)} />
              </tr>;
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function ColumnHead({ role, view, rank }: { role: Role; view: RoleView | null; rank: number | null }) {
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
  return `Recorded span ${lapTime(d.value_ms)}`;
}

function TimeCell({
  role,
  value,
  constructorColour,
  sector = false,
  result,
  span = null,
}: {
  role: Role;
  value: TimingValue;
  constructorColour?: string;
  sector?: boolean;
  result?: SectorResult;
  span?: string | null;
}) {
  const text = sector ? sectorTime(value.value_ms) : lapTime(value.value_ms);
  const unavailable = text === UNAVAILABLE;
  const timing = constructorColour ?? PORCELAIN;
  const needsLift = !sector && contrast(timing, GROUND) < LARGE_TEXT_CONTRAST;
  const vars = sector ? undefined : { "--timing": timing } as CSSProperties;
  return (
    <td className={styles.timeCell} role="cell" aria-label={unavailable && !span ? UNAVAILABLE : undefined}
      data-role={role} data-size={sector ? "small" : "big"} style={vars}>
      <span className={styles.timeInner}>
        <span className={sector ? styles.timeSmall : styles.timeBig} data-result={result}
          data-low-contrast={needsLift || undefined} data-unavailable={unavailable || undefined}>
          {unavailable ? DASH : text}
        </span>
        {result && <span className="visually-hidden">{` (${result})`}</span>}
        {span && (
          <span className={styles.span} data-testid={`telemetry-span-${role}`}>
            {span}
          </span>
        )}
      </span>
    </td>
  );
}
