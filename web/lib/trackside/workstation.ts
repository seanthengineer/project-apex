// Pure helpers for the Trackside workstation shell: labels, grouping, name layout, the highest
// sampled speed and the screen-reader stage message. No React, no DOM.
//
// Nothing here computes a difference between laps. Differences come from the backend only.

import type { Battle, Comparison, Duration, Lap, LapWeather, Role, Series, SessionDetails, TimingValue } from "./contract";
import { MINUS, UNAVAILABLE, lapTime } from "./format";

export type SectorResult = "faster" | "slower" | undefined;

/** Compare the same whole milliseconds shown in the two sector cells. */
export function sectorResult(value: number | null, opponent: number | null): SectorResult {
  if (value === null || opponent === null || !Number.isFinite(value) || !Number.isFinite(opponent) || value < 0 || opponent < 0) return undefined;
  const ms = Math.round(value);
  const otherMs = Math.round(opponent);
  return ms < otherMs ? "faster" : ms > otherMs ? "slower" : undefined;
}

/** Surname particles that stay with the surname ("de Vries", "van der Garde"). */
const PARTICLES = new Set(["de", "da", "di", "del", "della", "den", "der", "dos", "du", "la", "le", "ten", "ter", "van", "von"]);

/** Given names and surname, with surname particles kept with the surname. */
export function splitName(full: string): { given: string; surname: string } {
  const tokens = full.trim().split(/\s+/).filter(Boolean);
  if (tokens.length <= 1) return { given: "", surname: tokens[0] ?? "" };
  let at = tokens.length - 1;
  while (at > 1 && PARTICLES.has(tokens[at - 1].toLowerCase())) at -= 1;
  return { given: tokens.slice(0, at).join(" "), surname: tokens.slice(at).join(" ") };
}

/** "A · Pole, P1 vs P2 (Q3)". Without both ranks: "B · Q3 advancement (Q2)". */
export function battleLabel(b: Battle): string {
  const { A, B } = b.classification.ranks;
  const ranks = A !== null && B !== null ? `, P${A} vs P${B}` : "";
  return `${b.code} · ${b.title}${ranks} (${b.segment})`;
}

/**
 * A battle as the Battle selector lists it. A battle that could not be identified says so. The
 * one short label "Provider classification" is not repeated here: the lap overview carries it.
 */
export function battleOptionLabel(b: Battle): string {
  if (b.status === "rejected") return `${battleLabel(b)} · Not identified`;
  return b.status === "limited" ? `${battleLabel(b)} · Partially available` : battleLabel(b);
}

function capitalise(text: string): string {
  const t = text.trim().toLowerCase();
  return t ? t[0].toUpperCase() + t.slice(1) : t;
}

/** "Soft" from a provider compound such as "SOFT". Null for an empty value. */
export function compoundName(compound: string | null): string | null {
  if (compound === null || compound.trim() === "") return null;
  return capitalise(compound);
}

export function lapsText(n: number): string {
  return `${n} ${n === 1 ? "lap" : "laps"}`;
}

export const LAP_TIME = "Lap time";
export const TELEMETRY_SPAN = "Telemetry span";

/**
 * The name of a replay length. A provider lap time is "Lap time". The span the car samples cover
 * is "Telemetry span": it is never called a lap time.
 */
export function durationLabel(basis: Duration["basis"]): string {
  return basis === "telemetry_coverage" ? TELEMETRY_SPAN : LAP_TIME;
}

/**
 * One role's replay length: the backend's `durations` entry, else the provider lap time when the
 * backend sent none (an older payload). Null when neither exists.
 */
export function roleDuration(c: Pick<Comparison, "durations" | "roles"> | null | undefined, role: Role): Duration | null {
  const given = c?.durations?.[role] ?? null;
  if (given && Number.isFinite(given.value_ms) && given.value_ms > 0) return given;
  const ms = c?.roles?.[role]?.timing.lap.value_ms ?? null;
  return ms !== null && Number.isFinite(ms) && ms > 0 ? { value_ms: ms, basis: "lap_time" } : null;
}

export const NO_TIME = "No time";

