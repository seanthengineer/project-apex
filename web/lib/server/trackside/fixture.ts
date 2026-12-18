import { readFile } from "node:fs/promises";
import path from "node:path";

/** contracts/trackside/v1/fixtures/workstation.json, read from the repository beside web/. */
export const CONTRACT_FIXTURE = path.join(process.cwd(), "..", "contracts", "trackside", "v1", "fixtures", "workstation.json");

/** The synthetic workstation fixture, only in a build made with NEXT_PUBLIC_TRACKSIDE_FIXTURE=1. */
export async function fixtureResponse(file = CONTRACT_FIXTURE): Promise<Response> {
  if (process.env.NEXT_PUBLIC_TRACKSIDE_FIXTURE !== "1") {
    return new Response("Not found", { status: 404, headers: { "Cache-Control": "no-store" } });
  }
  const body = await readFile(/* turbopackIgnore: true */ file);
  return new Response(new Uint8Array(body), {
    headers: { "Content-Type": "application/json", "Cache-Control": "no-store" },
  });
}
