/**
 * Published M03 figures, served unchanged from docs/research/m03/figures/ for
 * the chapter's "published figures" strip. Allowlisted and read-only.
 * All six are official timing only, with exact times for battle drivers alone.
 */
import { figureParams, serveFigure } from "@/components/lab/figures";

const ALLOWED = {
  "m03_01_battle_overview.png": "m03/figures/m03_01_battle_overview.png",
  "m03_02_margin_comparison.png": "m03/figures/m03_02_margin_comparison.png",
  "m03_03_classification_ladders.png": "m03/figures/m03_03_classification_ladders.png",
  "m03_04_advancement_boundaries.png": "m03/figures/m03_04_advancement_boundaries.png",
  "m03_05_lap_selection_evidence.png": "m03/figures/m03_05_lap_selection_evidence.png",
  "m03_06_gap_context.png": "m03/figures/m03_06_gap_context.png",
} as const;

export function generateStaticParams() {
  return figureParams(ALLOWED);
}

export async function GET(_req: Request, ctx: RouteContext<"/research/m03/figures/[name]">) {
  const { name } = await ctx.params;
  return serveFigure(ALLOWED, name);
}
