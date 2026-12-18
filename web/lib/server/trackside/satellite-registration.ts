import { open } from "node:fs/promises";
import { join } from "node:path";

import type { Reference } from "@/lib/trackside/contract";
import { admitImagery, imageryMode } from "./access";
import { automaticSatelliteRegistration, layoutRegistryPath } from "./layout-registration";
import { proxyTrackside } from "./proxy";

const MAX_BYTES = 64 * 1024;
const REF_ID = /^ref-[a-f\d]{32}$/;

/** Reviewed registration files. A public deployment reads only an explicitly configured directory. */
export function registrationDirectory(): string | null {
  const configured = process.env.TRACKSIDE_SATELLITE_REGISTRATION_DIR;
  if (configured) return configured;
  return imageryMode() === "public"
    ? null
    : join(process.cwd(), "..", "outputs", "tmp", "trackside-satellite-registrations");
}

export async function getSatelliteRegistration(request: Request, referenceId: string) {
  const responseHeaders = { "Cache-Control": "private, max-age=60" };

  if (!admitImagery(request).ok) {
    return new Response(null, { status: 403, headers: { "Cache-Control": "no-store" } });
  }
  if (!REF_ID.test(referenceId)) return new Response(null, { status: 404, headers: responseHeaders });

  const directory = registrationDirectory();
  try {
    if (!directory) throw new Error("No reviewed registration files are configured.");
    const file = await open(join(directory, `${referenceId}.json`), "r");
    try {
      const stat = await file.stat();
      const { size } = stat;
      if (stat.isFile() && size > 0 && size <= MAX_BYTES) {
        const buffer = Buffer.alloc(size + 1);
        const { bytesRead } = await file.read(buffer);
        if (bytesRead === size) {
          const contents = JSON.parse(buffer.toString("utf8", 0, size));
          if (Array.isArray(contents) && contents.length === 1 && contents[0]?.referenceId === referenceId) {
            return Response.json(contents, { headers: responseHeaders });
          }
        }
      }
    } finally {
      await file.close();
    }
  } catch {
    // A missing or unusable local file leaves the map on graphite.
  }
  // Without a layout registry no automatic match is possible: do not read the backend.
  if (!layoutRegistryPath()) return new Response(null, { status: 404, headers: responseHeaders });
  try {
    // The comparison job already prepared the reference. Use the same authenticated,
    // revision-checked provider endpoint as the analytical map.
    const response = await proxyTrackside(request, ["references", referenceId]);
    if (response.ok) {
      const { data }: { data: Reference } = await response.json();
      if (data.reference_id === referenceId) {
        const match = await automaticSatelliteRegistration(data);
        if (match) return Response.json([match], { headers: responseHeaders });
      }
    }
  } catch {
    // Imagery remains optional even when the reference or layout registry is unavailable.
  }
  return new Response(null, { status: 404, headers: responseHeaders });
}
