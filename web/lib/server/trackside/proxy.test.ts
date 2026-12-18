import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { MAX_BODY_BYTES, proxyTrackside } from "./proxy";

const KEY = "k".repeat(40);
const ORIGIN = "https://apex.example.com";
const upstream = vi.fn<typeof fetch>();

function useEnv(env: Record<string, string>) {
  for (const name of ["TRACKSIDE_PUBLIC_ORIGIN", "TRACKSIDE_LOCAL_REAL_DATA", "TRACKSIDE_BACKEND_URL", "TRACKSIDE_ACCESS_KEY"]) {
    vi.stubEnv(name, env[name] ?? "");
  }
}
const usePublic = () => useEnv({
  TRACKSIDE_PUBLIC_ORIGIN: ORIGIN, TRACKSIDE_BACKEND_URL: "http://127.0.0.1:8000", TRACKSIDE_ACCESS_KEY: KEY,
});
const useLocal = () => useEnv({
  TRACKSIDE_LOCAL_REAL_DATA: "1", TRACKSIDE_BACKEND_URL: "http://127.0.0.1:8765", TRACKSIDE_ACCESS_KEY: "local-secret",
});

type Init = { method?: string; headers?: Record<string, string>; body?: BodyInit | null; search?: string };
function viaProxy({ method = "GET", headers = {}, body, search = "" }: Init = {}) {
  return new Request(`http://127.0.0.1:3000/api/trackside/v1/x${search}`, {
    method,
    headers: {
      host: "apex.example.com",
      "x-forwarded-host": "apex.example.com",
      "x-forwarded-proto": "https",
      ...(method === "GET" ? {} : { origin: ORIGIN }),
      ...headers,
    },
    body,
    // Node needs this for a streamed request body.
    ...(body instanceof ReadableStream ? { duplex: "half" } : {}),
  } as RequestInit);
}
const localRequest = (method = "GET") => new Request("http://127.0.0.1:3035/api/trackside/v1/x", {
  method, headers: { host: "127.0.0.1:3035" },
});

async function errorOf(response: Response) {
  return ((await response.json()) as { error: { code: string } }).error.code;
}

beforeEach(() => {
  upstream.mockReset();
  upstream.mockResolvedValue(Response.json({ schema_version: 1 }, { headers: { etag: '"r1"', "x-internal": "secret" } }));
  vi.stubGlobal("fetch", upstream);
});
afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

