/**
 * Published M09 figures, served unchanged from docs/research/m09/figures/ for
 * the chapter's figure strip. Allowlisted and read-only. All seven are shown:
 * each draws speeds, gears, event brackets or evidence levels, and none draws
 * a corner or zone time.
 *
 * Served under lower-case names: proxy.ts lower-cases every /research path,
 * so the original mixed-case file names would never reach this route.
 */
import { figureParams, serveFigure } from "@/components/lab/figures";

const P1 = "m09/figures/m09_P1_2020_Tuscan_Grand_Prix";

const ALLOWED: Record<string, string> = {
  "m09_a_full_circuit.png": `${P1}_A_full_circuit.png`,
  "m09_b_synchronized_telemetry.png": `${P1}_B_synchronized_telemetry.png`,
  "m09_c_corner_anatomy_z1.png": `${P1}_C_corner_anatomy_Z1.png`,
  "m09_d_exit_to_straight.png": `${P1}_D_exit_to_straight.png`,
  "m09_e_repeated_laps.png": `${P1}_E_repeated_laps.png`,
  "m09_f_measurement_integrity.png": "m09/figures/m09_F_measurement_integrity.png",
  "m09_g_cross_circuit.png": "m09/figures/m09_G_cross_circuit.png",
};

export function generateStaticParams() {
  return figureParams(ALLOWED);
}

export async function GET(_req: Request, ctx: RouteContext<"/research/m09/figures/[name]">) {
  const { name } = await ctx.params;
  return serveFigure(ALLOWED, name);
}
