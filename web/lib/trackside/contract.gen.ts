/**
 * GENERATED FILE. Do not edit by hand.
 * Source: contracts/trackside/v1/*.schema.json
 * Regenerate with `npm run trackside:types` from web/.
 */

export interface TracksideContractV1 {
  CatalogueEnvelope?: CatalogueEnvelope;
  ComparisonEnvelope?: ComparisonEnvelope;
  FailureEnvelope?: FailureEnvelope;
  JobEnvelope?: JobEnvelope;
  ObservationsEnvelope?: ObservationsEnvelope;
  ReferenceEnvelope?: ReferenceEnvelope;
  SelectionBody?: SelectionBody;
  SeriesEnvelope?: SeriesEnvelope;
  SessionDetailsEnvelope?: SessionDetailsEnvelope;
}
/**
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "CatalogueEnvelope".
 */
export interface CatalogueEnvelope {
  schema_version: 1;
  revision: string;
  data: Catalogue;
}
/**
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "Catalogue".
 */
export interface Catalogue {
  sessions: SessionSummary[];
  seasons: number[];
  uncovered_seasons: number[];
  provenance: Provenance;
}
/**
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "SessionSummary".
 */
export interface SessionSummary {
  session_id: string;
  season: number;
  event: string;
  round: number;
  kind: "Q";
  circuit_id: string | null;
  circuit_label: string;
  date: string | null;
  availability: "ready" | "limited" | "discoverable" | "restricted" | "temporarily_inaccessible" | "unavailable";
  modes: ("official" | "free")[];
  reasons: Reason[];
}
/**
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "Reason".
 */
export interface Reason {
  code: string;
  message: string;
}
/**
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "Provenance".
 */
export interface Provenance {
  data_kind: "provider" | "synthetic";
  source: string;
  source_version: string | null;
  method_version: string;
  input_fingerprint: string;
  source_refs: string[];
  evidence_scope: "development" | "synthetic";
}
/**
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "ComparisonEnvelope".
 */
export interface ComparisonEnvelope {
  schema_version: 1;
  revision: string;
  data: Comparison;
}
/**
 * alignment says how each role's distance axis was obtained, independently per role:
 * research (the research alignment, checked), approximate (position-projected, accepted when
 * its stations increase over the lap), speed_scaled (speed-integrated distance scaled to the
 * reference length), or unavailable (elapsed time only).
 *
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "Comparison".
 */
export interface Comparison {
  comparison_id: string;
  session_id: string;
  mode: "official" | "free";
  battle_id: string | null;
  status: "complete" | "limited" | "rejected";
  reasons: Reason[];
  reference_id: string | null;
  roles: {
    A: Lap | null;
    B: Lap | null;
  };
  timing_delta: TimingDelta | null;
  classification: Classification | null;
  channels: ChannelInfo[];
  durations: {
    A: Duration | null;
    B: Duration | null;
  };
  alignment: {
    A: "research" | "approximate" | "speed_scaled" | "unavailable";
    B: "research" | "approximate" | "speed_scaled" | "unavailable";
  };
  elapsed_end_ms: number | null;
  availability: {
    timing?: "pending" | "ready" | "unavailable";
    reference?: "pending" | "ready" | "unavailable";
    distance?: "pending" | "ready" | "unavailable";
    elapsed?: "pending" | "ready" | "unavailable";
    observations?: "pending" | "ready" | "unavailable";
  };
  provenance: Provenance;
}
/**
 * One provider lap. `reasons` are short notes for the user; none of them gates selection.
 *
 * kind: timed (a recorded lap time, not an out or in lap), out_lap, in_lap or no_time.
 * validity: deleted (race control or provider), unverified (validity could not be
 * checked, or a deletion may refer to the lap) or valid. `selectable` is true when the
 * lap has a lap time or car samples inside its time bounds. `analysis_eligibility` is
 * informational: candidate where the research rules would accept the lap.
 *
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "Lap".
 */
export interface Lap {
  lap_id: string;
  driver_id: string;
  lap_number: number;
  segment: ("Q1" | "Q2" | "Q3") | null;
  kind: "timed" | "out_lap" | "in_lap" | "no_time";
  validity: "valid" | "deleted" | "unverified";
  selectable: boolean;
  telemetry: "available" | "partial" | "unavailable" | "unknown";
  analysis_eligibility: "candidate" | "restricted" | "unknown";
  reasons: Reason[];
  timing: Timing;
  context: LapContext;
}
/**
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "Timing".
 */
