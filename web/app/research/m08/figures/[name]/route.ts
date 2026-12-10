/**
 * Published M08 figures, served unchanged from docs/research/m08/figures/ for
 * the chapter's figure strip. Allowlisted and read-only. All thirteen are
 * shown: each is sector-level, position-level or a schematic, and none
 * prints a corner or zone time.
 */
import { figureParams, serveFigure } from "@/components/lab/figures";

const FILES = [
  "m08_01_hockenheim_mechanism.png",
  "m08_02_position_survey.png",
  "m08_03_synthetic_detection.png",
  "m08_04_reference_impact.png",
  "m08_05_hockenheim_influence.png",
  "m08_06_r0_pathways.png",
  "m08_07_r0_absorption.png",
  "m08_08_r0_absorption_forest.png",
  "m08_09_prospective_circuits.png",
  "m08_10_prospective_distributions.png",
  "m08_11_band_coverage.png",
  "m08_12_failures_and_retention.png",
  "m08_13_r0_pathway_map.png",
] as const;

const ALLOWED = Object.fromEntries(FILES.map((f) => [f, `m08/figures/${f}`]));

export function generateStaticParams() {
  return figureParams(ALLOWED);
}

export async function GET(_req: Request, ctx: RouteContext<"/research/m08/figures/[name]">) {
  const { name } = await ctx.params;
  return serveFigure(ALLOWED, name);
}
