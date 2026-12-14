import { Fragment } from "react";

import type { Measurement, Role } from "@/lib/trackside/contract";
import { lapTime, measurement, UNAVAILABLE } from "@/lib/trackside/format";
import { inspectorRows, isApproximate, pairReading } from "@/lib/trackside/observations";
import type { InspectorRow } from "@/lib/trackside/observations";
import { alignmentNote } from "@/lib/trackside/status";
import { useTrackside } from "@/lib/trackside/store";
import { durationLabel } from "@/lib/trackside/workstation";

import { downstreamAtOffsets } from "./CornerInspector";
import { DownstreamChart } from "./DownstreamChart";
import { EvidenceMark, ValueMark, observationRange, reading } from "./EvidenceMark";
import type { PairView } from "./pair";
import { PaneState } from "./PaneState";
import { useTracksideStore } from "./TracksideContext";
import { ZoneTelemetry } from "./ZoneTelemetry";
import styles from "./Observations.module.css";

const SCOPES = ["A", "B", "pair"] as const;
const PHASES = [
  { title: "Braking and approach", phases: ["braking", "approach"] },
  { title: "Entry and minimum speed", phases: ["minimum", "entry"] },
  { title: "Throttle and acceleration", phases: ["recovery"] },
  { title: "Exit and downstream", phases: ["exit", "straight"] },
  { title: "Zone time", phases: ["corner"] },
] as const;

function detailPhase(row: InspectorRow): string {
  if (row.quantity === "approach_ref_speed_kmh" || row.quantity === "approach_ref_gear") return "entry";
  if (row.quantity === "exit_accel_ms2") return "recovery";
  return row.phase;
}

/** The alignment tier in words. A value this frontend does not know reads as given. */
function alignmentWord(value: string): string {
  const words: Record<string, string> = {
    research: "Research",
    approximate: "Approximate",
    speed_scaled: "Speed-scaled",
    unavailable: "Unavailable",
  };
  return words[value] ?? value;
}

function roleName(pair: PairView, role: Role) {
  return pair[role]?.identity.code ?? role;
}

function RecordDetail({ record }: { record: Measurement }) {
  const { evidence_level, range_kind, resolution, unit, per_method, samples, provenance } = record;
  const result = record.scope === "pair" ? pairReading(record) : null;
  const visibleMethod = evidence_level !== "unavailable" && result?.kind !== "within" && evidence_level !== "exploratory";
  const notes = [...new Set([...record.limitations, ...record.missing])];
  const range = result?.kind === "within" ? null : observationRange(record);
  return (
    <div className={styles.record}>
      <p><strong>{record.scope === "pair" ? "A − B" : `Role ${record.scope}`}</strong>{" "}<EvidenceMark level={evidence_level} /></p>
      <dl className={styles.metadata}>
        <dt>Range</dt><dd>{range ?? UNAVAILABLE}{range && range_kind && ` (${range_kind.replaceAll("_", " ")})`}</dd>
        <dt>Resolution</dt><dd>{measurement(resolution, unit, resolution)}</dd>
        {samples.n_a !== null && <><dt>A samples</dt><dd>{samples.n_a}</dd></>}
        {samples.n_b !== null && <><dt>B samples</dt><dd>{samples.n_b}</dd></>}
        <dt>Source</dt><dd>{provenance.source}</dd>
        <dt>Method version</dt><dd>{provenance.method_version}</dd>
        {record.claim_id && <><dt>Claim</dt><dd>{record.claim_id}</dd></>}
      </dl>
      {Object.keys(per_method).length > 0 && (
        <dl className={styles.metadata} aria-label="Method sensitivity">
          {Object.entries(per_method).map(([method, value]) => (
            <div key={method}><dt>{method}</dt><dd>{measurement(visibleMethod ? value : null, unit, resolution)}</dd></div>
          ))}
        </dl>
      )}
      {notes.length > 0 && <ul>{notes.map((note) => <li key={note}>{note}</li>)}</ul>}
    </div>
  );
}

