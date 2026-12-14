// Corner-inspector rows built from the backend's observation records.
//
// The browser never computes a difference: the pair column shows only the backend's `pair`
// record. A zone-time (`corner_time`) record is shown as the backend labels it; when the backend
// sends none, its row reads Unavailable.

import type { Measurement, ZoneObservations } from "./contract";
import { UNAVAILABLE, measurement, signedMeasurement, signedNumber } from "./format";

export type InspectorRow = {
  quantity: string;
  label: string;
  phase: string;
  unit: string;
  A: Measurement | null;
  B: Measurement | null;
  pair: Measurement | null;
};

export type DownstreamRow = {
  quantity: string;
  offsetM: number;
  stationM: number | null;
  A: Measurement | null;
  B: Measurement | null;
  pair: Measurement | null;
};

export type PairReading = {
  kind: "directional" | "within" | "exploratory" | "unavailable";
  text: string;
};

/** The wording the backend attaches to a pair that is within measurement resolution. */
export const WITHIN_RESOLUTION_LIMITATION = "No resolved difference.";

export const PHASE_ORDER = ["approach", "braking", "minimum", "exit", "recovery", "straight", "corner"] as const;

/** Known quantities in display order (M09 vocabulary). Unknown ones follow, never dropped. */
export const QUANTITY_ORDER = [
  "entry_speed_max_kmh",
  "approach_ref_speed_kmh",
  "approach_ref_gear",
  "decel_onset",
  "lift",
  "brake_on",
  "peak_decel_g",
  "min_speed_kmh",
  "min_speed",
  "gear_at_min",
  "exit_ref_speed_kmh",
  "exit_accel_ms2",
  "pickup",
  "full_throttle",
  "end_speed_kmh",
  "corner_time",
] as const;

export const CORNER_TIME = "corner_time";

const phaseRank = (phase: string): number => {
  const i = (PHASE_ORDER as readonly string[]).indexOf(phase);
  return i < 0 ? PHASE_ORDER.length : i;
};

const quantityRank = (quantity: string): number => {
  const i = (QUANTITY_ORDER as readonly string[]).indexOf(quantity);
  return i < 0 ? -1 : i;
};

type Scoped = { A: Measurement | null; B: Measurement | null; pair: Measurement | null };

function emptyScoped(): Scoped {
  return { A: null, B: null, pair: null };
}

/** The row name when the backend sent no zone-time record at all. */
export const ZONE_TIME_FALLBACK_LABEL = "Zone time";

/** True for a record the backend marks as an approximation rather than a measurement. */
export function isApproximate(m: Measurement | null): boolean {
  return m !== null && m.evidence_level === "exploratory";
}

/** The quiet mark for an approximate value. */
export const APPROXIMATE_MARK = "Approx.";

/**
 * One row per quantity with its A, B and pair records, ordered by phase
 * (approach, braking, minimum, exit, recovery, straight, corner) and, inside a phase, by the
 * known quantity order. Quantities the frontend does not know are appended after the known
 * rows in phase order. A zone-time row is always present: with the backend's own label and values
 * when it sent a record, otherwise Unavailable.
 */
export function inspectorRows(z: ZoneObservations): InspectorRow[] {
  const byQuantity = new Map<string, InspectorRow>();
  for (const m of z.observations) {
    if (m.scope === "cohort") continue;
    let row = byQuantity.get(m.quantity);
    if (!row) {
      row = { quantity: m.quantity, label: m.label, phase: m.phase, unit: m.unit, ...emptyScoped() };
      byQuantity.set(m.quantity, row);
    }
    if (row[m.scope] === null) row[m.scope] = m;
  }

  if (!byQuantity.has(CORNER_TIME)) {
    byQuantity.set(CORNER_TIME, {
      quantity: CORNER_TIME,
      label: ZONE_TIME_FALLBACK_LABEL,
      phase: "corner",
      unit: "ms",
      ...emptyScoped(),
    });
  }

  const input = [...byQuantity.values()];
  const index = new Map(input.map((r, i) => [r, i]));
  const known = input.filter((r) => quantityRank(r.quantity) >= 0);
  const unknown = input.filter((r) => quantityRank(r.quantity) < 0);
  known.sort(
    (a, b) => phaseRank(a.phase) - phaseRank(b.phase) || quantityRank(a.quantity) - quantityRank(b.quantity),
  );
  unknown.sort((a, b) => phaseRank(a.phase) - phaseRank(b.phase) || index.get(a)! - index.get(b)!);
  return [...known, ...unknown];
}

