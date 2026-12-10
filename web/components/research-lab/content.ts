/**
 * The Research Lab's nine exhibition entries (approved in Prototype 02).
 *
 * Owner direction of 5 December 2026 (final gallery revision): the Research
 * Lab presents nine scientific investigations, M01 to M09.
 *   - Descriptions are the owner-approved academic objectives, verbatim. They
 *     state what each chapter investigates, not its results or status.
 *   - Each plate carries a short subject label instead of a progress status.
 *     Findings, limitations and statuses stay in the reports and chapter
 *     pages, which are unchanged.
 *   - Titles are the owner's gallery titles. The chapter registry
 *     (lib/milestones.ts), and so /research, keeps its own titles.
 *   - M08A is not a separate entry: it is part of M08, and its own record and
 *     route (/research/m08a) are unchanged.
 *   - M10 (this website) is part of the development roadmap, not a research
 *     chapter, so it is not in the gallery. Its drawing stays in art/plates.tsx.
 * Public copy rule: no em dashes.
 */
import { CHAPTERS } from "@/lib/milestones";

/** Plate boards: "graphite" is the Jet Black board, "ivory" the light one (owner's corrections, 10 December 2026). */
export type Material = "graphite" | "ivory";

export interface ExhibitEntry {
  slug: string;
  code: string;
  title: string;
  /** Short scientific subject printed on the plate (not a status). */
  subject: string;
  /** One or two sentences: what the chapter investigates. */
  description: string;
  /** Short context printed on the plate (session, scope). */
  context: string;
  material: Material;
  /** Accessible description of the plate's drawing. */
  artLabel: string;
  /** Supplementary records folded into this entry (M08A in M08). */
  includes?: { slug: string; code: string; title: string };
}

/** Chapters that are not gallery entries. */
const NOT_IN_GALLERY = new Set(["m08a", "m10"]);

const TEXT: Record<
  string,
  Pick<ExhibitEntry, "title" | "subject" | "description" | "context" | "material" | "artLabel">
> = {
  m01: {
    title: "First telemetry comparison",
    subject: "Lap telemetry",
    description:
      "Investigating what speed, throttle, braking state and gear telemetry reveal about differences between two qualifying laps.",
    context: "Suzuka 2025",
    material: "graphite",
    artLabel:
      "Drawing from measured telemetry: Verstappen's lap 16 and Norris's lap 14 speed traces at Suzuka 2025 qualifying, each on its own distance axis, with throttle, brake status and gear strips beneath and the circuit outline from position data.",
  },
  m02: {
    title: "Spatial and timing alignment",
    subject: "Spatial registration",
    description:
      "Exploring how separate laps can be aligned to a shared circuit reference, and how registration errors influence measurement accuracy.",
    context: "Registration",
    material: "ivory",
    artLabel:
      "Schematic drawing: two copies of a section of the Suzuka outline, deliberately offset, registered to one reference path by correspondence vectors, with an uncertainty envelope along the reference. The offsets are illustrative, not measured.",
  },
  m03: {
    title: "Decisive qualifying battles",
    subject: "Qualifying boundaries",
    description:
      "Identifying the laps that determine pole position and qualifying progression through official classification rules and timing evidence.",
    context: "Knockout",
    material: "ivory",
    artLabel:
      "Schematic drawing of a qualifying ladder: twenty positions in Q1, fifteen in Q2 and ten in Q3, with the elimination cuts and the pole boundary marked as the three battles. No real classification is shown.",
  },
  m04: {
    title: "Two-driver corner atlas",
    subject: "Corner atlas",
    description:
      "Examining braking, minimum speed, throttle application and corner-exit behavior using spatially aligned telemetry.",
    context: "Baku 2026",
    material: "graphite",
    artLabel:
      "Schematic drawing of a corner's anatomy in plan: entry and braking, the minimum-speed region, exit and the following straight, with two illustrative speed profiles beneath and bracketed event markers. Not measured data.",
  },
  m05: {
    title: "Corner dynamics and repeatability",
    subject: "Lap repeatability",
    description:
      "Testing whether performance differences persist across repeated qualifying laps and how speed differences develop along subsequent straights.",
    context: "Baku 2026",
    material: "ivory",
    artLabel:
      "Schematic drawing of repeated laps through one corner: two families of ghosted speed profiles with their envelopes, overlapping through the corner and separating on the straight beyond. A counterexample is marked at the minimum: one lap pair's gap that the overlapping envelopes show does not repeat. Illustrative, not measured.",
  },
  m06: {
    title: "Registration accuracy",
    subject: "Timing uncertainty",
    description:
      "Quantifying reconstruction errors across circuits and investigating the uncertainty associated with local timing estimates.",
    context: "12 circuits",
    material: "ivory",
    artLabel:
      "Drawing of the twelve M06 circuits, each outline taken from position data of the session's fastest qualifying lap, set into one common grid of registration frames.",
  },
  m07: {
    title: "Integrated backend research",
    subject: "Integrated analysis",
    description:
      "Developing a reproducible framework that connects official qualifying results with multi-season telemetry and corner-level comparisons.",
    context: "20 sessions",
    material: "graphite",
    artLabel:
      "System drawing of the M07 backend: session inputs and the FIA classification flow through battle discovery, sample cleaning, registration and corner analysis to a status gate with complete, limited and rejected outcomes. A scale shows 36 of 41 eligible battles complete, 87.8 percent, against the 90 percent target.",
  },
  m08: {
    title: "Timing integrity and evidence",
    subject: "Measurement integrity",
    description:
      "Investigating the reliability of position data, official timing labels and the evidence required to support scientific claims.",
    context: "Integrity",
    material: "ivory",
    artLabel:
      "Dependency drawing: the position feed and the official timing labels pass through fault screens and label counterfactuals into the circuit reference. An inner M08A layer records each claim's software, measurement, verdict and eligibility. The provider-label question is marked unresolved.",
  },
  m09: {
    title: "Advanced corner analysis",
    subject: "Corner dynamics",
    description:
      "Examining braking, corner speed, throttle and gear patterns across qualifying battles while evaluating repeatability and measurement uncertainty.",
    context: "6 sessions",
    material: "graphite",
    artLabel:
      "Drawing of the M09 instrument: a schematic speed profile divided into the six corner phases with sampling brackets at each event, an evidence gate of four levels, the Mugello outline from position data, and the hypothesis record: H1 and H2 pass as associations, H3 not evaluable.",
  },
};

export const EXHIBITS: readonly ExhibitEntry[] = CHAPTERS.filter(
  (c) => !NOT_IN_GALLERY.has(c.slug),
).map((c) => {
  const t = TEXT[c.slug];
  if (!t) throw new Error(`No exhibit text for ${c.slug}`);
  const m08a = CHAPTERS.find((x) => x.slug === "m08a");
  return {
    slug: c.slug,
    code: c.code,
    ...t,
    ...(c.slug === "m08" && m08a
      ? { includes: { slug: m08a.slug, code: m08a.code, title: m08a.title } }
      : {}),
  };
});