function hasTime(lap: Lap): boolean {
  const ms = lap.timing.lap.value_ms;
  return ms !== null && Number.isFinite(ms) && ms > 0;
}

/**
 * The short tags a lap carries in the selector: its kind ("Out lap", "In lap") and its validity
 * ("Deleted", "Unverified"). A valid timed lap carries none. A lap with no time says "No time"
 * in place of its time, so that is not repeated as a tag. Unverified is never worded as invalid,
 * and deleted is never worded as valid. A value this frontend does not know adds no tag.
 */
export function lapTags(lap: Lap): string[] {
  const tags: string[] = [];
  if (lap.kind === "out_lap") tags.push("Out lap");
  else if (lap.kind === "in_lap") tags.push("In lap");
  if (lap.validity === "deleted") tags.push("Deleted");
  else if (lap.validity === "unverified") tags.push("Unverified");
  return tags;
}

/** "Lap 14 · 1:26.995 · Soft, 3 laps", then the lap's tags ("Out lap", "Deleted") when it has any. */
/**
 * True while the backend is still reading the session's lap telemetry (its details came first).
 * Only then does an unknown lap mean "not checked yet": a provider that never reads lap
 * telemetry leaves it unknown for good.
 */
export function telemetryPending(details: SessionDetails | null | undefined): boolean {
  return details?.session.reasons.some((r) => r.code === "telemetry_pending") ?? false;
}

export function lapOptionLabel(lap: Lap): string {
  return lapChoiceLabel(lap, false);
}

/** `lapOptionLabel`, marking unknown laps while the session's telemetry is `checking`. */
export function lapChoiceLabel(lap: Lap, checking: boolean): string {
  const parts = [`Lap ${lap.lap_number}`, hasTime(lap) ? lapTime(lap.timing.lap.value_ms) : NO_TIME];
  const compound = compoundName(lap.context.tyre_compound);
  const age = lap.context.tyre_life_laps;
  if (compound && age !== null) parts.push(`${compound}, ${lapsText(age)}`);
  else if (compound) parts.push(compound);
  else if (age !== null) parts.push(lapsText(age));
  parts.push(...lapTags(lap));
  if (checking && lap.telemetry === "unknown") parts.push("Checking telemetry");
  else if (!lap.selectable) parts.push("Source data unavailable");
  return parts.join(" · ");
}

export type LapGroup = { segment: string; laps: Lap[] };

/** Laps of one driver, grouped by qualifying segment (Q1, Q2, Q3, then ungrouped) by lap number. */
export function groupLapsBySegment(laps: Lap[]): LapGroup[] {
  const order = ["Q1", "Q2", "Q3"];
  const groups: LapGroup[] = [];
  for (const segment of [...order, "Other"]) {
    const inGroup = laps
      .filter((l) => (l.segment ?? "Other") === segment)
      .sort((a, b) => a.lap_number - b.lap_number);
    if (inGroup.length) groups.push({ segment, laps: inGroup });
  }
  return groups;
}

/** The quickest lap in a list. Only laps with a time are compared. */
function quickest(laps: Lap[]): Lap | null {
  let best: Lap | null = null;
  for (const lap of laps) {
    if (!hasTime(lap)) continue;
    if (best === null || (lap.timing.lap.value_ms as number) < (best.timing.lap.value_ms as number)) best = lap;
  }
  return best;
}

/**
 * The lap to prefill when a driver is chosen: the quickest valid timed lap, else the quickest
 * unverified timed lap, else the quickest lap with any time (a deleted, out or in lap). Null when
 * the driver has no timed lap; the user can pick any lap with usable telemetry.
 */
export function quickestSelectable(laps: Lap[]): Lap | null {
  const usable = laps.filter((lap) => lap.selectable);
  return (
    quickest(usable.filter((l) => l.kind === "timed" && l.validity === "valid")) ??
    quickest(usable.filter((l) => l.kind === "timed" && l.validity === "unverified")) ??
    quickest(usable)
  );
}

