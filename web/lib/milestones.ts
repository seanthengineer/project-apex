/**
 * Research chapter registry for the website navigation.
 *
 * Source of truth: `milestones/README.md` (chapter questions) and each
 * `research/<id>/README.md` (titles). Status lines restate the recorded
 * verdicts in those files; they must never be upgraded here. Edit the
 * research record first, then mirror it in this file.
 *
 * Public copy rule: no em dashes.
 */

export type ChapterState =
  | "complete"
  | "complete-with-open-limits"
  | "in-progress";

export interface Chapter {
  /** URL segment, lower case, e.g. "m08a". */
  slug: string;
  /** Display code, e.g. "M08A". */
  code: string;
  title: string;
  /** Engineering question, from milestones/README.md. */
  question: string;
  /** Contribution summary, from milestones/README.md. */
  contribution: string;
  state: ChapterState;
  /** Short, accurate status line. */
  status: string;
  /** Repository path of the full chapter record. */
  source: string;
  /** Code of the chapter this one supplements, if any. */
  supplements?: string;
}

export const CHAPTERS: readonly Chapter[] = [
  {
    slug: "m01",
    code: "M01",
    title: "First telemetry comparison",
    question: "What can I measure from a qualifying lap?",
    contribution:
      "FastF1 acquisition, exploratory speed, throttle, brake and gear plots, and provenance conventions.",
    state: "complete",
    status: "Complete. Exploratory comparison, no location or cause established.",
    source: "research/m01/README.md",
  },
  {
    slug: "m02",
    code: "M02",
    title: "Spatial and timing alignment",
    question: "How do I compare the same section of circuit between laps?",
    contribution:
      "Track registration methods, synthetic tests, error and uncertainty analysis.",
    state: "complete-with-open-limits",
    status: "Complete. Validation gate not met.",
    source: "research/m02/README.md",
  },
  {
    slug: "m03",
    code: "M03",
    title: "Decisive qualifying battles",
    question: "Which laps actually determined pole or progression?",
    contribution:
      "Rules-aware identification of the pole and knockout-boundary battles.",
    state: "complete",
    status: "Complete. Battle discovery from official classification.",
    source: "research/m03/README.md",
  },
  {
    slug: "m04",
    code: "M04",
    title: "Two-driver corner atlas",
    question:
      "What differs at entry, minimum speed, exit and the following straight?",
    contribution: "Shared-reference corner atlas and telemetry comparisons.",
    state: "complete-with-open-limits",
    status:
      "Complete. Development result, not independently validated. Local time allocation mostly unresolved.",
    source: "research/m04/README.md",
  },
  {
    slug: "m05",
    code: "M05",
    title: "Corner dynamics and repeatability",
    question: "Which differences persist across repeated qualifying laps?",
    contribution:
      "Repeatability, cleaning checks, downstream profiles and counterexamples.",
    state: "complete-with-open-limits",
    status:
      "Complete. Development result, not independently validated. All zone time allocations unresolved.",
    source: "research/m05/README.md",
  },
  {
    slug: "m06",
    code: "M06",
    title: "Cross-circuit registration accuracy",
    question:
      "How reliable are timing and registration estimates across circuits?",
    contribution:
      "Cross-circuit scoring, sensitivity tests and unresolved timing limits.",
    state: "complete-with-open-limits",
    status: "Complete as a development milestone. Validation blocked.",
    source: "research/m06/README.md",
  },
  {
    slug: "m07",
    code: "M07",
    title: "Multi-season qualifying comparison backend",
    question:
      "Can one backend combine official battles with full corner analysis across seasons?",
    contribution:
      "Verified multi-season comparison backend, FIA checks, figures and an explicit acceptance result.",
    state: "complete-with-open-limits",
    status:
      "Software verified. 36 of 41 eligible battles complete (87.8%), below the 90% target.",
    source: "research/m07/README.md",
  },
  {
    slug: "m08",
    code: "M08",
    title: "Timing integrity and prospective evaluation",
    question:
      "Can the circuit reference and the official timing labels be trusted?",
    contribution:
      "Position-feed fault screens, timing-label counterfactuals and a frozen evaluation on six unopened circuits.",
    state: "complete-with-open-limits",
    status:
      "Software verified. Research acceptance not met as a whole. Provider-label question unresolved.",
    source: "research/m08/README.md",
  },
  {
    slug: "m08a",
    code: "M08A",
    title: "Qualifying every claim by the evidence it depends on",
    question: "Which findings can be presented, and how precisely?",
    contribution:
      "Claim-level evidence governance, target-lap integrity metadata and further verification. All M08 verdicts unchanged.",
    state: "complete-with-open-limits",
    status: "Complete. Supplements M08; does not change its verdicts.",
    source: "research/m08a/README.md",
    supplements: "M08",
  },
  {
    slug: "m09",
    code: "M09",
    title: "Advanced corner performance analysis",
    question:
      "What do braking, corner speed, throttle and gear say about decisive battles across sessions?",
    contribution:
      "Six-phase corner backend, evidence gate, repeated-lap cohorts and three pre-registered hypotheses on six sessions.",
    state: "complete-with-open-limits",
    status:
      "Engineering release. Development panel, not independently validated. H1 and H2 pass as associations; H3 not evaluable.",
    source: "research/m09/README.md",
  },
] as const;

export const STATE_LABEL: Record<ChapterState, string> = {
  complete: "Complete",
  "complete-with-open-limits": "Complete, open limits",
  "in-progress": "In progress",
};

/**
 * True for the Research Lab gallery and its chapter pages only. A missing
 * address under /research serves the prerendered not-found page, which
 * carries no research chrome, so it must not be read as research.
 */
export function isResearchPage(pathname: string): boolean {
  if (pathname === "/research") return true;
  const slug = pathname.startsWith("/research/") ? pathname.slice("/research/".length) : null;
  return slug !== null && CHAPTERS.some((chapter) => chapter.slug === slug);
}

export function getChapter(slug: string): Chapter | undefined {
  return CHAPTERS.find((c) => c.slug === slug.toLowerCase());
}

export function getNeighbours(slug: string): {
  previous?: Chapter;
  next?: Chapter;
} {
  const i = CHAPTERS.findIndex((c) => c.slug === slug);
  if (i < 0) return {};
  return { previous: CHAPTERS[i - 1], next: CHAPTERS[i + 1] };
}