export interface Timing {
  lap: TimingValue;
  /**
   * @minItems 3
   * @maxItems 3
   */
  sectors: [TimingValue, TimingValue, TimingValue];
}
/**
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "TimingValue".
 */
export interface TimingValue {
  value_ms: number | null;
  source: "fia_verified" | "provider_reported" | "unavailable";
  source_ref: string | null;
}
/**
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "LapContext".
 */
export interface LapContext {
  track_status: string | null;
  flag_notes: string[];
  tyre_compound: string | null;
  tyre_life_laps: number | null;
  condition_notes: string[];
  weather: LapWeather | null;
}
/**
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "LapWeather".
 */
export interface LapWeather {
  air_temp_c: number | null;
  track_temp_c: number | null;
  humidity_pct: number | null;
  pressure_mbar: number | null;
  wind_speed_ms: number | null;
  wind_direction_deg: number | null;
  rainfall: boolean | null;
}
/**
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "TimingDelta".
 */
export interface TimingDelta {
  lap_ms: number | null;
  /**
   * @minItems 3
   * @maxItems 3
   */
  sector_ms: [number | null, number | null, number | null];
}
/**
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "Classification".
 */
export interface Classification {
  source_ref: string | null;
  verification: "fia_verified" | "provider_reported" | "unavailable";
  ranks: {
    A: number | null;
    B: number | null;
  };
  tie_break: string | null;
}
/**
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "ChannelInfo".
 */
export interface ChannelInfo {
  key: "speed_kmh" | "throttle_pct" | "brake" | "gear" | "rpm" | "drs_code";
  label: string;
  unit: string;
  kind: "continuous" | "discrete";
  source_ref: string | null;
  availability_by_role: {
    A: "available" | "partial" | "unavailable";
    B: "available" | "partial" | "unavailable";
  };
  reasons: Reason[];
}
/**
 * Length of a lap's replay: the provider lap time, or the span its car samples cover.
 *
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "Duration".
 */
export interface Duration {
  value_ms: number;
  basis: "lap_time" | "telemetry_coverage";
}
/**
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "FailureEnvelope".
 */
export interface FailureEnvelope {
  schema_version: 1;
  error: ErrorDetail;
}
/**
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "ErrorDetail".
 */
export interface ErrorDetail {
  code: string;
  message: string;
  retryable: boolean;
  details: {
    [k: string]: string;
  } | null;
}
/**
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "JobEnvelope".
 */
export interface JobEnvelope {
  schema_version: 1;
  revision: string;
  data: Job;
}
/**
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "Job".
 */
export interface Job {
  job_id: string;
  kind: "session" | "comparison" | "catalogue";
  session_id: string | null;
  comparison_id: string | null;
  state: "queued" | "running" | "succeeded" | "failed" | "cancelled" | "cancelling";
  stage:
    | "queued"
    | "acquiring"
    | "loading"
    | "selecting"
    | "calibrating"
    | "registering"
    | "qualifying"
    | "publishing"
    | "complete";
  message: string;
  result_url: string | null;
  availability: {
    timing?: "pending" | "ready" | "unavailable";
    reference?: "pending" | "ready" | "unavailable";
    distance?: "pending" | "ready" | "unavailable";
    elapsed?: "pending" | "ready" | "unavailable";
    observations?: "pending" | "ready" | "unavailable";
  };
  error: ErrorDetail | null;
  retry_after_ms: number | null;
}
/**
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "ObservationsEnvelope".
 */
export interface ObservationsEnvelope {
  schema_version: 1;
  revision: string;
  data: Observations;
}
/**
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "Observations".
 */
export interface Observations {
  comparison_id: string;
  reference_id: string;
  zone_id: number;
  observations: Measurement[];
  downstream: Measurement[];
  reasons: Reason[];
}
/**
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "Measurement".
 */
export interface Measurement {
  quantity: string;
  label: string;
  phase: string;
  scope: "A" | "B" | "pair" | "cohort";
  unit: string;
  value: number | null;
  range_low: number | null;
  range_high: number | null;
  range_kind: ("sampling" | "method" | "envelope" | "lap_variability" | "statistical") | null;
  per_method: {
    [k: string]: number | null;
  };
  resolution: number | null;
  samples: Samples;
  missing: string[];
  evidence_level: "measured" | "supported" | "exploratory" | "unavailable";
  limitations: string[];
  provenance: Provenance;
  claim_id: string | null;
  offset_m: number | null;
  station_m: number | null;
}
/**
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "Samples".
 */
