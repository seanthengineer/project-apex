/**
 * The five original M01 figures, served unchanged from assets/figures/ for
 * the chapter's "published figures" strip. Allowlisted and read-only: the
 * files are never copied or modified; each is rendered at build time.
 */
import { readFile } from "node:fs/promises";
import path from "node:path";

const ALLOWED = new Set([
  "01_speed_vs_distance.png",
  "02_throttle_brake.png",
  "03_track_map_speed.png",
  "04_gear.png",
  "05_overview_dashboard.png",
]);

export function generateStaticParams() {
  return [...ALLOWED].map((name) => ({ name }));
}

export async function GET(_req: Request, ctx: RouteContext<"/research/m01/figures/[name]">) {
  const { name } = await ctx.params;
  if (!ALLOWED.has(name)) return new Response("Not found", { status: 404 });
  const file = path.join(process.cwd(), "..", "assets", "figures", name);
  const body = await readFile(file);
  return new Response(new Uint8Array(body), {
    headers: { "Content-Type": "image/png", "Cache-Control": "public, max-age=3600" },
  });
}
