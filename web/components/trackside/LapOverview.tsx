"use client";

import type { ReactNode } from "react";

import type { Comparison, Lap, Role } from "@/lib/trackside/contract";
import { UNAVAILABLE, lapTime, sectorTime, signedMs } from "@/lib/trackside/format";
import { useTrackside } from "@/lib/trackside/store";
import type { TracksideStore } from "@/lib/trackside/store";
import { compoundName, lapsText, speedText } from "@/lib/trackside/workstation";

import type { PairView } from "./pair";
import { PaneState } from "./PaneState";
import { RoleKey } from "./RoleKey";
import styles from "./LapOverview.module.css";

export type SampledSpeeds = { A: number | null; B: number | null; pending: boolean };

function code(pair: PairView, role: Role): string {
  return pair[role]?.identity.code ?? role;
}

function notes(list: string[]): string {
  return list.length ? list.join("; ") : "None reported";
}

function lapAndSegment(lap: Lap): string {
  return `${lap.lap_number} · ${lap.segment ?? UNAVAILABLE}`;
}

function tyre(lap: Lap): string {
  const compound = compoundName(lap.context.tyre_compound);
  const age = lap.context.tyre_life_laps;
  if (compound && age !== null) return `${compound}, ${lapsText(age)}`;
  if (compound) return compound;
  if (age !== null) return lapsText(age);
  return UNAVAILABLE;
}

/**
 * Lap overview for the pair: official times with the backend's differences, then the context the
 * provider recorded for each lap. Values the provider did not record read "Unavailable", never
 * zero. The highest sampled speed is shown only where the distance series covers the whole lap.
 */
export function LapOverview({
  store,
  pair,
  speeds,
}: {
  store: TracksideStore;
  pair: PairView;
  speeds: SampledSpeeds;
}) {
  const pane = useTrackside(store, (s) => s.comparison);
  const data = pane.data;
  const A = data?.roles.A ?? null;
  const B = data?.roles.B ?? null;

  if ((pane.status !== "ready" && pane.status !== "limited") || !data || !A || !B) {
    return (
      <PaneState
        pane={pane.status === "rejected" ? { ...pane, message: "No laps to show for this battle." } : pane}
        title="Lap overview"
        idleText="Lap times, tyres and conditions appear when a battle or two laps are chosen."
        onRetry={() => void store.retry("comparison")}
      />
    );
  }

  return <Overview data={data} A={A} B={B} pair={pair} speeds={speeds} />;
}

function Overview({
  data,
  A,
  B,
  pair,
  speeds,
}: {
  data: Comparison;
  A: Lap;
  B: Lap;
  pair: PairView;
  speeds: SampledSpeeds;
}) {
  const delta = data.timing_delta;
  const a = code(pair, "A");
  const b = code(pair, "B");
  const speed = (v: number | null) => (v === null && speeds.pending ? "Loading" : speedText(v));

  return (
    <div key={`${data.comparison_id}|${A.lap_id}|${B.lap_id}`} className={styles.overview}>
      <table className={styles.times}>
        <caption className="visually-hidden">Lap and sector times in seconds, with the difference A minus B.</caption>
        <thead>
          <tr>
            <td />
            <th scope="col">
              <span className={styles.head}>
                {a}
                <RoleKey style={pair.A?.style ?? null} />
              </span>
            </th>
            <th scope="col">
              <span aria-hidden="true">Δ</span>
              <span className="visually-hidden">Difference, A minus B</span>
            </th>
            <th scope="col">
              <span className={styles.head}>
                {b}
                <RoleKey style={pair.B?.style ?? null} />
              </span>
            </th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row">Lap</th>
            <Num v={lapTime(A.timing.lap.value_ms)} />
            <Num v={signedMs(delta?.lap_ms ?? null)} strong />
            <Num v={lapTime(B.timing.lap.value_ms)} />
          </tr>
          {[0, 1, 2].map((i) => (
            <tr key={i}>
              <th scope="row">{`S${i + 1}`}</th>
              <Num v={sectorTime(A.timing.sectors[i].value_ms)} />
              <Num v={signedMs(delta?.sector_ms[i] ?? null)} strong />
              <Num v={sectorTime(B.timing.sectors[i].value_ms)} />
            </tr>
          ))}
        </tbody>
      </table>

      <table className={styles.facts}>
        <caption className="visually-hidden">Lap context recorded by the provider.</caption>
        <thead className="visually-hidden">
          <tr>
            <th scope="col">Measure</th>
            <th scope="col">{a}</th>
            <th scope="col">{b}</th>
          </tr>
        </thead>
        <tbody>
          <Fact label="Highest sampled speed (car feed)" a={speed(speeds.A)} b={speed(speeds.B)} />
          <Fact label="Tyre" a={tyre(A)} b={tyre(B)} />
          <Fact label="Lap, segment" a={lapAndSegment(A)} b={lapAndSegment(B)} />
          <Fact label="Track status" a={A.context.track_status ?? UNAVAILABLE} b={B.context.track_status ?? UNAVAILABLE} />
          <Fact label="Flag notes" a={notes(A.context.flag_notes)} b={notes(B.context.flag_notes)} wide />
          <Fact label="Conditions" a={notes(A.context.condition_notes)} b={notes(B.context.condition_notes)} wide />
        </tbody>
      </table>
    </div>
  );
}

function Num({ v, strong = false }: { v: string; strong?: boolean }): ReactNode {
  return (
    <td className={strong ? styles.strong : styles.num} data-unavailable={v === UNAVAILABLE ? "true" : undefined}>
      {v}
    </td>
  );
}

function Fact({ label, a, b, wide = false }: { label: string; a: string; b: string; wide?: boolean }) {
  return (
    <tr data-wide={wide ? "true" : undefined}>
      <th scope="row">{label}</th>
      <td data-unavailable={a === UNAVAILABLE ? "true" : undefined}>{a}</td>
      <td data-unavailable={b === UNAVAILABLE ? "true" : undefined}>{b}</td>
    </tr>
  );
}
