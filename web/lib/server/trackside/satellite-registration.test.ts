import { mkdtemp, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { getSatelliteRegistration } from "./satellite-registration";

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