/** Intervals that touch (within float noise) count as one uninterrupted interval. */
const JOIN_EPSILON_M = 1e-6;
/** How far a lap's coverage may stop short of the reference start and end. */
export const COVERAGE_END_TOLERANCE_M = 25;

/**
 * True when the speed coverage is one uninterrupted interval (touching intervals merged) that
 * starts within 25 m of the reference start and ends within 25 m of its length. Any gap inside,
 * or a larger shortfall at either end, is not whole-lap coverage.
 */
export function coversWholeLap(coverage: [number, number][] | undefined, lengthM: number): boolean {
  if (!coverage || coverage.length === 0 || !(lengthM > 0)) return false;
  const sorted = [...coverage].sort((a, b) => a[0] - b[0]);
  let reach = sorted[0][1];
  for (const [start, end] of sorted.slice(1)) {
    if (start > reach + JOIN_EPSILON_M) return false;
    reach = Math.max(reach, end);
  }
  return sorted[0][0] <= COVERAGE_END_TOLERANCE_M && reach >= lengthM - COVERAGE_END_TOLERANCE_M;
}

/**
 * The highest speed among the sampled points of one lap in the distance series, in km/h, and only
 * when that lap's speed coverage is one uninterrupted interval that starts within 25 m of the
 * reference start and ends within 25 m of its length (COVERAGE_END_TOLERANCE_M). A lap with a
 * gap, or one that stops short of either end by more, could have its true peak outside the
 * coverage, so it is Unavailable (null), never a lower bound.
 */
export function highestSampledSpeed(series: Series | null, role: Role, lengthM: number | null): number | null {
  if (!series || series.axis !== "distance" || lengthM === null) return null;
  const lap = series.roles[role];
  if (!lap || !coversWholeLap(lap.coverage.speed_kmh, lengthM)) return null;
  let max: number | null = null;
  for (const point of lap.points) {
    const v = point.values.speed_kmh;
    if (typeof v === "number" && Number.isFinite(v) && (max === null || v > max)) max = v;
  }
  return max;
}

/** A speed as the car feed gave it, without invented precision. */
export function speedText(v: number | null): string {
  if (v === null) return UNAVAILABLE;
  return `${Number.isInteger(v) ? v : Number(v.toFixed(1))} km/h`;
}

export type Provenance = {
  source: "fia_verified" | "provider_reported";
  /** The small mark on a value that differs from its column. */
  mark: "FIA" | "Provider";
  /** Full text for the accessible description. */
  description: string;
  /** The quiet caption for a column whose values share this source. */
  caption: string;
};

/** The mark, caption and full text for a timing value, or null when there is no value. */
export function timingProvenance(value: TimingValue): Provenance | null {
  if (value.value_ms === null) return null;
  if (value.source === "fia_verified") {
    return { source: "fia_verified", mark: "FIA", description: "FIA verified", caption: "FIA verified" };
  }
  if (value.source === "provider_reported") {
    return {
      source: "provider_reported",
      mark: "Provider",
      description: "Provider reported, not FIA verified",
      caption: "Provider timing, not FIA verified",
    };
  }
  return null;
}

/** Human-readable flags from the recorded track status. */
const TRACK_STATUS: Record<string, string> = {
  "1": "Track clear",
  "2": "Yellow flag",
  "4": "Safety car",
  "5": "Red flag",
  "6": "VSC deployed",
  "7": "VSC ending",
};

/**
 * The labels for a lap's track status. A lap's TrackStatus concatenates every status seen during
 * the lap and each code is a single digit, so "12" is two codes. Each digit is named once, in
 * order of first appearance: "1 · Track clear, 2 · Yellow flag". An unknown digit reads
 * "Code N". No code at all is Unavailable.
 */
export function trackStatusLabel(code: string | null, includeCodes = true): string {
  if (code === null) return UNAVAILABLE;
  const symbols = [...new Set([...code].filter((ch) => !/[\s,;]/.test(ch)))];
  if (symbols.length === 0) return UNAVAILABLE;
  if (!includeCodes) return symbols.map((symbol) => TRACK_STATUS[symbol]).filter(Boolean).join(", ") || UNAVAILABLE;
  return symbols.map((d) => (TRACK_STATUS[d] ? `${d} · ${TRACK_STATUS[d]}` : `Code ${d}`)).join(", ");
}

