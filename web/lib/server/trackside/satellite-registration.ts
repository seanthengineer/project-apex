import { open } from "node:fs/promises";
import { join } from "node:path";

import type { Reference } from "@/lib/trackside/contract";
import { automaticSatelliteRegistration } from "./layout-registration";
import { proxyTrackside } from "./proxy";

const MAX_BYTES = 64 * 1024;
const REF_ID = /^ref-[a-f\d]{32}$/;
const LOCAL_AUTHORITY = /^(?:localhost|127\.0\.0\.1|\[::1\])(?::(\d{1,5}))?$/;

export async function getSatelliteRegistration(request: Request, referenceId: string) {
  const incoming = new URL(request.url);
  const host = request.headers.get("host") ?? incoming.host;
  const localHost = LOCAL_AUTHORITY.exec(host);
  const origin = request.headers.get("origin");
  const responseHeaders = { "Cache-Control": "private, max-age=60" };

  if (process.env.TRACKSIDE_LOCAL_REAL_DATA !== "1" || !localHost || Number(localHost[1]) > 65535 ||
      !LOCAL_AUTHORITY.test(incoming.host) || request.headers.get("sec-fetch-site") === "cross-site") {
    return new Response(null, { status: 403, headers: { "Cache-Control": "no-store" } });
  }
  // Next.js can normalize the URL's loopback hostname. The browser uses the Host authority.
  const authority = new URL(`${incoming.protocol}//${host}`);
  if (authority.port !== incoming.port || (origin && origin !== authority.origin)) {
    return new Response(null, { status: 403, headers: { "Cache-Control": "no-store" } });
  }
  if (!REF_ID.test(referenceId)) return new Response(null, { status: 404, headers: responseHeaders });

  const directory = process.env.TRACKSIDE_SATELLITE_REGISTRATION_DIR ??
    join(process.cwd(), "..", "outputs", "tmp", "trackside-satellite-registrations");
  try {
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
