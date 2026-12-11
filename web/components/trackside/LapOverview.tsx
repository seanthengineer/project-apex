"use client";

import type { Comparison, Lap, Role, SessionDetails } from "@/lib/trackside/contract";
import { UNAVAILABLE } from "@/lib/trackside/format";
import { derivationLabel } from "@/lib/trackside/status";
import { useTrackside } from "@/lib/trackside/store";
import type { TracksideStore } from "@/lib/trackside/store";
import {
  COVERAGE_END_TOLERANCE_M,
  battleLabel,
  compoundName,
  lapsText,
  speedText,
  trackStatusLabel,
  verificationText,
} from "@/lib/trackside/workstation";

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

function rank(data: Comparison, role: Role): string {
  const n = data.classification?.ranks[role] ?? null;
  return n === null ? UNAVAILABLE : `P${n}`;
}

function battleOf(data: Comparison, details: SessionDetails | null) {
  return data.mode === "free" ? undefined : details?.battles.find((b) => b.battle_id === data.battle_id);
}

function battleText(data: Comparison, details: SessionDetails | null): string {
  if (data.mode === "free") return "Free comparison";
  const battle = battleOf(data, details);
  return battle ? battleLabel(battle) : UNAVAILABLE;
}

/** The one short caption under the battle: how it was derived, else how its classification was verified. */
function battleCaption(data: Comparison, details: SessionDetails | null): string {
  const battle = battleOf(data, details);
  return (battle && derivationLabel(battle)) ?? `Classification: ${verificationText(data.classification?.verification)}`;
}

/**
 * Lap overview for the pair: the battle and its classification, then the context the provider
 * recorded for each lap. The lap and sector times live in the timing board only. Values the
 * provider did not record read "Unavailable", never zero. The highest sampled speed is shown only
 * where the distance series covers the whole lap.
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
  const details = useTrackside(store, (s) => s.session.data);
  const data = pane.data;
  const A = data?.roles.A ?? null;
  const B = data?.roles.B ?? null;

  if ((pane.status !== "ready" && pane.status !== "limited") || !data || !A || !B) {
    return (
      <PaneState
        pane={pane}
        title="Lap overview"
        idleText="Battle, tyres and conditions appear when a battle or two laps are chosen."
        onRetry={() => void store.retry("comparison")}
      />
    );
  }

  const a = code(pair, "A");
  const b = code(pair, "B");
  const speed = (v: number | null) => (v === null && speeds.pending ? "Loading" : speedText(v));

  return (
    <div key={`${data.comparison_id}|${A.lap_id}|${B.lap_id}`} className={styles.overview}>
      <table className={styles.facts}>
        <caption className="visually-hidden">Battle, classification and lap context recorded by the provider.</caption>
        <colgroup>
          <col style={{ width: "40%" }} />
          <col style={{ width: "30%" }} />
          <col style={{ width: "30%" }} />
        </colgroup>
        <thead>
          <tr>
            <th scope="col">
              <span className="visually-hidden">Measure</span>
            </th>
            <th scope="col">
              <span className={styles.head}>
                {a}
                <RoleKey style={pair.A?.style ?? null} />
              </span>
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
          <Shared
            label="Battle"
            value={battleText(data, details)}
            caption={battleCaption(data, details)}
          />
          <Fact label="Classified" a={rank(data, "A")} b={rank(data, "B")} />
          <Fact
            label="Highest sampled speed (car feed)"
            note={`Shown only with unbroken coverage within ${COVERAGE_END_TOLERANCE_M} m of both lap ends.`}
            a={speed(speeds.A)}
            b={speed(speeds.B)}
          />
          <Fact label="Tyre" a={tyre(A)} b={tyre(B)} />
          <Fact label="Lap, segment" a={lapAndSegment(A)} b={lapAndSegment(B)} />
          <Fact
            label="Track status"
            a={trackStatusLabel(A.context.track_status)}
            b={trackStatusLabel(B.context.track_status)}
            wide
          />
          <Fact label="Flag notes" a={notes(A.context.flag_notes)} b={notes(B.context.flag_notes)} wide />
          <Fact label="Conditions" a={notes(A.context.condition_notes)} b={notes(B.context.condition_notes)} wide />
        </tbody>
      </table>
    </div>
  );
}

/** A value that belongs to the pair, not to one role: it spans both value columns. */
function Shared({ label, value, caption }: { label: string; value: string; caption?: string }) {
  return (
    <tr data-shared="true">
      <th scope="row">{label}</th>
      <td colSpan={2} data-unavailable={value === UNAVAILABLE ? "true" : undefined}>
        {value}
        {caption && <span className={styles.caption}>{caption}</span>}
      </td>
    </tr>
  );
}

function Fact({
  label,
  a,
  b,
  wide = false,
  note,
}: {
  label: string;
  a: string;
  b: string;
  wide?: boolean;
  /** A plain-words rule for the row, shown under its label. */
  note?: string;
}) {
  return (
    <>
      <tr data-wide={wide ? "true" : undefined} data-has-note={note ? "true" : undefined}>
        <th scope="row">{label}</th>
        <td data-unavailable={a === UNAVAILABLE ? "true" : undefined}>{a}</td>
        <td data-unavailable={b === UNAVAILABLE ? "true" : undefined}>{b}</td>
      </tr>
      {note && (
        <tr data-note="true">
          <td colSpan={3}>{note}</td>
        </tr>
      )}
    </>
  );
}
