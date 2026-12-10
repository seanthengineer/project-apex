// The deterministic key takeaway.
//
// The headline comes from the official timing delta alone (role A minus role B). Body sentences
// name measured descriptive differences for the selected zone, taken from the backend's pair
// records, and never more than three. Wording is descriptive: no causes, no time allocation.

import type { Comparison, Role, ZoneObservations } from "./contract";
import { magnitude, sectorTime, displayUnit } from "./format";
import { CORNER_TIME, inspectorRows, pairReading } from "./observations";

export type Takeaway = { headline: string; body: string[]; caveats: string[] };

export const CORNER_TIME_CAVEAT =
  "Corner-time allocation is unavailable: these observations do not show where lap time was gained.";
export const SYNTHETIC_CAVEAT = "Synthetic development data.";

const MAX_BODY_SENTENCES = 3;

function headline(c: Comparison, names: Record<Role, { code: string }>): string {
  const ms = c.timing_delta?.lap_ms;
  if (ms === null || ms === undefined || !Number.isFinite(ms)) return "Official lap-time difference unavailable";
  const rounded = Math.round(ms);
  if (rounded === 0) return "Level on official lap time";
  const faster = rounded < 0 ? names.A.code : names.B.code;
  return `${faster} was ${sectorTime(Math.abs(rounded))} s faster on the official lap time`;
}

/** Backend labels are lower case sentences; leave any acronym or capitalised phrase alone. */
function lowerFirst(label: string): string {
  return /^[A-Z][a-z]/.test(label) ? label[0].toLowerCase() + label.slice(1) : label;
}

function listJoin(items: string[]): string {
  if (items.length <= 1) return items.join("");
  return `${items.slice(0, -1).join(", ")} and ${items[items.length - 1]}`;
}

function zoneBody(
  zone: ZoneObservations,
  zoneLabel: string | null,
  names: Record<Role, { code: string }>,
): string[] {
  const where = zoneLabel ? `In ${zoneLabel}` : "In the selected zone";
  const directional: string[] = [];
  const within: string[] = [];
  for (const row of inspectorRows(zone)) {
    if (row.quantity === CORNER_TIME || !row.pair) continue;
    const reading = pairReading(row.pair);
    if (reading.kind === "within") {
      within.push(lowerFirst(row.label));
      continue;
    }
    // Only a measured, directional pair becomes a sentence. Exploratory ranges stay in the table.
    if (reading.kind !== "directional" || row.pair.evidence_level !== "measured" || row.pair.value === null) continue;
    const { text, zero } = magnitude(Math.abs(row.pair.value), row.pair.unit, row.pair.resolution);
    if (zero) continue;
    const unit = displayUnit(row.pair.unit);
    const amount = unit ? `${text} ${unit}` : text;
    // Event positions are stations along the lap; every other quantity is a level.
    const word = row.pair.unit === "m" ? (row.pair.value > 0 ? "later" : "earlier") : row.pair.value > 0 ? "higher" : "lower";
    directional.push(`${where}, ${names.A.code}'s ${lowerFirst(row.label)} was ${amount} ${word} (Measured).`);
  }

  const sentences: string[] = [];
  // Reserve one of the three sentences for the within-resolution quantities when there are any.
  const room = within.length > 0 ? MAX_BODY_SENTENCES - 1 : MAX_BODY_SENTENCES;
  sentences.push(...directional.slice(0, room));
  if (within.length > 0) sentences.push(`${where}, no resolved difference for ${listJoin(within)}.`);
  return sentences;
}

export function takeaway(
  c: Comparison,
  names: Record<Role, { code: string; name: string }>,
  zone: ZoneObservations | null,
  zoneLabel: string | null,
): Takeaway {
  const caveats: string[] = [CORNER_TIME_CAVEAT];
  if (c.provenance.data_kind === "synthetic") caveats.push(SYNTHETIC_CAVEAT);

  if (c.status === "rejected") {
    return {
      headline: "This battle cannot be compared",
      body: c.reasons.map((r) => r.message),
      caveats,
    };
  }

  const body = zone ? zoneBody(zone, zoneLabel, names) : [];
  const reasons = c.status === "limited" ? c.reasons.map((r) => r.message) : [];
  return { headline: headline(c, names), body, caveats: [...reasons, ...caveats] };
}