describe("public deployment", () => {
  beforeEach(usePublic);

  it("forwards a read to the loopback backend with the server key only", async () => {
    const response = await proxyTrackside(viaProxy({
      search: "?mode=official&battle=A",
      headers: { "x-trackside-key": "visitor", "x-trackside-admin": "visitor", "if-none-match": '"r0"' },
    }), ["sessions", "2025_Japanese_Grand_Prix", "comparison"]);
    expect(response.status).toBe(200);
    expect(response.headers.get("etag")).toBe('"r1"');
    expect(response.headers.get("x-internal")).toBeNull();
    expect(response.headers.get("cache-control")).toBe("private, no-store");
    const [url, init] = upstream.mock.calls[0]!;
    expect(String(url)).toBe(
      "http://127.0.0.1:8000/api/trackside/v1/sessions/2025_Japanese_Grand_Prix/comparison?mode=official&battle=A",
    );
    const sent = new Headers(init!.headers);
    expect(sent.get("x-trackside-key")).toBe(KEY);
    expect(sent.get("x-trackside-admin")).toBeNull();
    expect(sent.get("if-none-match")).toBe('"r0"');
    expect(init!.redirect).toBe("error");
  });

  it("never forwards catalogue refreshes or job cancellation from visitors", async () => {
    const refresh = await proxyTrackside(viaProxy({ method: "POST" }), ["catalog", "refresh"]);
    expect(refresh.status).toBe(403);
    expect(await errorOf(refresh)).toBe("admin_required");
    const cancel = await proxyTrackside(viaProxy({ method: "DELETE" }), ["jobs", "abc"]);
    expect(cancel.status).toBe(403);
    expect(await errorOf(cancel)).toBe("admin_required");
    expect(upstream).not.toHaveBeenCalled();
  });

  it("rejects a foreign origin before contacting the backend", async () => {
    const response = await proxyTrackside(
      viaProxy({ method: "POST", headers: { origin: "https://evil.example.com" } }),
      ["sessions", "s", "prepare"],
    );
    expect(response.status).toBe(403);
    expect(await errorOf(response)).toBe("origin_not_allowed");
    expect(upstream).not.toHaveBeenCalled();
  });

  it("forwards a valid JSON selection unchanged", async () => {
    const body = JSON.stringify({ mode: "free", lap_a: "s:1:2", lap_b: "s:3:4" });
    const response = await proxyTrackside(
      viaProxy({ method: "POST", headers: { "content-type": "application/json; charset=utf-8" }, body }),
      ["sessions", "s", "comparison"],
    );
    expect(response.status).toBe(200);
    const init = upstream.mock.calls[0]![1]!;
    expect(new TextDecoder().decode(init.body as Uint8Array)).toBe(body);
    expect(new Headers(init.headers).get("content-type")).toBe("application/json");
  });

  it("forwards an empty preparation request without a body", async () => {
    const response = await proxyTrackside(viaProxy({ method: "POST" }), ["sessions", "s", "prepare"]);
    expect(response.status).toBe(200);
    const init = upstream.mock.calls[0]![1]!;
    expect(init.body).toBeUndefined();
    expect(new Headers(init.headers).has("content-type")).toBe(false);
  });

  it("rejects a declared length over the limit without reading the body", async () => {
    let pulled = 0;
    const body = new ReadableStream<Uint8Array>({ pull(controller) { pulled += 1; controller.enqueue(new Uint8Array(1024)); } });
    const response = await proxyTrackside(viaProxy({
      method: "POST", body, headers: { "content-type": "application/json", "content-length": String(MAX_BODY_BYTES + 1) },
    }), ["sessions", "s", "comparison"]);
    expect(response.status).toBe(413);
    expect(await errorOf(response)).toBe("request_too_large");
    expect(pulled).toBeLessThanOrEqual(1);
    expect(upstream).not.toHaveBeenCalled();
  });

  it("stops reading an undeclared stream as soon as it passes the limit", async () => {
    let sent = 0;
    let cancelled = false;
    const body = new ReadableStream<Uint8Array>({
      pull(controller) {
        sent += 4096;
        controller.enqueue(new Uint8Array(4096).fill(0x20));
      },
      cancel() { cancelled = true; },
    });
    const response = await proxyTrackside(viaProxy({ method: "POST", body, headers: { "content-type": "application/json" } }),
      ["sessions", "s", "comparison"]);
    expect(response.status).toBe(413);
    expect(cancelled).toBe(true);
    // Read past the limit by at most one chunk, then cancelled: never the unbounded stream.
    expect(sent).toBeLessThanOrEqual(MAX_BODY_BYTES + 2 * 4096);
    expect(upstream).not.toHaveBeenCalled();
  });

  it("answers a body stream that fails mid-read as an invalid request", async () => {
    let first = true;
    const body = new ReadableStream<Uint8Array>({
      pull(controller) {
        if (first) { first = false; controller.enqueue(new TextEncoder().encode('{"mode":')); return; }
        controller.error(new Error("client disconnected"));
      },
    });
    const response = await proxyTrackside(viaProxy({ method: "POST", body, headers: { "content-type": "application/json" } }),
      ["sessions", "s", "comparison"]);
    expect(response.status).toBe(400);
    expect(await errorOf(response)).toBe("invalid_request");
    expect(upstream).not.toHaveBeenCalled();
  });

  it("forwards a body sent with empty chunks between its bytes", async () => {
    const parts = ["", '{"mode":', "", "", '"official","battle":"A"}', ""];
    const body = new ReadableStream<Uint8Array>({
      pull(controller) {
        const next = parts.shift();
        if (next === undefined) controller.close();
        else controller.enqueue(new TextEncoder().encode(next));
      },
    });
    const response = await proxyTrackside(viaProxy({ method: "POST", body, headers: { "content-type": "application/json" } }),
      ["sessions", "s", "comparison"]);
    expect(response.status).toBe(200);
    expect(new TextDecoder().decode(upstream.mock.calls[0]![1]!.body as Uint8Array)).toBe('{"mode":"official","battle":"A"}');
  });

  it("counts bytes, not characters", async () => {
    // 6,000 three-byte characters: 6,000 UTF-16 units but 18,000 bytes.
    const body = JSON.stringify({ mode: "free", lap_a: "€".repeat(6000), lap_b: "x" });
    const response = await proxyTrackside(viaProxy({ method: "POST", body, headers: { "content-type": "application/json" } }),
      ["sessions", "s", "comparison"]);
    expect(response.status).toBe(413);
  });

  it("accepts a body of exactly the limit", async () => {
    const padding = MAX_BODY_BYTES - JSON.stringify({ mode: "official", battle: "A", pad: "" }).length;
    const body = JSON.stringify({ mode: "official", battle: "A", pad: " ".repeat(padding) });
    expect(new TextEncoder().encode(body).byteLength).toBe(MAX_BODY_BYTES);
    const response = await proxyTrackside(viaProxy({ method: "POST", body, headers: { "content-type": "application/json" } }),
      ["sessions", "s", "comparison"]);
    expect(response.status).toBe(200);
  });

  it.each([
    ["a non-JSON content type", { "content-type": "text/plain" }, '{"mode":"official","battle":"A"}', 415, "unsupported_media_type"],
    ["no content type", {}, '{"mode":"official","battle":"A"}', 415, "unsupported_media_type"],
    ["malformed JSON", { "content-type": "application/json" }, '{"mode":', 400, "invalid_request"],
    ["a JSON array", { "content-type": "application/json" }, "[1]", 400, "invalid_request"],
    ["an invalid length header", { "content-type": "application/json", "content-length": "12abc" }, "{}", 400, "invalid_request"],
  ])("rejects %s", async (_, headers, body, status, code) => {
    const response = await proxyTrackside(viaProxy({ method: "POST", headers, body }), ["sessions", "s", "comparison"]);
    expect(response.status).toBe(status);
    expect(await errorOf(response)).toBe(code);
    expect(upstream).not.toHaveBeenCalled();
  });

  it("rejects invalid UTF-8", async () => {
    const body = new Uint8Array([0x7b, 0x22, 0xff, 0x22, 0x7d]);
    const response = await proxyTrackside(viaProxy({ method: "POST", body, headers: { "content-type": "application/json" } }),
      ["sessions", "s", "comparison"]);
    expect(response.status).toBe(400);
    expect(await errorOf(response)).toBe("invalid_request");
  });

  it("reports an unreachable backend as a temporary failure", async () => {
    upstream.mockRejectedValueOnce(new TypeError("fetch failed"));
    const response = await proxyTrackside(viaProxy(), ["catalog"]);
    expect(response.status).toBe(503);
    const body = (await response.json()) as { error: { code: string; retryable: boolean } };
    expect(body.error).toMatchObject({ code: "backend_unavailable", retryable: true });
  });
});