function DetailRows({ rows, pair }: { rows: InspectorRow[]; pair: PairView }) {
  if (!rows.length) return null;
  return (
    <table className={styles.table}>
      <thead><tr><th scope="col">Observation</th><th scope="col">{roleName(pair, "A")}</th><th scope="col">{roleName(pair, "B")}</th><th scope="col">A − B</th></tr></thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.quantity}>
            <th scope="row">{row.label}</th>
            <td>{reading(row.A)}{isApproximate(row.A) && reading(row.A) !== UNAVAILABLE && <ValueMark level="exploratory" />}</td>
            <td>{reading(row.B)}{isApproximate(row.B) && reading(row.B) !== UNAVAILABLE && <ValueMark level="exploratory" />}</td>
            <td>{pairReading(row.pair).text}{pairReading(row.pair).kind === "exploratory" && <ValueMark level="exploratory" />}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function TechnicalDetail({ pair, onReturn }: { pair: PairView; onReturn: () => void }) {
  const store = useTracksideStore();
  const comparison = useTrackside(store, (s) => s.comparison.data);
  const pane = useTrackside(store, (s) => s.zone);
  const zoneId = useTrackside(store, (s) => s.zoneId);
  const reference = useTrackside(store, (s) => s.reference.data);
  const distance = useTrackside(store, (s) => s.distance.data);
  const zone = reference?.zones.find((z) => z.zone_id === zoneId);
  const data = pane.data;
  const rows = data ? inspectorRows(data) : [];
  const downstream = data ? downstreamAtOffsets(data) : [];
  const evidenceRows = [
    ...rows.map((row) => ({ ...row, id: row.quantity })),
    ...downstream.filter((row) => row.A || row.B || row.pair).map((row) => ({
      ...row, id: `downstream-${row.offsetM}`, label: `Speed +${row.offsetM} m from exit`,
    })),
  ];
  const provenance = comparison?.provenance;
  // A rejected comparison already has its one sentence in the status area.
  const reasons =
    comparison?.status === "rejected"
      ? []
      : [...new Set([...(comparison?.reasons ?? []), ...(data?.reasons ?? [])].map((reason) => reason.message))];
  const approximate = alignmentNote(comparison?.alignment);
  const notes = approximate ? [approximate, ...reasons] : reasons;

  return (
    <section className={styles.detail} aria-labelledby="trackside-detail" data-slot="detail">
      <header className={styles.detailHeader}>
        <h2 id="trackside-detail" tabIndex={-1} data-trackside-detail-path>Technical detail{zone && ` · ${zone.label}`}</h2>
        <button type="button" className={styles.action} onClick={onReturn}>Return to Circuit</button>
      </header>
      <section aria-label="Comparative telemetry">
        <h3>Comparative telemetry</h3>
        {zone && reference && distance?.reference_id === reference.reference_id
          ? <ZoneTelemetry pair={pair} series={distance} zone={zone} length={reference.length_m} />
          : <p>{zone ? "Distance telemetry is unavailable for this region." : "Select a corner to see its comparative telemetry."}</p>}
      </section>
      <PaneState pane={pane} title="Corner observations" idleText="Select a corner to examine its observations." onRetry={() => void store.retry("zone")}>
        {data && (
          <div className={styles.detailGrid}>
            {PHASES.map(({ title, phases }) => {
              const matching = rows.filter((r) => (phases as readonly string[]).includes(detailPhase(r)));
              const isExit = title === "Exit and downstream";
              if (title === "Zone time" && matching.length === 0) return null;
              return (
                <section key={title}>
                  <h3>{title}</h3>
                  {matching.length ? <DetailRows rows={matching} pair={pair} /> : <p>Unavailable.</p>}
                  {isExit && <DownstreamChart data={data} pair={pair} />}
                </section>
              );
            })}
          </div>
        )}
      </PaneState>
      <section>
        <h3>Measurement uncertainty</h3>
        {evidenceRows.filter((row) => SCOPES.some((scope) => row[scope])).map((row) => (
          <details className={styles.disclosure} key={row.id}>
            <summary>{row.label}</summary>
            <div className={styles.recordGrid}>
              {SCOPES.map((scope) => row[scope] && <RecordDetail key={scope} record={row[scope]} />)}
            </div>
          </details>
        ))}
      </section>
      <div className={styles.detailGrid}>
        <section>
          <h3>Notes</h3>
          <ul>
            <li>Brake is a binary switch. Brake pressure is unavailable.</li>
            <li>Throttle is a pedal percentage. Wheel torque is unavailable.</li>
            <li>Positions are mapped to one shared reference. Individual lateral paths are unavailable.</li>
            {notes.map((note) => <li key={note}>{note}</li>)}
          </ul>
        </section>
        <section>
          <h3>Provenance</h3>
          {comparison && provenance && (
            <dl className={styles.metadata}>
              <dt>Session</dt><dd>{comparison.session_id}</dd>
              <dt>Lap A</dt><dd>{comparison.roles.A?.lap_id ?? UNAVAILABLE}</dd>
              <dt>Lap B</dt><dd>{comparison.roles.B?.lap_id ?? UNAVAILABLE}</dd>
              {(["A", "B"] as const).map((role) => {
                const d = pair[role]?.duration;
                return d ? <Fragment key={role}><dt>{durationLabel(d.basis)}, role {role}</dt><dd>{lapTime(d.value_ms)}</dd></Fragment> : null;
              })}
              {comparison.alignment && (
                <>
                  <dt>Alignment</dt>
                  <dd>{(["A", "B"] as const).map((role) => `${role}: ${alignmentWord(comparison.alignment[role])}`).join(", ")}</dd>
                </>
              )}
              <dt>Reference</dt><dd>{reference?.reference_id ?? UNAVAILABLE}</dd>
              <dt>Source</dt><dd>{provenance.source}{provenance.source_version && ` ${provenance.source_version}`}</dd>
              <dt>Method version</dt><dd>{provenance.method_version}</dd>
              <dt>Evidence scope</dt><dd>{provenance.evidence_scope}</dd>
              <dt>Input fingerprint</dt><dd>{provenance.input_fingerprint}</dd>
              {provenance.source_refs.length > 0 && <><dt>Source references</dt><dd>{provenance.source_refs.join(", ")}</dd></>}
            </dl>
          )}
        </section>
      </div>
    </section>
  );
}
