const pathPattern = /^(?:catalog(?:\/refresh)?|sessions\/[^/]+(?:\/(?:prepare|comparison))?|references\/[^/]+|comparisons\/[^/]+\/(?:series|zones\/[1-9][0-9]*)|jobs\/[^/]+)$/;
const loopback = new Set(["localhost", "127.0.0.1", "[::1]"]);
const loopbackAuthority = /^(?:localhost|127\.0\.0\.1|\[::1\])(?::([0-9]{1,5}))?$/i;
const prefix = "/api/trackside/v1/";

function failure(status: number, code: string, message: string, retryable = false) {
  return Response.json(
    { schema_version: 1, error: { code, message, retryable, details: null } },
    { status, headers: { "Cache-Control": "private, no-store" } },
  );
}

function permittedMethod(method: string, path: string) {
  if (method === "GET") return !path.endsWith("/prepare") && path !== "catalog/refresh";
  if (method === "POST")
    return path === "catalog/refresh" || /^sessions\/[^/]+\/(?:prepare|comparison)$/.test(path);
  return method === "DELETE" && path.startsWith("jobs/");
}

export async function proxyTrackside(request: Request, route: string[]) {
  if (
    route.some((segment) => segment.length > 120 || !segment || segment === "." ||
      segment === ".." || /[\\/\u0000-\u001f]/.test(segment))
  ) {
    return failure(404, "path_not_found", "Unknown Trackside endpoint.");
  }
  const path = route.map(encodeURIComponent).join("/");
  if (!pathPattern.test(path) || !permittedMethod(request.method, path)) {
    return failure(404, "path_not_found", "Unknown Trackside endpoint.");
  }

  // Provider data stays behind the explicitly enabled local integration.
  const configured = process.env.TRACKSIDE_BACKEND_URL;
  const secret = process.env.TRACKSIDE_ACCESS_KEY;
  const incoming = new URL(request.url);
  // NextURL normalises loopback hostnames. Origin must still match the authority the browser used.
  const host = request.headers.get("host") ?? incoming.host;
  const authority = loopbackAuthority.exec(host);
  if (process.env.TRACKSIDE_LOCAL_REAL_DATA !== "1" || !configured || !secret ||
      !loopback.has(incoming.hostname) || !authority || Number(authority[1]) > 65535) {
    return failure(403, "real_data_disabled", "Private Trackside data access is disabled.");
  }
  const originHeader = request.headers.get("origin");
  const browserOrigin = new URL(`${incoming.protocol}//${host}`);
  if (browserOrigin.port !== incoming.port || (originHeader && originHeader !== browserOrigin.origin)) {
    return failure(403, "origin_not_allowed", "Use the local Trackside application.");
  }

  try {
    const base = new URL(configured);
    if (base.protocol !== "http:" || !loopback.has(base.hostname) || base.username ||
        base.password || base.pathname !== "/" || base.search || base.hash) {
      return failure(503, "backend_unavailable", "The local Trackside backend needs configuration.");
    }
    const url = new URL(prefix + path + incoming.search, base);
    const headers = new Headers({ "X-Trackside-Key": secret });
    for (const name of ["if-none-match", "if-match"]) {
      const value = request.headers.get(name);
      if (value) headers.set(name, value);
    }
    let body: string | undefined;
    if (request.method === "POST") {
      if (Number(request.headers.get("content-length")) > 16_384) {
        return failure(413, "request_too_large", "The Trackside selection is too large.");
      }
      body = await request.text();
      if (body.length > 16_384) {
        return failure(413, "request_too_large", "The Trackside selection is too large.");
      }
      if (body) headers.set("Content-Type", "application/json");
    }
    const upstream = await fetch(url, {
      method: request.method,
      body,
      headers,
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.any([request.signal, AbortSignal.timeout(15_000)]),
    });
    const outgoing = new Headers({ "Cache-Control": "private, no-store" });
    for (const name of ["content-type", "etag", "retry-after"]) {
      const value = upstream.headers.get(name);
      if (value) outgoing.set(name, value);
    }
    return new Response(upstream.body, { status: upstream.status, headers: outgoing });
  } catch {
    return failure(503, "backend_unavailable", "The local Trackside backend is unavailable.", true);
  }
}