export interface Samples {
  n_a: number | null;
  n_b: number | null;
  spatial_step_m: number | null;
}
/**
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "ReferenceEnvelope".
 */
export interface ReferenceEnvelope {
  schema_version: 1;
  revision: string;
  data: Reference;
}
/**
 * The circuit reference. `tier` records how it was built: research (laps of other teams,
 * with the research calibration), relaxed (laps of all teams) or relaxed_any (any lap with
 * position data). Every tier is checked against the laps' own path length.
 *
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "Reference".
 */
export interface Reference {
  reference_id: string;
  session_id: string;
  circuit_id: string | null;
  length_m: number;
  rotation_deg: number;
  line: ReferencePoint[];
  timing_lines: TimingLine[];
  markers: Marker[];
  zones: Zone[];
  provenance: Provenance;
  tier: "research" | "relaxed" | "relaxed_any";
}
/**
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "ReferencePoint".
 */
export interface ReferencePoint {
  station_m: number;
  x_m: number;
  y_m: number;
}
/**
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "TimingLine".
 */
export interface TimingLine {
  label: string;
  station_m: number | null;
  basis: "reference_boundary" | "registered_timing_line";
}
/**
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "Marker".
 */
export interface Marker {
  station_m: number;
  x_m: number;
  y_m: number;
  label: string;
  offset_m: number;
  source_ref: string;
}
/**
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "Zone".
 */
export interface Zone {
  zone_id: number;
  label: string;
  corner_labels: string[];
  start_m: number;
  end_m: number;
  entry_m: number | null;
  min_speed_ref_m: number;
  exit_m: number | null;
}
/**
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "SelectionBody".
 */
export interface SelectionBody {
  mode: "official" | "free";
  battle?: ("A" | "B" | "C") | null;
  lap_a?: string | null;
  lap_b?: string | null;
}
/**
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "SeriesEnvelope".
 */
export interface SeriesEnvelope {
  schema_version: 1;
  revision: string;
  data: Series;
}
/**
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "Series".
 */
export interface Series {
  comparison_id: string;
  reference_id: string | null;
  axis: "distance" | "elapsed";
  channels: ChannelInfo[];
  roles: {
    A: LapSeries | null;
    B: LapSeries | null;
  };
  provenance: Provenance;
}
/**
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "LapSeries".
 */
export interface LapSeries {
  lap_id: string;
  coverage: {
    [k: string]: [number, number][];
  };
  points: Point[];
}
/**
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "Point".
 */
export interface Point {
  station_m: number | null;
  elapsed_ms: number | null;
  values: {
    speed_kmh?: boolean | number | null;
    throttle_pct?: boolean | number | null;
    brake?: boolean | number | null;
    gear?: boolean | number | null;
    rpm?: boolean | number | null;
    drs_code?: boolean | number | null;
  };
  break_before: (("speed_kmh" | "throttle_pct" | "brake" | "gear" | "rpm" | "drs_code") | "position")[];
}
/**
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "SessionDetailsEnvelope".
 */
export interface SessionDetailsEnvelope {
  schema_version: 1;
  revision: string;
  data: SessionDetails;
}
/**
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "SessionDetails".
 */
export interface SessionDetails {
  session: SessionSummary;
  drivers: Driver[];
  laps: Lap[];
  battles: Battle[];
  provenance: Provenance;
}
/**
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "Driver".
 */
export interface Driver {
  driver_id: string;
  car_number: string;
  code: string;
  name: string | null;
  team: string | null;
}
/**
 * status "rejected" means a deciding lap could not be identified (see `reasons`).
 *
 * derivation: discovery (research battle discovery) or provider_fallback (built directly
 * from the provider classification when discovery could not run).
 *
 * This interface was referenced by `TracksideContractV1`'s JSON-Schema
 * via the `definition` "Battle".
 */
export interface Battle {
  battle_id: string;
  code: "A" | "B" | "C";
  title: string;
  segment: "Q1" | "Q2" | "Q3";
  derivation: "discovery" | "provider_fallback";
  status: "complete" | "limited" | "rejected";
  lap_ids: {
    A: string | null;
    B: string | null;
  };
  classification: Classification;
  reasons: Reason[];
}
