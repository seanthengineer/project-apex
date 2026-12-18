import { describe, expect, it } from "vitest";

import { admit, assertTracksideConfiguration, readAccessConfig } from "./access";

const KEY = "k".repeat(40);
const PUBLIC = {
  TRACKSIDE_PUBLIC_ORIGIN: "https://apex.example.com",
  TRACKSIDE_BACKEND_URL: "http://127.0.0.1:8000",
  TRACKSIDE_ACCESS_KEY: KEY,
};
const LOCAL = {
  TRACKSIDE_LOCAL_REAL_DATA: "1",
  TRACKSIDE_BACKEND_URL: "http://127.0.0.1:8765",
  TRACKSIDE_ACCESS_KEY: "local-secret",
};

// Next listens on loopback behind nginx, so the request URL never carries the public host.
const proxied = (headers: Record<string, string> = {}, method = "GET") =>
  new Request("http://127.0.0.1:3000/api/trackside/v1/catalog", {
    method,
    headers: {
      host: "apex.example.com",
      "x-forwarded-host": "apex.example.com",
      "x-forwarded-proto": "https",
      ...headers,
    },
  });
const local = (headers: Record<string, string> = {}, url = "http://127.0.0.1:3035/api/trackside/v1/catalog") =>
  new Request(url, { headers: { host: new URL(url).host, ...headers } });

describe("readAccessConfig", () => {
  it("is disabled unless a mode is chosen", () => {
    expect(readAccessConfig({}).mode).toBe("disabled");
    expect(readAccessConfig({ TRACKSIDE_BACKEND_URL: "http://127.0.0.1:8000", TRACKSIDE_ACCESS_KEY: KEY }).mode)
      .toBe("disabled");
  });

  it("reads an exact https public origin with a loopback backend and a strong key", () => {
    const config = readAccessConfig(PUBLIC);
    expect(config.mode).toBe("public");
    if (config.mode !== "public") return;
    expect(config.origin).toBe("https://apex.example.com");
    expect(config.host).toBe("apex.example.com");
    expect(config.backend.href).toBe("http://127.0.0.1:8000/");
    expect(readAccessConfig({ ...PUBLIC, TRACKSIDE_PUBLIC_ORIGIN: "https://apex.example.com:8443" }).mode)
      .toBe("public");
  });

  it.each([
    ["http origin", { TRACKSIDE_PUBLIC_ORIGIN: "http://apex.example.com" }],
    ["origin with path", { TRACKSIDE_PUBLIC_ORIGIN: "https://apex.example.com/trackside" }],
    ["origin with trailing slash", { TRACKSIDE_PUBLIC_ORIGIN: "https://apex.example.com/" }],
    ["origin with credentials", { TRACKSIDE_PUBLIC_ORIGIN: "https://user@apex.example.com" }],
    ["origin with query", { TRACKSIDE_PUBLIC_ORIGIN: "https://apex.example.com?x=1" }],
    ["unparseable origin", { TRACKSIDE_PUBLIC_ORIGIN: "apex.example.com" }],
    ["missing backend", { TRACKSIDE_BACKEND_URL: "" }],
    ["public backend", { TRACKSIDE_BACKEND_URL: "http://10.0.0.5:8000" }],
    ["https backend", { TRACKSIDE_BACKEND_URL: "https://127.0.0.1:8000" }],
    ["backend with path", { TRACKSIDE_BACKEND_URL: "http://127.0.0.1:8000/api" }],
    ["backend with credentials", { TRACKSIDE_BACKEND_URL: "http://a:b@127.0.0.1:8000" }],
    ["missing key", { TRACKSIDE_ACCESS_KEY: "" }],
    ["short key", { TRACKSIDE_ACCESS_KEY: "k".repeat(31) }],
    ["key with a space", { TRACKSIDE_ACCESS_KEY: `${"k".repeat(32)} x` }],
    ["key with non-ASCII", { TRACKSIDE_ACCESS_KEY: `${"k".repeat(32)}é` }],
    ["local flag as well", { TRACKSIDE_LOCAL_REAL_DATA: "1" }],
  ])("refuses a public deployment with a %s", (_, change) => {
    const config = readAccessConfig({ ...PUBLIC, ...change });
    expect(config.mode).toBe("misconfigured");
    expect(() => assertTracksideConfiguration({ ...PUBLIC, ...change })).toThrow(/Trackside/);
  });

  it("keeps the local integration's original rules", () => {
    expect(readAccessConfig(LOCAL).mode).toBe("local");
    // As before: a local flag without a backend or key leaves real data disabled.
    expect(readAccessConfig({ ...LOCAL, TRACKSIDE_ACCESS_KEY: "" }).mode).toBe("disabled");
    expect(readAccessConfig({ ...LOCAL, TRACKSIDE_BACKEND_URL: "" }).mode).toBe("disabled");
    // An unusable local backend URL is reported when a request needs it, as before.
    expect(readAccessConfig({ ...LOCAL, TRACKSIDE_BACKEND_URL: "http://example.com:8765" }).mode)
      .toBe("local-misconfigured");
    expect(() => assertTracksideConfiguration(LOCAL)).not.toThrow();
    expect(() => assertTracksideConfiguration({})).not.toThrow();
  });

  it("refuses to serve real data from a build that includes the lab or the synthetic fixture", () => {
    expect(() => assertTracksideConfiguration(PUBLIC, { lab: true, fixture: false })).toThrow(/lab/);
    expect(() => assertTracksideConfiguration(PUBLIC, { lab: false, fixture: true })).toThrow(/fixture/);
    expect(() => assertTracksideConfiguration(PUBLIC, { lab: false, fixture: false })).not.toThrow();
    // A local review build may include both.
    expect(() => assertTracksideConfiguration(LOCAL, { lab: true, fixture: true })).not.toThrow();
  });
});

