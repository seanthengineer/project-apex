// Production-origin integration: the production build started as a public deployment
// (TRACKSIDE_PUBLIC_ORIGIN), behind the headers a same-host reverse proxy sets, in front of a
// stand-in loopback backend that records what reaches it. Real HTTP, real Next server.
//
// A build that includes the prototype lab must refuse to start in public mode, so the full
// checks run against a site-only build (APEX_TEST_SITE_ONLY=1); the default lab build checks
// the refusal instead.

import { spawn } from "node:child_process";
import { createServer, request as httpRequest, type IncomingHttpHeaders, type Server } from "node:http";
import type { AddressInfo } from "node:net";
import path from "node:path";

import { expect, test } from "@playwright/test";

const HOST = "apex.test";
const ORIGIN = `https://${HOST}`;
const KEY = "a".repeat(48);
const SITE_ONLY = process.env.APEX_TEST_SITE_ONLY === "1";
const NEXT_BIN = path.join(__dirname, "..", "node_modules", "next", "dist", "bin", "next");

type Seen = { method: string; url: string; headers: IncomingHttpHeaders; bytes: number };
type Reply = { status: number; headers: IncomingHttpHeaders; body: string };

function startBackend(): Promise<{ server: Server; port: number; seen: Seen[] }> {
  const seen: Seen[] = [];
  const server = createServer((req, res) => {
    let bytes = 0;
    req.on("data", (chunk: Buffer) => { bytes += chunk.length; });
    req.on("end", () => {
      seen.push({ method: req.method ?? "", url: req.url ?? "", headers: req.headers, bytes });
      res.writeHead(200, { "content-type": "application/json", etag: '"r1"', "x-internal": "secret" });
      res.end(JSON.stringify({ schema_version: 1, revision: "r1", data: { sessions: [] } }));
    });
  });
  return new Promise((resolve) => server.listen(0, "127.0.0.1", () =>
    resolve({ server, port: (server.address() as AddressInfo).port, seen })));
}

/** Start `next start` on the existing build; resolve when it serves, or with its exit and output. */
function startNext(port: number, env: Record<string, string>) {
  const child = spawn(process.execPath, [NEXT_BIN, "start", "-p", String(port), "-H", "127.0.0.1"], {
    cwd: path.join(__dirname, ".."),
    env: {
      ...process.env,
      TRACKSIDE_LOCAL_REAL_DATA: "",
      TRACKSIDE_SATELLITE_REGISTRATION_DIR: "",
      TRACKSIDE_SATELLITE_LAYOUT_REGISTRY: "",
      NEXT_TELEMETRY_DISABLED: "1",
      ...env,
    },
    stdio: ["ignore", "pipe", "pipe"],
  });
  let output = "";
  child.stdout!.on("data", (d) => { output += d; });
  child.stderr!.on("data", (d) => { output += d; });
  const exited = new Promise<number | null>((resolve) => child.on("exit", (code) => resolve(code)));
  const ready = (async () => {
    for (let i = 0; i < 120; i += 1) {
      if (child.exitCode !== null) return false;
      try {
        await send(port, "GET", "/favicon.ico", {});
        return true;
      } catch {
        await new Promise((r) => setTimeout(r, 250));
      }
    }
    return false;
  })();
  return { child, ready, exited, output: () => output };
}

function send(port: number, method: string, url: string, headers: Record<string, string>, body?: Buffer | string,
  chunked = false): Promise<Reply> {
  return new Promise((resolve, reject) => {
    const req = httpRequest({ host: "127.0.0.1", port, method, path: url, headers }, (res) => {
      const chunks: Buffer[] = [];
      res.on("data", (c: Buffer) => chunks.push(c));
      res.on("end", () => resolve({ status: res.statusCode ?? 0, headers: res.headers, body: Buffer.concat(chunks).toString() }));
    });
    req.on("error", reject);
    if (body !== undefined && chunked) {
      // Undeclared length: written in pieces with Transfer-Encoding: chunked.
      const data = Buffer.from(body);
      for (let i = 0; i < data.length; i += 4096) req.write(data.subarray(i, i + 4096));
    } else if (body !== undefined) {
      req.write(body);
    }
    req.end();
  });
}