/**
 * Downstream speed rows, one per reference-exit offset (0, 50, 100, 200, 400, 800 m where
 * covered), in ascending offset order. A record without an offset cannot be placed and is skipped.
 */
export function downstreamRows(z: ZoneObservations): DownstreamRow[] {
  const rows = new Map<string, DownstreamRow>();
  for (const m of z.downstream) {
    if (m.scope === "cohort" || m.offset_m === null) continue;
    const key = `${m.quantity}@${m.offset_m}`;
    let row = rows.get(key);
    if (!row) {
      row = { quantity: m.quantity, offsetM: m.offset_m, stationM: m.station_m, ...emptyScoped() };
      rows.set(key, row);
    }
    if (row.stationM === null) row.stationM = m.station_m;
    if (row[m.scope] === null) row[m.scope] = m;
  }
  return [...rows.values()].sort((a, b) => a.offsetM - b.offsetM || a.quantity.localeCompare(b.quantity));
}

const UNAVAILABLE_READING: PairReading = { kind: "unavailable", text: UNAVAILABLE };

/**
 * The text for one role's record. An exploratory record shows its value, or its range when it
 * has none; the caller adds the "Approx." mark. A missing or unavailable record reads Unavailable.
 */
export function recordReading(m: Measurement | null): string {
  if (!m || m.evidence_level === "unavailable") return UNAVAILABLE;
  if (m.value !== null) return measurement(m.value, m.unit, m.resolution);
  if (m.evidence_level === "exploratory" && m.range_low !== null && m.range_high !== null) {
    return `${measurement(m.range_low, m.unit, m.resolution)} to ${measurement(m.range_high, m.unit, m.resolution)}`;
  }
  return UNAVAILABLE;
}

/**
 * How to read a pair record. A within-resolution statement wins over any value: no direction is
 * ever shown for it. An exploratory pair shows its value (A minus B) as given, with the "Approx."
 * mark added by the caller, or its range when the backend gives no single value. Otherwise a
 * measured or supported value is directional. Anything else is Unavailable, never zero.
 */
export function pairReading(p: Measurement | null): PairReading {
  if (!p || p.evidence_level === "unavailable") return UNAVAILABLE_READING;

  if (p.limitations.includes(WITHIN_RESOLUTION_LIMITATION)) {
    return { kind: "within", text: "Within resolution" };
  }

  if (p.evidence_level === "exploratory") {
    if (p.value !== null) return { kind: "exploratory", text: signedMeasurement(p.value, p.unit, p.resolution) };
    if (p.range_low === null || p.range_high === null) return UNAVAILABLE_READING;
    const lo = Math.min(p.range_low, p.range_high);
    const hi = Math.max(p.range_low, p.range_high);
    const from = signedNumber(lo, p.unit, p.resolution);
    const to = signedMeasurement(hi, p.unit, p.resolution);
    const directionNote = "Direction differs between alignment methods.";
    const range = `${from} to ${to}`;
    return { kind: "exploratory", text: p.limitations.includes(directionNote) ? `${range}. ${directionNote}` : range };
  }

  if (p.value !== null) {
    return { kind: "directional", text: signedMeasurement(p.value, p.unit, p.resolution) };
  }
  return UNAVAILABLE_READING;
}
