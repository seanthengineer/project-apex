/**
 * Published M04 figures, served unchanged from docs/research/m04/figures/ for
 * the chapter's figure strip. Allowlisted and read-only.
 * m04_06_timing_limits.png is deliberately absent: it draws a model-dependent
 * cumulative ΔT and zone time allocations (publication policy v2.0,
 * Unavailable), so it stays in the research record and answers 404 here.
 */
import { figureParams, serveFigure } from "@/components/lab/figures";

const ALLOWED = {
  "m04_01_speed_maps.png": "m04/figures/m04_01_speed_maps.png",
  "m04_02_brake_throttle_accel_maps.png": "m04/figures/m04_02_brake_throttle_accel_maps.png",
  "m04_03_full_lap_overlay.png": "m04/figures/m04_03_full_lap_overlay.png",
  "m04_04_corner_deep_dive.png": "m04/figures/m04_04_corner_deep_dive.png",
  "m04_05_corner_summary.png": "m04/figures/m04_05_corner_summary.png",
  "m04_07_corner_atlas.png": "m04/figures/m04_07_corner_atlas.png",
} as const;

export function generateStaticParams() {
  return figureParams(ALLOWED);
}

export async function GET(_req: Request, ctx: RouteContext<"/research/m04/figures/[name]">) {
  const { name } = await ctx.params;
  return serveFigure(ALLOWED, name);
}
