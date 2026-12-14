import type { Measurement, ZoneObservations } from "@/lib/trackside/contract";
import {
  CORNER_TIME,
  ZONE_TIME_FALLBACK_LABEL,
  downstreamRows,
  inspectorRows,
  isApproximate,
  pairReading,
} from "@/lib/trackside/observations";
import { useTrackside } from "@/lib/trackside/store";
import { traceData, zoneWindow } from "@/lib/trackside/telemetry";

import { DifferenceReading, ObservationReading } from "./EvidenceMark";
import { PaneState } from "./PaneState";
import type { PairView } from "./pair";
import { ScrollBody } from "./ScrollBody";
import { useTracksideStore } from "./TracksideContext";
import styles from "./Observations.module.css";

const QUANTITIES = [
  ["brake_on", "Brake onset"],
  ["approach_ref_speed_kmh", "Entry speed"],
  ["min_speed_kmh", "Minimum speed"],
  ["approach_ref_gear", "Entry gear"],
  ["pickup", "Throttle pickup"],
  ["exit_ref_speed_kmh", "Exit speed"],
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
  return (
    <tr data-quantity={quantity}>
      <th scope="row">
        {label}
      </th>
      <td data-approx={isApproximate(A) ? "true" : undefined}><ObservationReading record={A} /></td>
      <td data-approx={isApproximate(B) ? "true" : undefined}><ObservationReading record={B} /></td>
      <td data-reading={result.kind}><DifferenceReading result={result} /></td>
    </tr>
  );
}

export function CornerInspector({ pair, onDetail }: { pair: PairView; onDetail: () => void }) {
  const store = useTracksideStore();
  const pane = useTrackside(store, (s) => s.zone);
  const zoneId = useTrackside(store, (s) => s.zoneId);
  const reference = useTrackside(store, (s) => s.reference.data);
  const distance = useTrackside(store, (s) => s.distance.data);
  const zones = reference?.zones ?? [];
  const at = zones.findIndex((z) => z.zone_id === zoneId);
  const pick = (i: number) => {
    const zone = zones[(i + zones.length) % zones.length];
    if (zone) void store.selectZone(zone.zone_id);
  };
  const data = pane.data;
  const rows = data ? new Map(inspectorRows(data).map((r) => [r.quantity, r])) : new Map();
  const downstream = data && downstreamAtOffsets(data).find((row) => row.offsetM === 200);
  const preview = reference && distance?.reference_id === reference.reference_id && zones[at]
    ? (() => {
      const [from, to] = zoneWindow(zones[at], reference.length_m);
      const roles = ["A", "B"] as const;
      const traces = roles.map((role) => traceData(distance.roles[role], "speed_kmh", "distance")
        .filter(([station]) => station >= from && station <= to));
      const speeds = traces.flatMap((trace) => trace.flatMap(([, value]) => value === null ? [] : [value]));
      if (speeds.length < 2 || to <= from) return null;
      const low = Math.min(...speeds);
      const span = Math.max(10, Math.max(...speeds) - low);
      return roles.map((role, i) => {
        let move = true;
        const path = traces[i].map(([station, value]) => {
          if (value === null) { move = true; return ""; }
          const command = move ? "M" : "L";
          move = false;
          return `${command}${(2 + 296 * (station - from) / (to - from)).toFixed(2)} ${(48 - 44 * (value - low) / span).toFixed(2)}`;
        }).join(" ");
        return { role, path, style: pair[role]?.style };
      });
    })()
    : null;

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
      {preview && <svg className={styles.cornerPreview} viewBox="0 0 300 52" role="img" aria-label="Speed through the selected corner by distance">
        {preview.map(({ role, path, style }) => <path key={role} d={path} stroke={style?.colour ?? "currentColor"}
          strokeDasharray={style?.dash === "dashed" ? "4 3" : undefined} />)}
      </svg>}
      <PaneState pane={pane} title="Corner observations" idleText="Select a corner on the circuit to inspect it." onRetry={() => void store.retry("zone")}>
        {data && (
          <ScrollBody label="Corner observation table" className={styles.observationScroll}>
            <table className={styles.table} data-testid="corner-observations">
              <caption className="visually-hidden">Corner observations</caption>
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
                <ComparisonRow
                  quantity={CORNER_TIME}
                  label={rows.get(CORNER_TIME)?.label ?? ZONE_TIME_FALLBACK_LABEL}
                  A={rows.get(CORNER_TIME)?.A ?? null}
                  B={rows.get(CORNER_TIME)?.B ?? null}
                  pair={rows.get(CORNER_TIME)?.pair ?? null}
                />
                <ComparisonRow quantity="downstream-200" label="Speed at +200 m"
                  A={downstream?.A ?? null} B={downstream?.B ?? null} pair={downstream?.pair ?? null} />
              </tbody>
            </table>
          </ScrollBody>
        )}
      </PaneState>
      {data && <button type="button" className={styles.action} onClick={onDetail}>Full corner analysis <span aria-hidden="true">→</span></button>}
    </div>
  );
}