/** The headers the reverse proxy sets on every forwarded request. */
const proxied = (extra: Record<string, string> = {}) => ({
  host: HOST, "x-forwarded-host": HOST, "x-forwarded-proto": "https", ...extra,
});
const code = (reply: Reply) => (JSON.parse(reply.body) as { error: { code: string } }).error.code;
const publicEnv = (backend: number) => ({
  TRACKSIDE_PUBLIC_ORIGIN: ORIGIN, TRACKSIDE_BACKEND_URL: `http://127.0.0.1:${backend}`, TRACKSIDE_ACCESS_KEY: KEY,
});

test.describe("production origin", () => {
  test.describe.configure({ mode: "serial" });
  test.skip(({ isMobile }) => isMobile, "Server-level checks run once, in the desktop project.");

  let backend: Awaited<ReturnType<typeof startBackend>>;
  let next: ReturnType<typeof startNext> | null = null;
  let port = 0;

  test.beforeAll(async ({}, info) => {
    backend = await startBackend();
    port = 3300 + info.workerIndex;
  });
  test.afterAll(async () => {
    next?.child.kill();
    backend.server.close();
  });

  test("an unsafe public configuration refuses to start", async ({}, info) => {
    const bad = startNext(port + 40 + info.workerIndex, { ...publicEnv(backend.port), TRACKSIDE_ACCESS_KEY: "short" });
    expect(await bad.ready).toBe(false);
    expect(await bad.exited).not.toBe(0);
    expect(bad.output()).toContain("Trackside configuration");
    const both = startNext(port + 50 + info.workerIndex, { ...publicEnv(backend.port), TRACKSIDE_LOCAL_REAL_DATA: "1" });
    expect(await both.ready).toBe(false);
    expect(both.output()).toContain("cannot both be set");
  });

  test("a build that includes the prototype lab refuses to start in public mode", async () => {
    test.skip(SITE_ONLY, "This build has no lab.");
    const lab = startNext(port, publicEnv(backend.port));
    expect(await lab.ready).toBe(false);
    expect(lab.output()).toContain("prototype lab");
  });

  test.describe("site-only build", () => {
    test.skip(!SITE_ONLY, "Run with APEX_TEST_SITE_ONLY=1: a lab build must not start in public mode.");

    test.beforeAll(async () => {
      next = startNext(port, publicEnv(backend.port));
      expect(await next.ready, next.output()).toBe(true);
    });

    test("forwards same-origin reads with the server key only", async () => {
      backend.seen.length = 0;
      const reply = await send(port, "GET", "/api/trackside/v1/catalog", proxied({
        "x-trackside-key": "visitor", "x-trackside-admin": "visitor",
      }));
      expect(reply.status).toBe(200);
      expect(reply.headers["cache-control"]).toBe("private, no-store");
      expect(reply.headers["x-internal"]).toBeUndefined();
      expect(backend.seen).toHaveLength(1);
      expect(backend.seen[0]!.url).toBe("/api/trackside/v1/catalog");
      expect(backend.seen[0]!.headers["x-trackside-key"]).toBe(KEY);
      expect(backend.seen[0]!.headers["x-trackside-admin"]).toBeUndefined();
    });

    test("rejects requests that bypass the proxy or come from another origin", async () => {
      backend.seen.length = 0;
      for (const headers of [
        { host: HOST },
        { host: `127.0.0.1:${port}` },
        proxied({ "x-forwarded-proto": "http" }),
        proxied({ origin: "https://evil.example" }),
        proxied({ "sec-fetch-site": "cross-site" }),
      ]) {
        const reply = await send(port, "GET", "/api/trackside/v1/catalog", headers);
        expect(reply.status).toBe(403);
        expect(code(reply)).toBe("origin_not_allowed");
      }
      const post = await send(port, "POST", "/api/trackside/v1/sessions/s/prepare", proxied());
      expect(post.status).toBe(403);
      expect(backend.seen).toHaveLength(0);
    });

    test("never forwards catalogue refreshes or job cancellation", async () => {
      backend.seen.length = 0;
      const refresh = await send(port, "POST", "/api/trackside/v1/catalog/refresh", proxied({ origin: ORIGIN }));
      expect(refresh.status).toBe(403);
      expect(code(refresh)).toBe("admin_required");
      const cancel = await send(port, "DELETE", "/api/trackside/v1/jobs/abc", proxied({ origin: ORIGIN }));
      expect(cancel.status).toBe(403);
      expect(code(cancel)).toBe("admin_required");
      expect(backend.seen).toHaveLength(0);
    });

    test("limits selection bodies by bytes, declared or not", async () => {
      backend.seen.length = 0;
      const big = JSON.stringify({ mode: "official", battle: "A", pad: " ".repeat(20_000) });
      const json = { origin: ORIGIN, "content-type": "application/json" };
      const declared = await send(port, "POST", "/api/trackside/v1/sessions/s/comparison",
        proxied({ ...json, "content-length": String(Buffer.byteLength(big)) }), big);
      expect(declared.status).toBe(413);
      const chunked = await send(port, "POST", "/api/trackside/v1/sessions/s/comparison", proxied(json), big, true);
      expect(chunked.status).toBe(413);
      expect(code(chunked)).toBe("request_too_large");
      const wrongType = await send(port, "POST", "/api/trackside/v1/sessions/s/comparison",
        proxied({ origin: ORIGIN, "content-type": "text/plain" }), '{"mode":"official","battle":"A"}');
      expect(wrongType.status).toBe(415);
      expect(backend.seen).toHaveLength(0);

      const small = JSON.stringify({ mode: "official", battle: "A" });
      const ok = await send(port, "POST", "/api/trackside/v1/sessions/s/comparison", proxied(json), small, true);
      expect(ok.status).toBe(200);
      expect(backend.seen).toHaveLength(1);
      expect(backend.seen[0]!.bytes).toBe(Buffer.byteLength(small));
      expect(backend.seen[0]!.headers["content-type"]).toBe("application/json");
    });

    test("serves imagery registrations only to the public origin, from configured files only", async () => {
      const id = `ref-${"0".repeat(32)}`;
      const same = await send(port, "GET", `/trackside/imagery/${id}`, proxied());
      // No reviewed registration is configured and the stand-in reference does not match: graphite.
      expect(same.status).toBe(404);
      const foreign = await send(port, "GET", `/trackside/imagery/${id}`, proxied({ "sec-fetch-site": "cross-site" }));
      expect(foreign.status).toBe(403);
    });

    test("keeps development content, the lab and the fixture out of the public site", async () => {
      for (const url of ["/lab", "/lab/car", "/trackside/fixtures/workstation.json", "/research/m10",
        "/trackside/identity/prepared/README.md"]) {
        const reply = await send(port, "GET", url, proxied());
        expect(reply.status, url).toBe(404);
      }
      const variant = await send(port, "GET", "/research/M08A", proxied());
      expect(variant.status).toBe(308);
      // Relative, or absolute on the public origin: never the loopback address Next listens on.
      expect(new URL(variant.headers.location!, ORIGIN).href).toBe(`${ORIGIN}/research/m08a`);
      expect((await send(port, "GET", "/research/m08a", proxied())).status).toBe(200);

      const home = await send(port, "GET", "/", proxied());
      expect(home.status).toBe(200);
      expect(home.headers["x-powered-by"]).toBeUndefined();
      expect(home.headers["x-content-type-options"]).toBe("nosniff");
      expect(home.headers["x-frame-options"]).toBe("DENY");
      expect(home.headers["referrer-policy"]).toBe("strict-origin-when-cross-origin");
    });
  });
});
