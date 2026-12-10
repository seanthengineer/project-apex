/**
 * Published M06 figures, served unchanged from docs/research/m06/figures/ for
 * the chapter's figure strip. Allowlisted and read-only.
 * m06_11_driver_comparison.png is deliberately absent: it prints a model
 * VER-NOR section-time difference (publication policy v2.0: a precise section
 * time gain or loss is not published), so it stays in the research record and
 * answers 404 here.
 */
import { figureParams, serveFigure } from "@/components/lab/figures";

const FILES = [
  "m06_01_primary_duration_rms.png",
  "m06_02_paired_k0_vs_d.png",
  "m06_03_mechanism_h1.png",
  "m06_04_relative_lag.png",
  "m06_05_adversarial_scenario.png",
  "m06_06_e2_mechanism_gate.png",
  "m06_07_offset_sensitivity.png",
  "m06_08_cross_circuit.png",
  "m06_09_circuit_atlas.png",
  "m06_10_failure_anatomy.png",
  "m06_12_method_ranking.png",
  "m06_13_error_distributions.png",
  "m06_14_uncertainty_calibration.png",
  "m06_15_sensitivity.png",
  "m06_16_falsification.png",
  "m06_17_plausible_but_wrong.png",
  "m06_18_sector_vs_corner.png",
  "m06_19_b50_context.png",
] as const;

const ALLOWED = Object.fromEntries(FILES.map((f) => [f, `m06/figures/${f}`]));

export function generateStaticParams() {
  return figureParams(ALLOWED);
}

export async function GET(_req: Request, ctx: RouteContext<"/research/m06/figures/[name]">) {
  const { name } = await ctx.params;
  return serveFigure(ALLOWED, name);
}
