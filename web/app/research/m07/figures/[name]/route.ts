/**
 * Published M07 figures, served unchanged from docs/research/m07/ for the
 * chapter's figure strip. Allowlisted and read-only. The run figures share
 * file names across sessions, so each is served under its run's name
 * in lower case (montreal-2024_a_01_circuit_speed_maps.png and so on): proxy.ts
 * lower-cases every /research path, so a served name must already be lower case.
 * The three timing figures (m07_A_07_timing.png for Montréal 2024 and Las
 * Vegas 2026, m07_B_07_timing.png for Shanghai 2024) are deliberately absent:
 * they draw model gap curves between timing lines (publication policy v2.0:
 * a precise section time gain or loss is not published), so they stay in the
 * research record and answer 404 here.
 */
import { figureParams, serveFigure } from "@/components/lab/figures";

const ALLOWED: Record<string, string> = {
  "m07_acceptance_matrix.png": "m07/figures/m07_acceptance_matrix.png",
  "montreal-2024_a_01_circuit_speed_maps.png": "m07/runs/montreal-2024/A/figures/m07_A_01_circuit_speed_maps.png",
  "baku-2026_c_02_lap_overlay.png": "m07/runs/baku-2026/C/figures/m07_C_02_lap_overlay.png",
  "baku-2026_c_03_corner_atlas_p1.png": "m07/runs/baku-2026/C/figures/m07_C_03_corner_atlas_p1.png",
  "baku-2026_a_01_circuit_speed_maps.png": "m07/runs/baku-2026/A/figures/m07_A_01_circuit_speed_maps.png",
  "baku-2026_a_04_corner_phase_summary.png": "m07/runs/baku-2026/A/figures/m07_A_04_corner_phase_summary.png",
  "baku-2026_a_05_event_locations.png": "m07/runs/baku-2026/A/figures/m07_A_05_event_locations.png",
  "baku-2026_a_08_data_quality.png": "m07/runs/baku-2026/A/figures/m07_A_08_data_quality.png",
  "portimao-2021_a_01_circuit_speed_maps.png": "m07/runs/portimao-2021/A/figures/m07_A_01_circuit_speed_maps.png",
  "suzuka-2025_a_06_following_straights.png": "m07/runs/suzuka-2025/A/figures/m07_A_06_following_straights.png",
};

export function generateStaticParams() {
  return figureParams(ALLOWED);
}

export async function GET(_req: Request, ctx: RouteContext<"/research/m07/figures/[name]">) {
  const { name } = await ctx.params;
  return serveFigure(ALLOWED, name);
}