describe("admit (public)", () => {
  const config = readAccessConfig(PUBLIC);

  it("admits same-origin requests forwarded by the trusted reverse proxy", () => {
    expect(admit(proxied(), config)).toEqual({ ok: true });
    expect(admit(proxied({ "sec-fetch-site": "same-origin" }), config)).toEqual({ ok: true });
    expect(admit(proxied({ origin: "https://apex.example.com" }, "POST"), config)).toEqual({ ok: true });
    expect(admit(proxied({ host: "APEX.example.com" }), config)).toEqual({ ok: true });
  });

  it.each([
    ["another host", { host: "evil.example.com" }],
    ["a host with a port", { host: "apex.example.com:3000" }],
    ["a loopback host", { host: "127.0.0.1:3000" }],
    ["a forwarded host mismatch", { "x-forwarded-host": "evil.example.com" }],
    ["a forwarded host list", { "x-forwarded-host": "apex.example.com, evil.example.com" }],
    ["plain http at the proxy", { "x-forwarded-proto": "http" }],
    ["a foreign origin", { origin: "https://evil.example.com" }],
    ["an http origin", { origin: "http://apex.example.com" }],
    ["a null origin", { origin: "null" }],
    ["a cross-site fetch", { "sec-fetch-site": "cross-site" }],
    ["a same-site fetch", { "sec-fetch-site": "same-site" }],
  ])("rejects %s", (_, headers) => {
    expect(admit(proxied(headers), config)).toMatchObject({ ok: false, status: 403, code: "origin_not_allowed" });
  });

  it("rejects requests that did not come through the reverse proxy", () => {
    const direct = new Request("http://127.0.0.1:3000/api/trackside/v1/catalog", {
      headers: { host: "apex.example.com" },
    });
    expect(admit(direct, config)).toMatchObject({ ok: false, code: "origin_not_allowed" });
  });

  it("requires a matching Origin on state-changing requests", () => {
    expect(admit(proxied({}, "POST"), config)).toMatchObject({ ok: false, code: "origin_not_allowed" });
    expect(admit(proxied({}, "DELETE"), config)).toMatchObject({ ok: false, code: "origin_not_allowed" });
  });
});

describe("admit (local)", () => {
  const config = readAccessConfig(LOCAL);

  it("admits loopback same-origin requests as before", () => {
    expect(admit(local(), config)).toEqual({ ok: true });
    expect(admit(local({ origin: "http://127.0.0.1:3035" }), config)).toEqual({ ok: true });
    expect(admit(local({}, "http://localhost:3000/api/trackside/v1/catalog"), config)).toEqual({ ok: true });
    expect(admit(local({}, "http://[::1]:3000/api/trackside/v1/catalog"), config)).toEqual({ ok: true });
  });

  it.each([
    ["a port mismatch", { host: "127.0.0.1:4000" }],
    ["a foreign origin", { origin: "https://example.com" }],
    ["a cross-site fetch", { "sec-fetch-site": "cross-site" }],
  ])("rejects %s", (_, headers) => {
    expect(admit(local(headers), config)).toMatchObject({ ok: false, status: 403, code: "origin_not_allowed" });
  });

  it("keeps real data disabled away from loopback, as before", () => {
    for (const headers of [{ host: "apex.example.com" }, { host: "127.0.0.1:99999" }]) {
      expect(admit(local(headers), config)).toMatchObject({ ok: false, status: 403, code: "real_data_disabled" });
    }
    const request = new Request("http://example.com/api/trackside/v1/catalog", { headers: { host: "example.com" } });
    expect(admit(request, config)).toMatchObject({ ok: false, status: 403, code: "real_data_disabled" });
  });
});

describe("admit (unavailable)", () => {
  it("reports disabled and misconfigured deployments without contacting the backend", () => {
    expect(admit(proxied(), readAccessConfig({}))).toMatchObject({
      ok: false, status: 403, code: "real_data_disabled",
    });
    expect(admit(proxied(), readAccessConfig({ ...PUBLIC, TRACKSIDE_ACCESS_KEY: "short" }))).toMatchObject({
      ok: false, status: 503, code: "trackside_misconfigured", retryable: false,
    });
    expect(admit(local(), readAccessConfig({ ...LOCAL, TRACKSIDE_BACKEND_URL: "http://example.com:1" })))
      .toMatchObject({ ok: false, status: 503, code: "backend_unavailable" });
  });
});
