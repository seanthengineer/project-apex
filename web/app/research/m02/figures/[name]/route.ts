/**
 * Published M02 figures, served unchanged from docs/research/ for the
 * chapter's "published figures" strip, as M01's are. Allowlisted and
 * read-only: the files are never copied or modified; each is rendered at
 * build time.
 *
 * Three of the five are served. m02a_alignment_diagnostics.png and
 * m02b_suzuka_development.png draw a VER-NOR cumulative time difference along
 * the lap, a corner and zone time allocation, which publication policy v2.0
 * makes Unavailable and not shown. They stay in the research record.
 */
import { readFile } from "node:fs/promises";
import path from "node:path";

const ROOT = path.join(process.cwd(), "..", "docs", "research");

/** Served name to the published file. */
const ALLOWED: Record<string, string> = {
  "m02a1_openf1_diagnostics.png": path.join("m02-history", "figures", "m02a1_openf1_diagnostics.png"),
  "m02b_synthetic_study.png": path.join("m02b", "figures", "m02b_synthetic_study.png"),
  "m02b_suzuka_evidence.png": path.join("m02b", "figures", "m02b_suzuka_evidence.png"),
};

export function generateStaticParams() {
  return Object.keys(ALLOWED).map((name) => ({ name }));
}

export async function GET(_req: Request, ctx: RouteContext<"/research/m02/figures/[name]">) {
  const { name } = await ctx.params;
  const rel = Object.hasOwn(ALLOWED, name) ? ALLOWED[name] : undefined;
  if (!rel) return new Response("Not found", { status: 404 });
  const body = await readFile(path.join(ROOT, rel));
  return new Response(new Uint8Array(body), {
    headers: { "Content-Type": "image/png", "Cache-Control": "public, max-age=3600" },
  });
}
