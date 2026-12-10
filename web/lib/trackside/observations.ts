// Corner-inspector rows built from the backend's observation records.
//
// The browser never computes a difference: the pair column shows only the backend's `pair`
// record. Corner-time allocation is always Unavailable.

import type { Measurement, ZoneObservations } from "./contract";
import { UNAVAILABLE, signedMeasurement, signedNumber } from "./format";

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

/** True for a record that carries a value or a range: a corner-time record must not. */
function carriesNumbers(m: Measurement): boolean {
  return m.value !== null || m.range_low !== null || m.range_high !== null;
}

/**
 * One row per quantity with its A, B and pair records, ordered by phase
 * (approach, braking, minimum, exit, recovery, straight, corner) and, inside a phase, by the
 * known quantity order. Quantities the frontend does not know are appended after the known
 * rows in phase order. A corner-time row is always present and always Unavailable.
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

  // Corner-time allocation stays Unavailable whatever the payload says.
  const corner = byQuantity.get(CORNER_TIME) ?? {
    quantity: CORNER_TIME,
    label: "Corner-time allocation",
    phase: "corner",
    unit: "ms",
    ...emptyScoped(),
  };
  corner.A = null;
  corner.B = null;
  if (corner.pair && carriesNumbers(corner.pair)) corner.pair = null;
  byQuantity.set(CORNER_TIME, corner);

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
 * How to read a pair record. Directional only when the backend gives a value (A minus B) at a
 * measured or supported level. Within resolution carries no direction. Exploratory shows its
 * range and never a value. Anything else is Unavailable, never zero.
 */
export function pairReading(p: Measurement | null): PairReading {
  if (!p || p.evidence_level === "unavailable") return UNAVAILABLE_READING;

  if (p.evidence_level === "exploratory") {
    if (p.range_low === null || p.range_high === null) return UNAVAILABLE_READING;
    const lo = Math.min(p.range_low, p.range_high);
    const hi = Math.max(p.range_low, p.range_high);
    const from = signedNumber(lo, p.unit, p.resolution);
    const to = signedMeasurement(hi, p.unit, p.resolution);
    return { kind: "exploratory", text: `Exploratory, ${from} to ${to}` };
  }

  // A within-resolution statement wins over any value: no direction is ever shown for it.
  if (p.limitations.includes(WITHIN_RESOLUTION_LIMITATION)) {
    return { kind: "within", text: "Within resolution" };
  }
  if (p.value !== null) {
    return { kind: "directional", text: signedMeasurement(p.value, p.unit, p.resolution) };
  }
  return UNAVAILABLE_READING;
}
