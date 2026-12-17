// Who may reach private Trackside data through this Next server, and over which backend.
//
// Two explicit modes, never both:
// - public: TRACKSIDE_PUBLIC_ORIGIN names the one https origin a trusted reverse proxy (nginx on
//   the same host) serves. Next itself listens on loopback, so the request URL never carries the
//   public host: admission reads the Host and X-Forwarded-* headers the proxy sets.
// - local: TRACKSIDE_LOCAL_REAL_DATA=1 keeps the original loopback-only owner integration.
// Either way the backend is a loopback http root and its key stays on the server.

type Env = Record<string, string | undefined>;

export type AccessConfig =
  | { mode: "disabled" }
  | { mode: "misconfigured"; problem: string }
  | { mode: "local-misconfigured" }
  | { mode: "local"; backend: URL; key: string }
  | { mode: "public"; origin: string; host: string; backend: URL; key: string };

export type Admission =
  | { ok: true }
  | { ok: false; status: number; code: string; message: string; retryable: boolean };

const LOOPBACK = new Set(["localhost", "127.0.0.1", "[::1]"]);
const LOOPBACK_AUTHORITY = /^(?:localhost|127\.0\.0\.1|\[::1\])(?::([0-9]{1,5}))?$/i;
// Matches the backend's production key rule.
const STRONG_KEY = /^[\x21-\x7e]{32,}$/;

function loopbackBackend(value: string | undefined): URL | null {
  if (!value) return null;
  try {
    const url = new URL(value);
    if (url.protocol !== "http:" || !LOOPBACK.has(url.hostname) || url.username || url.password ||
        url.pathname !== "/" || url.search || url.hash) return null;
    return url;
  } catch {
    return null;
  }
}

function publicOrigin(value: string): { origin: string; host: string } | null {
  try {
    const url = new URL(value);
    // The exact origin string: no path (not even "/"), query, fragment or credentials.
    if (url.protocol !== "https:" || url.origin !== value || url.username || url.password) return null;
    return { origin: url.origin, host: url.host };
  } catch {
    return null;
  }
}

export function readAccessConfig(env: Env = process.env): AccessConfig {
  const publicValue = env.TRACKSIDE_PUBLIC_ORIGIN;
  const local = env.TRACKSIDE_LOCAL_REAL_DATA === "1";
  if (publicValue) {
    if (local) {
      return { mode: "misconfigured", problem: "TRACKSIDE_PUBLIC_ORIGIN and TRACKSIDE_LOCAL_REAL_DATA cannot both be set" };
    }
    const origin = publicOrigin(publicValue);
    if (!origin) {
      return { mode: "misconfigured", problem: "TRACKSIDE_PUBLIC_ORIGIN must be an exact https origin, such as https://apex.example.com" };
    }
    const backend = loopbackBackend(env.TRACKSIDE_BACKEND_URL);
    if (!backend) {
      return { mode: "misconfigured", problem: "TRACKSIDE_BACKEND_URL must be a loopback http root, such as http://127.0.0.1:8000" };
    }
    const key = env.TRACKSIDE_ACCESS_KEY ?? "";
    if (!STRONG_KEY.test(key)) {
      return { mode: "misconfigured", problem: "TRACKSIDE_ACCESS_KEY must be 32 or more printable ASCII characters without spaces" };
    }
    return { mode: "public", ...origin, backend, key };
  }
  if (!local || !env.TRACKSIDE_BACKEND_URL || !env.TRACKSIDE_ACCESS_KEY) return { mode: "disabled" };
  const backend = loopbackBackend(env.TRACKSIDE_BACKEND_URL);
  if (!backend) return { mode: "local-misconfigured" };
  return { mode: "local", backend, key: env.TRACKSIDE_ACCESS_KEY };
}

export type BuildFlags = { lab: boolean; fixture: boolean };

/** Build-time flags, inlined by next.config.ts. */
export function buildFlags(): BuildFlags {
  return {
    lab: process.env.APEX_BUILD_LAB === "1",
    fixture: process.env.NEXT_PUBLIC_TRACKSIDE_FIXTURE === "1",
  };
}