/** What a classification's verification means, in words. */
export function verificationText(v: "fia_verified" | "provider_reported" | "unavailable" | undefined): string {
  if (v === "fia_verified") return "FIA verified";
  if (v === "provider_reported") return "Provider reported, not FIA verified";
  return UNAVAILABLE;
}

export type StageInput = {
  connection: "connecting" | "connected" | "disabled" | "error";
  catalogueMessage: string | null;
  sessionStatus: string;
  sessionMessage: string | null;
  comparisonStatus: string;
  comparisonMessage: string | null;
  jobMessage: string | null;
};

/** The one sentence a screen reader hears for the current stage of loading. */
export function stageMessage(s: StageInput): string {
  if (s.connection === "connecting") return "Connecting to Trackside.";
  if (s.connection === "disabled") return "Trackside data is unavailable here.";
  if (s.connection === "error") return s.catalogueMessage ?? "Trackside could not load the list of sessions.";
  if (s.sessionStatus === "loading") return s.sessionMessage ?? "Loading the session.";
  if (s.sessionStatus === "error" || s.sessionStatus === "unavailable") {
    return s.sessionMessage ?? "This session could not be loaded.";
  }
  switch (s.comparisonStatus) {
    case "rejected":
      return s.comparisonMessage ?? "The comparison could not be loaded.";
    case "error":
    case "unavailable":
      return s.comparisonMessage ?? "The comparison could not be loaded.";
    case "idle":
      return "Choose a battle or two laps to compare.";
    default:
      // Loading, or ready while later parts are still being prepared: the job's stage message.
      if (s.jobMessage) return s.jobMessage;
      return s.comparisonStatus === "loading" ? "Loading the comparison." : "Comparison ready.";
  }
}

export type WeatherLabel =
  | "Air temperature"
  | "Track temperature"
  | "Humidity"
  | "Atmospheric pressure"
  | "Wind speed"
  | "Wind direction"
  | "Rainfall";

export type WeatherRow = { label: WeatherLabel; a: string; b: string };

function oneDecimal(value: number | null | undefined, unit: string): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return UNAVAILABLE;
  const digits = Math.abs(value).toFixed(1);
  const signed = value < 0 && Number(digits) !== 0 ? `${MINUS}${digits}` : digits;
  return `${signed} ${unit}`;
}

function directionDeg(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return UNAVAILABLE;
  const rounded = Math.round(value);
  return rounded < 0 || rounded > 360 ? UNAVAILABLE : `${rounded}°`;
}

function rainfallText(value: boolean | null | undefined): string {
  if (typeof value !== "boolean") return UNAVAILABLE;
  return value ? "Yes" : "No";
}

/** The seven FastF1 weather rows for the Conditions tab, in reading order. */
export function weatherRows(
  a: LapWeather | null | undefined,
  b: LapWeather | null | undefined,
): WeatherRow[] {
  return [
    { label: "Air temperature", a: oneDecimal(a?.air_temp_c, "°C"), b: oneDecimal(b?.air_temp_c, "°C") },
    { label: "Track temperature", a: oneDecimal(a?.track_temp_c, "°C"), b: oneDecimal(b?.track_temp_c, "°C") },
    { label: "Humidity", a: oneDecimal(a?.humidity_pct, "%"), b: oneDecimal(b?.humidity_pct, "%") },
    { label: "Atmospheric pressure", a: oneDecimal(a?.pressure_mbar, "mbar"), b: oneDecimal(b?.pressure_mbar, "mbar") },
    { label: "Wind speed", a: oneDecimal(a?.wind_speed_ms, "m/s"), b: oneDecimal(b?.wind_speed_ms, "m/s") },
    { label: "Wind direction", a: directionDeg(a?.wind_direction_deg), b: directionDeg(b?.wind_direction_deg) },
    { label: "Rainfall", a: rainfallText(a?.rainfall), b: rainfallText(b?.rainfall) },
  ];
}