describe("configuration", () => {
  it("answers disabled when no mode is configured", async () => {
    useEnv({});
    const response = await proxyTrackside(viaProxy(), ["catalog"]);
    expect(response.status).toBe(403);
    expect(await errorOf(response)).toBe("real_data_disabled");
    expect(upstream).not.toHaveBeenCalled();
  });

  it("answers misconfigured for an unsafe public configuration", async () => {
    useEnv({ TRACKSIDE_PUBLIC_ORIGIN: ORIGIN, TRACKSIDE_BACKEND_URL: "http://127.0.0.1:8000", TRACKSIDE_ACCESS_KEY: "short" });
    const response = await proxyTrackside(viaProxy(), ["catalog"]);
    expect(response.status).toBe(503);
    expect(await errorOf(response)).toBe("trackside_misconfigured");
    expect(upstream).not.toHaveBeenCalled();
  });

  it("still validates the endpoint before anything else", async () => {
    usePublic();
    for (const route of [["catalog", "refresh", "x"], ["..", "catalog"], ["jobs"], ["sessions", "a/b"]]) {
      const response = await proxyTrackside(viaProxy(), route);
      expect(response.status).toBe(404);
    }
    expect((await proxyTrackside(viaProxy(), ["sessions", "s", "prepare"])).status).toBe(404);
  });
});

describe("local integration", () => {
  beforeEach(useLocal);

  it("keeps the owner's local operator endpoints", async () => {
    upstream.mockResolvedValue(Response.json({ schema_version: 1 }));
    expect((await proxyTrackside(localRequest("DELETE"), ["jobs", "abc"])).status).toBe(200);
    expect((await proxyTrackside(localRequest("POST"), ["catalog", "refresh"])).status).toBe(200);
    expect(String(upstream.mock.calls[0]![0])).toBe("http://127.0.0.1:8765/api/trackside/v1/jobs/abc");
    expect(new Headers(upstream.mock.calls[0]![1]!.headers).get("x-trackside-key")).toBe("local-secret");
  });
});
