import type { Role } from "@/lib/trackside/contract";
import { inspectorRows, pairReading } from "@/lib/trackside/observations";
import type { InspectorRow } from "@/lib/trackside/observations";
import { useTrackside } from "@/lib/trackside/store";

import { DownstreamChart } from "./DownstreamChart";
import { DifferenceReading, MISSING_READING, ObservationReading } from "./EvidenceMark";
import type { PairView } from "./pair";
import { PaneState } from "./PaneState";
import { useTracksideStore } from "./TracksideContext";
import { ZoneTelemetry } from "./ZoneTelemetry";
import styles from "./Observations.module.css";

const PHASES = [
  { title: "Braking and approach", phases: ["braking", "approach"] },
  { title: "Entry and minimum speed", phases: ["minimum", "entry"] },
  { title: "Throttle and acceleration", phases: ["recovery"] },
  { title: "Corner exit", phases: ["exit", "straight"] },
  { title: "Zone time", phases: ["corner"] },
] as const;

function detailPhase(row: InspectorRow): string {
  if (row.quantity === "approach_ref_speed_kmh" || row.quantity === "approach_ref_gear") return "entry";
  if (row.quantity === "exit_accel_ms2") return "recovery";
  return row.phase;
}

function roleName(pair: PairView, role: Role) {
  return pair[role]?.identity.code ?? role;
}

function DetailRows({ rows, pair, title }: { rows: InspectorRow[]; pair: PairView; title: string }) {
  if (!rows.length) return <p>{MISSING_READING}</p>;
  return (
    <table className={styles.table}>
      <caption className="visually-hidden">{title} observations</caption>
      <thead><tr><th scope="col">Observation</th><th scope="col">{roleName(pair, "A")}</th><th scope="col">{roleName(pair, "B")}</th><th scope="col">A − B</th></tr></thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.quantity}>
            <th scope="row">{row.label}</th>
            <td><ObservationReading record={row.A} /></td>
            <td><ObservationReading record={row.B} /></td>
            <td><DifferenceReading result={pairReading(row.pair)} /></td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function TechnicalDetail({ pair, onReturn }: { pair: PairView; onReturn: () => void }) {
  const store = useTracksideStore();
  const pane = useTrackside(store, (s) => s.zone);
  const zoneId = useTrackside(store, (s) => s.zoneId);
  const reference = useTrackside(store, (s) => s.reference.data);
  const distance = useTrackside(store, (s) => s.distance.data);
  const zone = reference?.zones.find((z) => z.zone_id === zoneId);
  const zones = reference?.zones ?? [];
  const zoneIndex = zones.findIndex((item) => item.zone_id === zoneId);
  const stepZone = (step: -1 | 1) => {
    const index = zoneIndex < 0 ? (step > 0 ? 0 : zones.length - 1) : (zoneIndex + step + zones.length) % zones.length;
    const next = zones[index];
    if (next) void store.selectZone(next.zone_id);
  };
  const data = pane.data;
  const rows = data ? inspectorRows(data) : [];

  return (
    <section id="trackside-investigation" className={styles.detail} aria-labelledby="trackside-detail" data-slot="detail">
      <header className={styles.detailHeader}>
        <h2 id="trackside-detail" tabIndex={-1} data-trackside-detail-path>Corner analysis{zone && ` · ${zone.label}`}</h2>
        {zones.length > 0 && <div className={styles.zoneControls} role="group" aria-label="Corner investigation navigation">
          <button type="button" aria-label="Previous corner in detail" onClick={() => stepZone(-1)}>‹</button>
          <select aria-label="Corner in detail" value={zoneId ?? ""} onChange={(event) => void store.selectZone(Number(event.target.value))}>
            <option value="" disabled>Select a corner</option>
            {zones.map((item) => <option value={item.zone_id} key={item.zone_id}>{item.label}</option>)}
          </select>
          <button type="button" aria-label="Next corner in detail" onClick={() => stepZone(1)}>›</button>
        </div>}
        <button type="button" className={styles.action} onClick={onReturn}>Return to Circuit</button>
      </header>
      <section>
        <h3>Corner telemetry</h3>
        {zone && reference && distance?.reference_id === reference.reference_id
          ? <ZoneTelemetry pair={pair} series={distance} zone={zone} length={reference.length_m} />
          : <p>{zone ? "Corner telemetry is unavailable." : "Select a corner to see its telemetry."}</p>}
      </section>
      <PaneState pane={pane} title="Corner observations" idleText="Select a corner to see its observations." onRetry={() => void store.retry("zone")}>
        {data && (
          <div className={styles.detailColumns}>
            <section className={styles.phaseAnalysis}>
              <h3>Phase analysis</h3>
              {PHASES.map(({ title, phases }) => (
                <section key={title}>
                  <h4>{title}</h4>
                  <DetailRows rows={rows.filter((r) => (phases as readonly string[]).includes(detailPhase(r)))} pair={pair} title={title} />
                </section>
              ))}
            </section>
            <section className={styles.downstreamAnalysis}>
              <h3>Downstream performance</h3>
              <DownstreamChart data={data} pair={pair} />
            </section>
          </div>
        )}
      </PaneState>
      <section className={styles.limitations}>
        <h3>Limitations</h3>
        <p>Measurements are approximate and derived from publicly available timing and telemetry. Sampling and alignment limitations may affect precision, particularly when comparing small performance differences. Missing measurements are left unavailable.</p>
      </section>
    </section>
  );
}
