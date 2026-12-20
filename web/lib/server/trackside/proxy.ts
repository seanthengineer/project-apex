import { admit, readAccessConfig } from "./access";
import { newVisitorCookie, readVisitorCookie, validGeneration, validTab, visitorDigest } from "./visitor";

const pathPattern = /^(?:catalog(?:\/refresh)?|sessions\/[^/]+(?:\/(?:prepare|comparison))?|references\/[^/]+|comparisons\/[^/]+\/(?:series|zones\/[1-9][0-9]*)|jobs\/[^/]+|visitor\/release)$/;
const RELEASE = "visitor/release";
const prefix = "/api/trackside/v1/";

/** The backend's selection limit, enforced on the bytes received. */
export const MAX_BODY_BYTES = 16_384;

function failure(status: number, code: string, message: string, retryable = false) {
  return Response.json(
    { schema_version: 1, error: { code, message, retryable, details: null } },
    { status, headers: { "Cache-Control": "private, no-store" } },
  );
}

function permittedMethod(method: string, path: string) {
  if (method === "GET") return !path.endsWith("/prepare") && path !== "catalog/refresh" && path !== RELEASE;
  if (method === "POST")
    return path === "catalog/refresh" || path === RELEASE || /^sessions\/[^/]+\/(?:prepare|comparison)$/.test(path);
  return method === "DELETE" && path.startsWith("jobs/");
}

/** Shared state: refreshing the catalogue or cancelling a job affects every visitor. */
function operatorOnly(method: string, path: string) {
  return method === "DELETE" || path === "catalog/refresh";
}

const tooLarge = () => failure(413, "request_too_large", "The Trackside selection is too large.");
const invalid = () => failure(400, "invalid_request", "The Trackside selection could not be read.");

/**
 * The request body as text, read as a stream and abandoned as soon as it exceeds the limit, so
 * an undeclared or understated length never buffers more than one chunk past it.
 */
async function readSelection(request: Request): Promise<{ body: Uint8Array | undefined } | Response> {
  const declared = request.headers.get("content-length");
  if (declared !== null && !/^[0-9]{1,10}$/.test(declared)) return invalid();
  if (declared !== null && Number(declared) > MAX_BODY_BYTES) return tooLarge();
  if (!request.body) return { body: undefined };

  const reader = request.body.getReader();
  const chunks: Uint8Array[] = [];
  let size = 0;
  for (;;) {
    let next: ReadableStreamReadResult<Uint8Array>;
    try {
      next = await reader.read();
    } catch {
      // The client aborted or the stream failed: there is no complete selection to forward.
      return invalid();
    }
    if (next.done) break;
    const value = next.value;
    if (value.byteLength === 0) continue;
    size += value.byteLength;
    if (size > MAX_BODY_BYTES) {
      await reader.cancel().catch(() => undefined);
      return tooLarge();
    }
    chunks.push(value);
  }
  if (size === 0) return { body: undefined };

  const type = request.headers.get("content-type")?.split(";")[0]?.trim().toLowerCase();
  if (type !== "application/json") {
    return failure(415, "unsupported_media_type", "Send the Trackside selection as JSON.");
  }
  const body = new Uint8Array(size);
  let offset = 0;
  for (const chunk of chunks) {
    body.set(chunk, offset);
    offset += chunk.byteLength;
  }
  try {
    const parsed: unknown = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(body));
    if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed)) return invalid();
  } catch {
    return invalid();
  }
  return { body };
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

  const config = readAccessConfig();
  const admission = admit(request, config);
  if (!admission.ok) {
    return failure(admission.status, admission.code, admission.message, admission.retryable);
  }
  if (config.mode !== "local" && config.mode !== "public") {
    return failure(403, "real_data_disabled", "Private Trackside data access is disabled.");
  }
  // The operator uses the backend directly on the host; this server never holds that credential.
  if (config.mode === "public" && operatorOnly(request.method, path)) {
    return failure(403, "admin_required", "Operator access required.");
  }

  let body: Uint8Array | undefined;
  if (request.method === "POST") {
    const read = await readSelection(request);
    if (read instanceof Response) return read;
    body = read.body;
  }

  // The tab this request speaks for (latest-selection-wins). Without the visitor cookie it is
  // anonymous, and the response carries a new cookie for the requests after it.
  const cookie = readVisitorCookie(request);
  let tab = request.headers.get("x-apex-tab");
  let generation = request.headers.get("x-apex-generation");
  if (path === RELEASE) {
    // A closing tab names itself in the body: a page-lifecycle request carries no custom headers.
    const stated = body ? (JSON.parse(new TextDecoder().decode(body)) as Record<string, unknown>) : {};
    const number = stated.generation;
    tab = typeof stated.tab === "string" ? stated.tab : null;
    generation = Number.isSafeInteger(number) ? String(number) : null;
    if (!validTab(tab) || !validGeneration(generation)) return invalid();
    if (!cookie) return new Response(null, { status: 204, headers: { "Cache-Control": "private, no-store" } });
    body = undefined;
  }

  try {
    const incoming = new URL(request.url);
    const url = new URL(prefix + path + incoming.search, config.backend);
    const headers = new Headers({ "X-Trackside-Key": config.key });
    for (const name of ["if-none-match", "if-match"]) {
      const value = request.headers.get(name);
      if (value) headers.set(name, value);
    }
    if (cookie && validTab(tab) && validGeneration(generation)) {
      headers.set("X-Trackside-Visitor", visitorDigest(config.key, cookie, tab));
      headers.set("X-Trackside-Generation", generation);
    }
    if (body) headers.set("Content-Type", "application/json");
    const upstream = await fetch(url, {
      method: request.method,
      body: body as BodyInit | undefined,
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
    if (!cookie) outgoing.append("Set-Cookie", newVisitorCookie(config.mode === "public" || incoming.protocol === "https:"));
    // A null-body status (204, 304) must not be given a stream.
    const empty = upstream.status === 204 || upstream.status === 304;
    return new Response(empty ? null : upstream.body, { status: upstream.status, headers: outgoing });
  } catch {
    return failure(503, "backend_unavailable", "The Trackside backend is unavailable.", true);
  }
}
