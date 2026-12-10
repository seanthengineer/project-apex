/**
 * Published M05 figures (as corrected 26 Nov 2026), served unchanged from
 * docs/research/m05/figures/ for the chapter's figure strip. Allowlisted and
 * read-only. m05_07_integrated_summary.png is deliberately absent: it draws
 * model-dependent zone-time differences (publication policy v2.0,
 * Unavailable), so it stays in the research record and answers 404 here.
 */
import { figureParams, serveFigure } from "@/components/lab/figures";

const ALLOWED = {
  "m05_01_dataset_audit.png": "m05/figures/m05_01_dataset_audit.png",
  "m05_02_repeatability_maps.png": "m05/figures/m05_02_repeatability_maps.png",
  "m05_03_multilap_overlay.png": "m05/figures/m05_03_multilap_overlay.png",
  "m05_04_entry_braking_minimum.png": "m05/figures/m05_04_entry_braking_minimum.png",
  "m05_05_corner_exit.png": "m05/figures/m05_05_corner_exit.png",
  "m05_06_exit_to_straight.png": "m05/figures/m05_06_exit_to_straight.png",
} as const;

export function generateStaticParams() {
  return figureParams(ALLOWED);
}

export async function GET(_req: Request, ctx: RouteContext<"/research/m05/figures/[name]">) {
  const { name } = await ctx.params;
  return serveFigure(ALLOWED, name);
}
