// Trackside v1 wire contract, as the frontend names it.
// The shapes come from contract.gen.ts (generated from contracts/trackside/v1 by
// `npm run trackside:types`); this file only gives them stable, friendly names.

import type {
  Battle as GenBattle,
  Catalogue as GenCatalogue,
  ChannelInfo as GenChannelInfo,
  Classification as GenClassification,
  Comparison as GenComparison,
  Driver as GenDriver,
  Duration as GenDuration,
  ErrorDetail as GenErrorDetail,
  Job as GenJob,
  Lap as GenLap,
  LapContext as GenLapContext,
  LapSeries as GenLapSeries,
  LapWeather as GenLapWeather,
  Marker as GenMarker,
  Measurement as GenMeasurement,
  Observations as GenObservations,
  Point as GenPoint,
  Provenance as GenProvenance,
  Reason as GenReason,
  Reference as GenReference,
  ReferencePoint as GenReferencePoint,
  SelectionBody as GenSelectionBody,
  Series as GenSeries,
  SessionDetails as GenSessionDetails,
  SessionSummary as GenSessionSummary,
  Timing as GenTiming,
  TimingDelta as GenTimingDelta,
  TimingLine as GenTimingLine,
  TimingValue as GenTimingValue,
  Zone as GenZone,
} from "./contract.gen";

export type Catalogue = GenCatalogue;
export type SessionSummary = GenSessionSummary;
export type SessionDetails = GenSessionDetails;
export type Driver = GenDriver;
export type Duration = GenDuration;
export type Lap = GenLap;
export type LapContext = GenLapContext;
export type LapWeather = GenLapWeather;
export type Battle = GenBattle;
export type Comparison = GenComparison;
export type ChannelInfo = GenChannelInfo;
/** A channel registry key such as `speed_kmh` or `brake`. */
export type ChannelKey = GenChannelInfo["key"];
export type Reference = GenReference;
export type RefPoint = GenReferencePoint;
export type TimingLine = GenTimingLine;
export type Marker = GenMarker;
export type Zone = GenZone;
export type Series = GenSeries;
export type LapSeries = GenLapSeries;
export type SeriesPoint = GenPoint;
export type ZoneObservations = GenObservations;
export type Measurement = GenMeasurement;
export type Job = GenJob;
export type Provenance = GenProvenance;
export type Reason = GenReason;
export type Timing = GenTiming;
export type TimingValue = GenTimingValue;
export type TimingDelta = GenTimingDelta;
export type Classification = GenClassification;
export type ErrorDetail = GenErrorDetail;

/** Every successful JSON response: `{schema_version: 1, revision, data}`. */
export type Envelope<T> = { schema_version: 1; revision: string; data: T };

/** Failure body: `{schema_version, error:{code, message, retryable, details}}`. */
export type FailureEnvelope = { schema_version: 1; error: ErrorDetail };

/** contracts/trackside/v1/fixtures/workstation.json: synthetic responses keyed by API path. */
export type FixtureFile = {
  label: string;
  /** Keys are API paths relative to /api/trackside/v1 (a leading slash is allowed), query included. */
  responses: Record<string, unknown>;
  /** A sample retryable failure envelope. */
  error: FailureEnvelope;
};

/** Role A is the first lap of the pair; every difference is A minus B. */
export type Role = "A" | "B";

/** A comparison request: an Official Battle, or two explicit laps of one session. */
export type Selection =
  | { mode: "official"; battle: "A" | "B" | "C" }
  | { mode: "free"; lap_a: string; lap_b: string };

export type SelectionBody = GenSelectionBody;
