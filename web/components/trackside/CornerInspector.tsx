import type { Measurement, ZoneObservations } from "@/lib/trackside/contract";
import { UNAVAILABLE } from "@/lib/trackside/format";
import {
  CORNER_TIME,
  ZONE_TIME_FALLBACK_LABEL,
  downstreamRows,
  inspectorRows,
  isApproximate,
  pairReading,
} from "@/lib/trackside/observations";
import { useTrackside } from "@/lib/trackside/store";

import { ValueMark, reading } from "./EvidenceMark";
import { PaneState } from "./PaneState";
import type { PairView } from "./pair";
import { ScrollBody } from "./ScrollBody";
import { useTracksideStore } from "./TracksideContext";
import styles from "./Observations.module.css";

const QUANTITIES = [
  ["entry_speed_max_kmh", "Approach maximum speed"],
  ["lift", "Lift onset"],
  ["brake_on", "Brake onset"],
  ["approach_ref_speed_kmh", "Reference entry speed"],
  ["approach_ref_gear", "Entry gear"],
  ["min_speed_kmh", "Sampled minimum speed"],
  ["min_speed", "Sampled minimum location"],
  ["pickup", "Throttle pickup"],
  ["full_throttle", "Full-throttle recovery"],
  ["exit_ref_speed_kmh", "Reference exit speed"],
] as const;

const OFFSETS = [0, 50, 100, 200, 400, 800];

export function downstreamAtOffsets(data: ZoneObservations) {
  const values = downstreamRows(data);
  return OFFSETS.map((offset) =>
    values.find((r) => r.offsetM === offset) ??
    { quantity: "downstream_speed_kmh", offsetM: offset, stationM: null, A: null, B: null, pair: null },
  );
}

function ComparisonRow({ label, quantity, A, B, pair }: {
  label: string; quantity: string; A: Measurement | null; B: Measurement | null; pair: Measurement | null;
}) {
  const result = pairReading(pair);
  const cell = (record: Measurement | null) => (
    <>
      <span>{reading(record)}</span>
      {record && record.evidence_level !== "unavailable" && reading(record) !== UNAVAILABLE && <ValueMark level={record.evidence_level} />}
    </>
  );
  return (
    <tr data-quantity={quantity}>
      <th scope="row">
        {label}
        {quantity === "min_speed" && <small>Sampled minimum, not a geometric apex</small>}
      </th>
      <td data-approx={isApproximate(A) ? "true" : undefined}>{cell(A)}</td>
      <td data-approx={isApproximate(B) ? "true" : undefined}>{cell(B)}</td>
      <td data-reading={result.kind}>
        <span>{result.text}</span>
        {pair && result.kind !== "unavailable" && result.kind !== "within" && <ValueMark level={pair.evidence_level} />}
      </td>
    </tr>
  );
}

export function CornerInspector({ pair }: { pair: PairView }) {
  const store = useTracksideStore();
  const pane = useTrackside(store, (s) => s.zone);
  const zoneId = useTrackside(store, (s) => s.zoneId);
  const reference = useTrackside(store, (s) => s.reference.data);
  const zones = reference?.zones ?? [];
  const at = zones.findIndex((z) => z.zone_id === zoneId);
  const pick = (i: number) => {
    const zone = zones[(i + zones.length) % zones.length];
    if (zone) void store.selectZone(zone.zone_id);
  };
  const data = pane.data;
  const rows = data ? new Map(inspectorRows(data).map((r) => [r.quantity, r])) : new Map();

  return (
    <div className={styles.inspector}>
      {zones.length > 0 && (
        <div className={styles.zoneControls} role="group" aria-label="Corner inspector controls">
          <button type="button" onClick={() => pick(at < 0 ? zones.length - 1 : at - 1)} aria-label="Previous analysis zone">‹</button>
          <label className="visually-hidden" htmlFor="trackside-zone">Analysis zone</label>
          <select id="trackside-zone" value={zoneId ?? ""} onChange={(e) => void store.selectZone(Number(e.target.value))}>
            <option value="" disabled>Select a corner</option>
            {zones.map((z) => <option key={z.zone_id} value={z.zone_id}>{z.label}</option>)}
          </select>
          <button type="button" onClick={() => pick(at + 1)} aria-label="Next analysis zone">›</button>
        </div>
      )}
      <PaneState pane={pane} title="Corner observations" idleText="Select a corner on the circuit to inspect it." onRetry={() => void store.retry("zone")}>
        {data && (
          <ScrollBody label="Corner observation table" className={styles.observationScroll}>
            <table className={styles.table} data-testid="corner-observations">
              <caption className="visually-hidden">Registered zone measurements. Differences are A minus B.</caption>
              <thead>
                <tr>
                  <th scope="col">Observation</th>
                  <th scope="col">{pair.A?.identity.code ?? "A"}<span className="visually-hidden">, role A</span></th>
                  <th scope="col">{pair.B?.identity.code ?? "B"}<span className="visually-hidden">, role B</span></th>
                  <th scope="col">A − B</th>
                </tr>
              </thead>
              <tbody>
                {QUANTITIES.map(([quantity, label]) => (
                  <ComparisonRow key={quantity} quantity={quantity} label={label}
                    A={rows.get(quantity)?.A ?? null} B={rows.get(quantity)?.B ?? null} pair={rows.get(quantity)?.pair ?? null} />
                ))}
                <tr className={styles.rowHeading}><th colSpan={4} scope="rowgroup">Distance from exit</th></tr>
                {downstreamAtOffsets(data).map(({ offsetM, A, B, pair }) => (
                  <ComparisonRow key={offsetM} quantity={`downstream-${offsetM}`} label={`+${offsetM} m`} A={A} B={B} pair={pair} />
                ))}
                <ComparisonRow
                  quantity={CORNER_TIME}
                  label={rows.get(CORNER_TIME)?.label ?? ZONE_TIME_FALLBACK_LABEL}
                  A={rows.get(CORNER_TIME)?.A ?? null}
                  B={rows.get(CORNER_TIME)?.B ?? null}
                  pair={rows.get(CORNER_TIME)?.pair ?? null}
                />
              </tbody>
            </table>
          </ScrollBody>
        )}
      </PaneState>
    </div>
  );
}
