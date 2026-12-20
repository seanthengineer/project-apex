import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  bindGeneration,
  generationOf,
  intentHeaders,
  latestGeneration,
  nextGeneration,
  releaseTab,
  watchPageExit,
} from "./intent";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

describe("tab intent", () => {
  it("numbers selections strictly upwards for the whole page, across stores", () => {
    const first = nextGeneration();
    const second = nextGeneration();
    expect(second).toBeGreaterThan(first);
    expect(latestGeneration()).toBe(second);
  });

  it("states the tab and the generation of the selection a request belongs to", () => {
    const controller = new AbortController();
    const generation = nextGeneration();
    bindGeneration(controller.signal, generation);
    const headers = intentHeaders(controller.signal);
    expect(headers["X-Apex-Generation"]).toBe(String(generation));
    expect(headers["X-Apex-Tab"]).toMatch(/^[A-Za-z0-9-]{16,64}$/);
    expect(intentHeaders(controller.signal)["X-Apex-Tab"]).toBe(headers["X-Apex-Tab"]);
    expect(generationOf(controller.signal)).toBe(generation);
  });

  it("states nothing for a request outside any selection", () => {
    expect(intentHeaders(undefined)).toEqual({});
    expect(intentHeaders(new AbortController().signal)).toEqual({});
  });
});

describe("release", () => {
  const fetchMock = vi.fn(async () => new Response(null, { status: 204 }));
  beforeEach(() => {
    fetchMock.mockClear();
    vi.stubGlobal("fetch", fetchMock);
  });

  it("posts the tab and generation as JSON that outlives the page", () => {
    const controller = new AbortController();
    bindGeneration(controller.signal, nextGeneration());
    const tab = intentHeaders(controller.signal)["X-Apex-Tab"];
    releaseTab(9);
    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("/api/trackside/v1/visitor/release");
    expect(init.method).toBe("POST");
    expect(init.keepalive).toBe(true);
    expect(new Headers(init.headers).get("content-type")).toBe("application/json");
    expect(JSON.parse(String(init.body))).toEqual({ tab, generation: 9 });
  });

  it("sends nothing before any selection, or over the synthetic fixture", () => {
    releaseTab(0);
    vi.stubEnv("NEXT_PUBLIC_TRACKSIDE_FIXTURE", "1");
    releaseTab(5);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("swallows a failed release", async () => {
    fetchMock.mockRejectedValueOnce(new TypeError("offline"));
    expect(() => releaseTab(3)).not.toThrow();
    await Promise.resolve();
  });

  it("releases when the page is discarded, not when it enters the back-forward cache", () => {
    vi.stubGlobal("window", new EventTarget());
    const stop = watchPageExit();
    const generation = nextGeneration();
    const pagehide = (persisted: boolean) => {
      const event = new Event("pagehide");
      Object.defineProperty(event, "persisted", { value: persisted });
      window.dispatchEvent(event);
    };
    pagehide(true);
    expect(fetchMock).not.toHaveBeenCalled();
    pagehide(false);
    expect(JSON.parse(String((fetchMock.mock.calls[0] as unknown as [string, RequestInit])[1].body)).generation)
      .toBe(generation);
    stop();
    pagehide(false);
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
});
