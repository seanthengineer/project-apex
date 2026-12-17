import { mkdtemp, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { getSatelliteRegistration, registrationDirectory } from "./satellite-registration";

const referenceId = "ref-0123456789abcdef0123456789abcdef";
const request = (host = "127.0.0.1:3035", headers?: HeadersInit) =>
  new Request(`http://${host}/trackside/imagery/${referenceId}`, { headers });
let directory: string;

beforeEach(async () => {
  directory = await mkdtemp(join(tmpdir(), "trackside-registration-"));
  vi.stubEnv("TRACKSIDE_SATELLITE_REGISTRATION_DIR", directory);
  vi.stubEnv("TRACKSIDE_LOCAL_REAL_DATA", "1");
});

afterEach(async () => {
  vi.unstubAllEnvs();
  await rm(directory, { recursive: true, force: true });
});

it("loads one exact reference with private browser caching", async () => {
  const registration = [{ referenceId, sessionId: "session-a" }];
  await writeFile(join(directory, `${referenceId}.json`), JSON.stringify(registration));
  const response = await getSatelliteRegistration(request(), referenceId);
  expect(response.status).toBe(200);
  expect(response.headers.get("cache-control")).toBe("private, max-age=60");
  expect(await response.json()).toEqual(registration);
});

it("rejects missing, wrong, malformed and oversized registration files", async () => {
  const file = join(directory, `${referenceId}.json`);
  expect((await getSatelliteRegistration(request(), referenceId)).status).toBe(404);
  for (const body of ["{", " ".repeat(65537), JSON.stringify([{ referenceId: "wrong" }])]) {
    await writeFile(file, body);
    expect((await getSatelliteRegistration(request(), referenceId)).status).toBe(404);
  }
  expect((await getSatelliteRegistration(request(), "../other")).status).toBe(404);
});

it("requires private mode and loopback same-origin access", async () => {
  const local = "127.0.0.1:3035";
  for (const incoming of [request("example.com"), request(local, { host: "example.com" }),
    request(local, { host: "127.0.0.1:99999" }),
    request(local, { origin: "https://example.com" }), request(local, { "sec-fetch-site": "cross-site" })]) {
    expect((await getSatelliteRegistration(incoming, referenceId)).status).toBe(403);
  }
  vi.stubEnv("TRACKSIDE_LOCAL_REAL_DATA", "0");
  expect((await getSatelliteRegistration(request(), referenceId)).status).toBe(403);
});

describe("public deployment", () => {
  const publicEnv = () => {
    vi.stubEnv("TRACKSIDE_LOCAL_REAL_DATA", "");
    vi.stubEnv("TRACKSIDE_PUBLIC_ORIGIN", "https://apex.example.com");
    vi.stubEnv("TRACKSIDE_BACKEND_URL", "http://127.0.0.1:8000");
    vi.stubEnv("TRACKSIDE_ACCESS_KEY", "k".repeat(40));
  };
  const proxied = (headers: Record<string, string> = {}) =>
    new Request(`http://127.0.0.1:3000/trackside/imagery/${referenceId}`, {
      headers: { host: "apex.example.com", "x-forwarded-host": "apex.example.com", "x-forwarded-proto": "https", ...headers },
    });

  it("serves a registration through the trusted reverse proxy", async () => {
    publicEnv();
    const registration = [{ referenceId, sessionId: "session-a" }];
    await writeFile(join(directory, `${referenceId}.json`), JSON.stringify(registration));
    const response = await getSatelliteRegistration(proxied(), referenceId);
    expect(response.status).toBe(200);
    expect(await response.json()).toEqual(registration);
  });

  it("refuses other origins and direct access", async () => {
    publicEnv();
    for (const incoming of [proxied({ "sec-fetch-site": "cross-site" }), proxied({ origin: "https://evil.example.com" }),
      proxied({ host: "evil.example.com" }), request()]) {
      expect((await getSatelliteRegistration(incoming, referenceId)).status).toBe(403);
    }
  });

  it("refuses a misconfigured deployment", async () => {
    publicEnv();
    vi.stubEnv("TRACKSIDE_ACCESS_KEY", "short");
    expect((await getSatelliteRegistration(proxied(), referenceId)).status).toBe(403);
  });

  it("never contacts the backend when no imagery source is configured", async () => {
    publicEnv();
    vi.stubEnv("TRACKSIDE_SATELLITE_REGISTRATION_DIR", "");
    vi.stubEnv("TRACKSIDE_SATELLITE_LAYOUT_REGISTRY", "");
    const backend = vi.fn(async () => Response.json({ data: { reference_id: referenceId } }));
    vi.stubGlobal("fetch", backend);
    try {
      const response = await getSatelliteRegistration(proxied(), referenceId);
      expect(response.status).toBe(404);
      expect(backend).not.toHaveBeenCalled();
    } finally {
      vi.unstubAllGlobals();
    }
  });

  it("uses only explicitly configured registration files", () => {
    publicEnv();
    vi.stubEnv("TRACKSIDE_SATELLITE_REGISTRATION_DIR", "");
    expect(registrationDirectory()).toBeNull();
    vi.stubEnv("TRACKSIDE_SATELLITE_REGISTRATION_DIR", directory);
    expect(registrationDirectory()).toBe(directory);
  });
});

it("keeps the workstation default directory for the local integration", () => {
  vi.stubEnv("TRACKSIDE_SATELLITE_REGISTRATION_DIR", "");
  expect(registrationDirectory()).toMatch(/outputs[\\/]tmp[\\/]trackside-satellite-registrations$/);
});
