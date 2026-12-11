// Pure helpers for the Trackside workstation shell: labels, grouping, name layout, the highest
// sampled speed and the screen-reader stage message. No React, no DOM.
//
// Nothing here computes a difference between laps. Differences come from the backend only.

import type { Battle, Lap, Role, Series, TimingValue } from "./contract";
import { UNAVAILABLE, lapTime } from "./format";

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

/** "Lap 14 · 1:26.995 · Soft, 3 laps", plus the reason when the lap cannot be chosen. */
export function lapOptionLabel(lap: Lap): string {
  const parts = [`Lap ${lap.lap_number}`, lapTime(lap.timing.lap.value_ms)];
  const compound = compoundName(lap.context.tyre_compound);
  const age = lap.context.tyre_life_laps;
  if (compound && age !== null) parts.push(`${compound}, ${lapsText(age)}`);
  else if (compound) parts.push(compound);
  else if (age !== null) parts.push(lapsText(age));
  if (!lap.selectable) {
    parts.push(`not selectable: ${lap.reasons[0]?.message ?? "no reason recorded"}`);
  }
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

/** The quickest selectable lap, to prefill the lap select when a driver is chosen. */
export function quickestSelectable(laps: Lap[]): Lap | null {
  let best: Lap | null = null;
  for (const lap of laps) {
    const ms = lap.timing.lap.value_ms;
    if (!lap.selectable || ms === null) continue;
    if (best === null || ms < (best.timing.lap.value_ms ?? Infinity)) best = lap;
  }
  return best ?? laps.find((l) => l.selectable) ?? null;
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

/** Fixed names for the provider's track status codes. Anything else reads "Code N". */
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
export function trackStatusLabel(code: string | null): string {
  if (code === null) return UNAVAILABLE;
  const symbols = [...new Set([...code].filter((ch) => !/[\s,;]/.test(ch)))];
  if (symbols.length === 0) return UNAVAILABLE;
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
  if (s.connection === "disabled") return "The private Trackside data service is not connected.";
  if (s.connection === "error") return s.catalogueMessage ?? "Trackside could not load its catalogue.";
  if (s.sessionStatus === "loading") return s.sessionMessage ?? "Loading the session.";
  if (s.sessionStatus === "error" || s.sessionStatus === "unavailable") {
    return s.sessionMessage ?? "This session could not be loaded.";
  }
  switch (s.comparisonStatus) {
    case "rejected":
      return `This battle cannot be compared. ${s.comparisonMessage ?? ""}`.trim();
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
