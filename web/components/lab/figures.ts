/**
 * Research Lab chapters M03 to M09: published research figures, served
 * unchanged from docs/research/ through each chapter's allowlisted,
 * read-only figures route (app/research/<chapter>/figures/[name]/route.ts),
 * as the M01 and M02 routes serve theirs. Files are never copied or modified.
 * Server only.
 */
import { readFile } from "node:fs/promises";
import path from "node:path";
import { DOCS } from "./data";

/** Served name to the published file, relative to docs/research/. */
export type FigureAllowlist = Readonly<Record<string, string>>;

export const figureParams = (allowed: FigureAllowlist) => Object.keys(allowed).map((name) => ({ name }));

export async function serveFigure(allowed: FigureAllowlist, name: string): Promise<Response> {
  const rel = Object.hasOwn(allowed, name) ? allowed[name] : undefined;
  if (!rel) return new Response("Not found", { status: 404 });
  const body = await readFile(path.join(DOCS, "research", rel));
  return new Response(new Uint8Array(body), {
    headers: { "Content-Type": "image/png", "Cache-Control": "public, max-age=3600" },
  });
}
