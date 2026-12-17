import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { afterEach, expect, it, vi } from "vitest";

import { fixtureResponse } from "./fixture";

const here = path.dirname(fileURLToPath(import.meta.url));
const contract = path.resolve(here, "../../../../contracts/trackside/v1/fixtures/workstation.json");

afterEach(() => vi.unstubAllEnvs());

it("is not served unless the build uses the synthetic fixture", async () => {
  vi.stubEnv("NEXT_PUBLIC_TRACKSIDE_FIXTURE", "");
  const response = await fixtureResponse(contract);
  expect(response.status).toBe(404);
  expect(response.headers.get("cache-control")).toBe("no-store");
});

it("serves the contract fixture byte for byte in fixture mode", async () => {
  vi.stubEnv("NEXT_PUBLIC_TRACKSIDE_FIXTURE", "1");
  const response = await fixtureResponse(contract);
  expect(response.status).toBe(200);
  expect(response.headers.get("content-type")).toBe("application/json");
  expect(Buffer.compare(Buffer.from(await response.arrayBuffer()), readFileSync(contract))).toBe(0);
});