/** Server startup check (instrumentation.ts): a public deployment must be fully and safely configured. */
export function assertTracksideConfiguration(env: Env = process.env, build: BuildFlags = buildFlags()): void {
  const config = readAccessConfig(env);
  if (config.mode === "misconfigured") throw new Error(`Trackside configuration: ${config.problem}.`);
  if (config.mode !== "public") return;
  if (build.lab) throw new Error("Trackside configuration: this build includes the prototype lab (APEX_LAB=1).");
  if (build.fixture) {
    throw new Error("Trackside configuration: this build uses the synthetic fixture (NEXT_PUBLIC_TRACKSIDE_FIXTURE=1).");
  }
}

function refuse(status: number, code: string, message: string, retryable = false): Admission {
  return { ok: false, status, code, message, retryable };
}

const DISABLED = refuse(403, "real_data_disabled", "Private Trackside data access is disabled.");

function crossSite(request: Request): boolean {
  const site = request.headers.get("sec-fetch-site");
  return site !== null && site !== "same-origin" && site !== "none";
}

function admitPublic(request: Request, origin: string, host: string): Admission {
  const denied = refuse(403, "origin_not_allowed", "This request is not permitted from this origin.");
  const headers = request.headers;
  const forwardedHost = headers.get("x-forwarded-host");
  const supplied = headers.get("origin");
  if ((headers.get("host") ?? "").toLowerCase() !== host) return denied;
  // Set by the reverse proxy for every request it forwards; absent means it did not come through it.
  if (headers.get("x-forwarded-proto") !== "https") return denied;
  if (forwardedHost !== null && forwardedHost.toLowerCase() !== host) return denied;
  if (supplied !== null ? supplied !== origin : request.method !== "GET") return denied;
  if (crossSite(request)) return denied;
  return { ok: true };
}

function admitLocal(request: Request): Admission {
  const incoming = new URL(request.url);
  // NextURL normalises loopback hostnames. Origin must still match the authority the browser used.
  const host = request.headers.get("host") ?? incoming.host;
  const authority = LOOPBACK_AUTHORITY.exec(host);
  if (!LOOPBACK.has(incoming.hostname) || !authority || Number(authority[1]) > 65535) return DISABLED;
  const supplied = request.headers.get("origin");
  const browserOrigin = new URL(`${incoming.protocol}//${host}`);
  if (browserOrigin.port !== incoming.port || (supplied && supplied !== browserOrigin.origin) || crossSite(request)) {
    return refuse(403, "origin_not_allowed", "Use the local Trackside application.");
  }
  return { ok: true };
}

/**
 * Which deployment serves satellite registrations. Local registration files need no backend, so
 * the local integration only needs its flag, as before.
 */
export function imageryMode(env: Env = process.env): "public" | "local" | null {
  if (env.TRACKSIDE_PUBLIC_ORIGIN) return readAccessConfig(env).mode === "public" ? "public" : null;
  return env.TRACKSIDE_LOCAL_REAL_DATA === "1" ? "local" : null;
}

export function admitImagery(request: Request, env: Env = process.env): Admission {
  const mode = imageryMode(env);
  if (mode === "local") return admitLocal(request);
  const config = readAccessConfig(env);
  return config.mode === "public" ? admitPublic(request, config.origin, config.host) : DISABLED;
}

/** Whether this request may use the configured backend. Never contacts the backend. */
export function admit(request: Request, config: AccessConfig): Admission {
  switch (config.mode) {
    case "disabled":
      return DISABLED;
    case "misconfigured":
      return refuse(503, "trackside_misconfigured", "Trackside is not configured on this server.");
    case "local-misconfigured": {
      const local = admitLocal(request);
      return local.ok ? refuse(503, "backend_unavailable", "The local Trackside backend needs configuration.") : local;
    }
    case "local":
      return admitLocal(request);
    case "public":
      return admitPublic(request, config.origin, config.host);
  }
}
