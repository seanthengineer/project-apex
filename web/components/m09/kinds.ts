/**
 * M09 constants shared by the server facts and the client instruments. Kept
 * apart from facts.ts, which reads files with node:fs and must never reach a
 * client bundle.
 *
 * The thirteen corner measures are apex.corner_analysis.phases.QUANTITY
 * without its two model-derived quantities (peak deceleration, exit
 * acceleration), which carry no evidence use and are never compared.
 */

export const DESCRIPTORS = [
  "approach_ref_speed_kmh",
  "entry_speed_max_kmh",
  "approach_ref_gear",
  "lift",
  "brake_on",
  "decel_onset",
  "min_speed_kmh",
  "min_speed",
  "gear_at_min",
  "pickup",
  "full_throttle",
  "exit_ref_speed_kmh",
  "end_speed_kmh",
] as const;
export type Descriptor = (typeof DESCRIPTORS)[number];

/** Short name, the QUANTITY label, unit and comparison resolution (2 km/h for speeds). */
export const MEASURE: Record<Descriptor, { short: string; label: string; unit: "km/h" | "gear" | "m"; resolution: number }> = {
  approach_ref_speed_kmh: { short: "Approach speed", label: "approach speed at reference entry", unit: "km/h", resolution: 2 },
  entry_speed_max_kmh: { short: "Peak entry speed", label: "highest sampled speed before deceleration", unit: "km/h", resolution: 2 },
  approach_ref_gear: { short: "Entry gear", label: "gear at reference entry", unit: "gear", resolution: 0 },
  lift: { short: "Final lift", label: "final lift", unit: "m", resolution: 0 },
  brake_on: { short: "Brake on", label: "braking onset (brake on)", unit: "m", resolution: 0 },
  decel_onset: { short: "Deceleration onset", label: "deceleration onset (lift or brake)", unit: "m", resolution: 0 },
  min_speed_kmh: { short: "Minimum speed", label: "minimum sampled speed", unit: "km/h", resolution: 2 },
  min_speed: { short: "Minimum-speed location", label: "minimum-speed location", unit: "m", resolution: 0 },
  gear_at_min: { short: "Gear at minimum", label: "gear at minimum speed", unit: "gear", resolution: 0 },
  pickup: { short: "Throttle pickup", label: "throttle pickup", unit: "m", resolution: 0 },
  full_throttle: { short: "Full throttle", label: "full-throttle recovery", unit: "m", resolution: 0 },
  exit_ref_speed_kmh: { short: "Exit speed", label: "speed at reference exit", unit: "km/h", resolution: 2 },
  end_speed_kmh: { short: "Zone-end speed", label: "speed at zone end", unit: "km/h", resolution: 2 },
};

/** Event locations: drawn as sampling brackets, never separated in any cohort. */
export const EVENTS = ["lift", "brake_on", "decel_onset", "min_speed", "pickup", "full_throttle"] as const;
export type EventName = (typeof EVENTS)[number];
export const isEvent = (d: string): d is EventName => (EVENTS as readonly string[]).includes(d);

/** The four registration methods, top to bottom as Figure C draws them; D is primary. */
export const REG_METHODS = ["B", "C", "D", "E-path"] as const;
export type RegMethod = (typeof REG_METHODS)[number];

export const OUTCOMES = ["robust", "alignment_sensitive", "within_resolution", "reversed", "unsupported"] as const;
export type Outcome = (typeof OUTCOMES)[number];
export const OUTCOME_TEXT: Record<Outcome, string> = {
  robust: "robust",
  alignment_sensitive: "alignment sensitive",
  within_resolution: "within resolution",
  reversed: "reversed",
  unsupported: "unsupported",
};

/** Publication policy v2.0 levels for a deciding-lap comparison. */
export type Level = "Measured" | "Exploratory" | "Unavailable";

export type CohortVerdict = "overlapping" | "exceeds" | "too few laps";
