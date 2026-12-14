import { expect, test } from "@playwright/test";
import type { Page } from "@playwright/test";

import type { FixtureFile } from "../lib/trackside/contract";
import { LAYOUT } from "../lib/trackside/telemetryChart";
import { mockTrackside } from "./trackside-helpers";

// The telemetry graphs, driven by the synthetic fixture: a 400 m reference with one zone covering
// the whole lap; lap A has full coverage (9600 ms), lap B has a gap in every channel and in its
// position from 71.4 m to 142.9 m (2000 to 4000 ms). Everything here is synthetic development
// data. ECharts draws to a canvas, so the tests read the live chart option through a seam: a
// `trackside:chart-inspect` event on the chart element, answered with a plain summary.

test.use({ reducedMotion: "reduce" });

const REFERENCE = "/references/synthetic-reference-v1";

type ReferenceData = { zones: Array<Record<string, unknown>> };

function editReference(edit: (data: ReferenceData) => void) {
  return (fixture: FixtureFile): FixtureFile => {
    edit((fixture.responses[REFERENCE] as { data: ReferenceData }).data);
    return fixture;
  };
}

const zoneOf = (id: number, start_m: number, end_m: number) => ({
  zone_id: id,
  label: `Zone ${id}`,
  corner_labels: [`T${id}`],
  start_m,
  end_m,
  entry_m: null,
  min_speed_ref_m: (start_m + end_m) / 2,
  exit_m: null,
});

type Summary = {
  axis: "distance" | "elapsed";
  grids: number;
  series: Array<{
    id: string;
    step: unknown;
    connectNulls: unknown;
    lineType: unknown;
    colour: unknown;
    symbol: unknown;
    data: Array<[number, number | null]>;
  }>;
  zoom: { start: number; end: number; startValue: number | null; endValue: number | null } | null;
  zoneBands: number;
  cursorX: number[];
};

const chart = (page: Page) => page.getByTestId("telemetry-chart");

async function inspect(page: Page): Promise<Summary> {
  return chart(page).evaluate(
    (el) =>
      new Promise<Summary>((resolve) => {
        el.dispatchEvent(new CustomEvent("trackside:chart-inspect", { detail: { resolve } }));
      }),
  );
}

async function open(page: Page, options: Parameters<typeof mockTrackside>[1] = {}) {
  await mockTrackside(page, options);
  await page.goto("/trackside");
  await expect(chart(page)).toHaveAttribute("data-ready", "true");
  // The first option is applied and the first cursors are pushed.
  await expect.poll(async () => (await inspect(page)).grids).toBeGreaterThan(0);
}

const channelToggle = (page: Page, key: string) => page.locator(`button[data-channel="${key}"]`);
const byId = (summary: Summary, id: string) => summary.series.find((s) => s.id === id);

/** The client position of a fraction of the x axis, inside the first plot (full zoom). */
async function plotPoint(page: Page, fraction: number) {
  await chart(page).scrollIntoViewIfNeeded();
  const box = await chart(page).boundingBox();
  if (!box) throw new Error("the chart has no box");
  const left = box.x + LAYOUT.left;
  const width = box.width - LAYOUT.left - LAYOUT.right;
  return { x: left + fraction * width, y: box.y + LAYOUT.top + 14 };
}

test.describe("trackside telemetry", () => {
  test("series render with breaks at break_before", async ({ page }) => {
    await open(page);
    const summary = await inspect(page);

    // Four default channels, two roles each; nothing connects across a null.
    expect(summary.grids).toBe(4);
    const lines = summary.series.filter((s) => /^[a-z_]+:[AB]$/.test(s.id));
    expect(lines).toHaveLength(8);
    for (const s of lines) expect(s.connectNulls).toBe(false);

    // Lap B has no samples between 71.4 m and 142.9 m: the line holds a null there, never a value.
    const b = byId(summary, "speed_kmh:B")!;
    const gap = b.data.filter(([, y]) => y === null);
    expect(gap.length).toBeGreaterThan(0);
    for (const [x] of gap) {
      expect(x).toBeGreaterThan(71);
      expect(x).toBeLessThan(143);
    }
    const i = b.data.findIndex(([, y]) => y === null);
    expect(b.data[i - 1][0]).toBeCloseTo(71.43, 1);
    expect(b.data[i + 1][0]).toBeCloseTo(142.86, 1);
    // Lap A is whole.
    expect(byId(summary, "speed_kmh:A")!.data.every(([, y]) => y !== null)).toBe(true);
    // No missing value was turned into a zero.
    expect(b.data.some(([, y]) => y === 0)).toBe(false);
  });

  test("series on the time axis break at the same place", async ({ page }) => {
    await open(page);
    await page.getByTestId("telemetry-axis-time").click();
    await expect(chart(page)).toHaveAttribute("data-axis", "elapsed");
    await expect.poll(async () => (await inspect(page)).axis).toBe("elapsed");
    const b = byId(await inspect(page), "speed_kmh:B")!;
    const nulls = b.data.filter(([, y]) => y === null);
    expect(nulls.length).toBeGreaterThan(0);
    for (const [x] of nulls) {
      expect(x).toBeGreaterThan(2000);
      expect(x).toBeLessThan(4000);
    }
    // Back on distance the same chart is rebuilt.
    await page.getByTestId("telemetry-axis-distance").click();
    await expect.poll(async () => (await inspect(page)).axis).toBe("distance");
  });

  test("brake rendered as steps", async ({ page }) => {
    await open(page);
    const summary = await inspect(page);
    for (const role of ["A", "B"]) {
      const brake = byId(summary, `brake:${role}`)!;
      expect(brake.step).toBe("end");
      for (const [, y] of brake.data) expect([0, 1, null]).toContain(y);
      const gear = byId(summary, `gear:${role}`)!;
      expect(gear.step).toBe("end");
      expect(byId(summary, `speed_kmh:${role}`)!.step).toBe(false);
    }
    // Both states occur in the fixture, so a step has something to step between.
    const values = byId(summary, "brake:A")!.data.map(([, y]) => y);
    expect(values).toContain(1);
    expect(values).toContain(0);

    // The readout words are On and Off, never a number.
    await page.getByTestId("telemetry-inspect").fill("10");
    await expect(page.getByTestId("readout-brake-A")).toHaveText("On");
    await page.getByTestId("telemetry-inspect").fill("100");
    await expect(page.getByTestId("readout-brake-A")).toHaveText("Off");
  });

  test("toggles hide channels", async ({ page }) => {
    await open(page);
    const channels = page.getByRole("group", { name: "Channels" });
    const names = ["Speed", "Throttle", "Brake", "Gear", "RPM"];
    for (const [i, name] of names.entries()) {
      await expect(channels.getByRole("button", { name: new RegExp(`^${name}`) })).toHaveAttribute(
        "aria-pressed",
        i < 4 ? "true" : "false",
      );
    }

    await channelToggle(page, "throttle_pct").click();
    await expect(channelToggle(page, "throttle_pct")).toHaveAttribute("aria-pressed", "false");
    await expect.poll(async () => (await inspect(page)).grids).toBe(3);
    let summary = await inspect(page);
    expect(summary.series.some((s) => s.id.startsWith("throttle_pct"))).toBe(false);
    await expect(page.getByTestId("readout-throttle_pct-A")).toHaveCount(0);
    await expect(page.getByTestId("telemetry-table").getByRole("row", { name: /Throttle/ })).toHaveCount(0);

    await channelToggle(page, "rpm").click();
    await expect.poll(async () => (await inspect(page)).grids).toBe(4);
    summary = await inspect(page);
    expect(summary.series.some((s) => s.id === "rpm:A")).toBe(true);
    await expect(page.getByTestId("telemetry-table").getByRole("row", { name: /RPM/ })).toHaveCount(1);

    // Everything off leaves a plain message, not an empty frame.
    for (const key of ["speed_kmh", "brake", "gear", "rpm"]) await channelToggle(page, key).click();
    await expect(page.getByTestId("telemetry-empty")).toContainText("Choose at least one channel");
    await channelToggle(page, "speed_kmh").click();
    await expect(chart(page)).toHaveAttribute("data-ready", "true");
    await expect.poll(async () => (await inspect(page)).grids).toBe(1);
  });

  test("DRS disabled when unavailable", async ({ page }) => {
    await open(page);
    const drs = channelToggle(page, "drs_code");
    await expect(drs).toContainText("DRS code");
    await expect(drs).toBeDisabled();
    await expect(drs).toHaveAttribute("aria-disabled", "true");
    await expect(drs).toHaveAttribute("aria-pressed", "false");
    // Unavailable channels have a plain-language description and tooltip.
    const describedBy = await drs.getAttribute("aria-describedby");
    expect(describedBy).toBeTruthy();
    await expect(page.locator(`[id="${describedBy}"]`)).toContainText("unavailable for these laps");
    await expect(drs).toHaveAccessibleDescription(/unavailable for these laps/);
    // Clicking it changes nothing.
    await drs.click({ force: true });
    expect((await inspect(page)).grids).toBe(4);
    expect((await inspect(page)).series.some((s) => s.id.startsWith("drs_code"))).toBe(false);
    await expect(drs).toHaveAttribute("aria-pressed", "false");
  });

  test("a role without data for a channel is named, and the channel stays on", async ({ page }) => {
    await open(page, {
      transform: (fixture) => {
        for (const path of Object.keys(fixture.responses)) {
          const data = (fixture.responses[path] as { data?: { channels?: Array<Record<string, unknown>> } }).data;
          for (const c of data?.channels ?? []) {
            if (c.key === "rpm") c.availability_by_role = { A: "available", B: "unavailable" };
          }
        }
        return fixture;
      },
    });
    await expect(channelToggle(page, "rpm")).toContainText("unavailable");
    await expect(channelToggle(page, "rpm")).not.toHaveAttribute("aria-disabled", "true");
  });

  test("zone selection sets zoom window to zone", async ({ page }) => {
    await open(page, {
      transform: editReference((d) => {
        d.zones = [zoneOf(1, 0, 130), zoneOf(2, 130, 270), zoneOf(3, 270, 400)];
      }),
    });
    expect((await inspect(page)).zoom).toMatchObject({ start: 0, end: 100 });
    expect((await inspect(page)).zoneBands).toBe(0);

    await page.getByRole("button", { name: /^Zone 2/ }).focus();
    await page.keyboard.press("Enter");
    await expect(page).toHaveURL(/zone=2/);
    await expect
      .poll(async () => (await inspect(page)).zoom?.startValue ?? -1)
      .toBeCloseTo(130, 0);
    const zoomed = await inspect(page);
    expect(zoomed.zoom?.endValue).toBeCloseTo(270, 0);
    // The zone is a band on every plot, drawn once.
    expect(zoomed.zoneBands).toBe(1);

    // Another zone moves the window; the reset button returns to the whole lap.
    await page.getByRole("button", { name: /^Zone 3/ }).focus();
    await page.keyboard.press("Enter");
    await expect.poll(async () => (await inspect(page)).zoom?.startValue ?? -1).toBeCloseTo(270, 0);
    await page.getByTestId("telemetry-zoom-reset").click();
    await expect.poll(async () => (await inspect(page)).zoom?.start ?? -1).toBe(0);
    expect((await inspect(page)).zoom?.end).toBe(100);
  });

  test("hover cursor syncs map marker", async ({ page }) => {
    await open(page);
    const cursor = page.getByTestId("circuit-cursor");
    await expect(cursor).toHaveCSS("visibility", "hidden");

    // Hover at a quarter of the lap: the map's cursor tick appears and the readout follows.
    let at = await plotPoint(page, 0.25);
    await page.mouse.move(at.x, at.y);
    await expect(cursor).toHaveCSS("visibility", "visible");
    await expect(page.getByTestId("telemetry-position")).toHaveText(/^(9\d|10\d) m$/);
    const first = await cursor.evaluate((el) => (el as SVGGElement).style.transform);

    // Further along the lap, the tick is somewhere else on the map.
    at = await plotPoint(page, 0.6);
    await page.mouse.move(at.x, at.y);
    await expect(page.getByTestId("telemetry-position")).toHaveText(/^(23\d|24\d) m$/);
    await expect.poll(() => cursor.evaluate((el) => (el as SVGGElement).style.transform)).not.toBe(first);

    // Leaving the plot clears it.
    await page.mouse.move(0, 0);
    await expect(cursor).toHaveCSS("visibility", "hidden");
  });

  test("click on the chart scrubs the replay and moves the map markers", async ({ page }) => {
    await open(page);
    const markerA = page.getByTestId("circuit-driver-A");
    const at = await plotPoint(page, 0.5);
    await page.mouse.click(at.x, at.y);
    await expect(page.getByTestId("replay-toggle")).toHaveText("Play");
    await expect(markerA).toHaveAttribute("data-station", /^(19\d|20\d|21\d)\./);
    await expect(page.getByTestId("telemetry-position")).toHaveText(/^(19\d|20\d|21\d) m$/);
    // A cursor for the inspected station is drawn on the plot.
    await expect.poll(async () => (await inspect(page)).cursorX.length).toBe(1);
    expect((await inspect(page)).cursorX[0]).toBeGreaterThan(190);
    expect((await inspect(page)).cursorX[0]).toBeLessThan(220);
  });

  test("replay cursors follow the clock and drop out inside a gap", async ({ page }) => {
    await open(page);
    // 1000 ms: both laps have a supported position; each role has its own cursor.
    await page.getByTestId("replay-slider").fill("1000");
    await expect.poll(async () => (await inspect(page)).cursorX.length).toBe(2);
    const [a, b] = (await inspect(page)).cursorX;
    expect(a).toBeCloseTo(41.7, 0);
    expect(b).toBeCloseTo(35.7, 0);

    // 2500 ms: lap B is inside its position gap, so only lap A has a cursor.
    await page.getByTestId("replay-slider").fill("2500");
    await expect.poll(async () => (await inspect(page)).cursorX.length).toBe(1);
    expect((await inspect(page)).cursorX[0]).toBeCloseTo(104.2, 0);
  });

  test("Lap Delta keeps local values unresolved and cleanly returns to stacked channels", async ({ page }) => {
    const pageErrors: string[] = [];
    page.on("pageerror", (error) => pageErrors.push(error.message));
    await open(page);
    const telemetry = page.getByRole("tab", { name: "Telemetry", exact: true });
    const delta = page.getByRole("tab", { name: "Lap Delta" });
    await telemetry.focus();
    await page.keyboard.press("ArrowRight");
    await expect(delta).toBeFocused();
    await expect(delta).toHaveAttribute("aria-selected", "true");
    await expect(page.getByRole("tabpanel", { name: "Lap Delta" })).toBeVisible();
    await expect.poll(async () => (await inspect(page)).grids).toBe(1);
    const series = byId(await inspect(page), "lap_delta");
    expect(series?.connectNulls).toBe(false);
    expect(series?.data.some(([, value]) => value === null)).toBe(true);

    const readout = page.locator("[data-delta-reading]");
    const slider = page.getByTestId("telemetry-inspect");
    await slider.fill("30");
    await expect(readout).toHaveText("Unresolved");
    await slider.fill("100");
    await expect(readout).toHaveText("–");

    await telemetry.click();
    await expect.poll(async () => (await inspect(page)).grids).toBe(4);
    const restored = await inspect(page);
    expect(byId(restored, "lap_delta")).toBeUndefined();
    expect(byId(restored, "brake:A")?.step).toBe("end");
    expect(pageErrors).toEqual([]);
  });

  test("Auto Follow moves the magnified window and yields to manual inspection", async ({ page }) => {
    await open(page);
    const full = page.getByRole("button", { name: "Full Lap" });
    const follow = page.getByRole("button", { name: "Auto Follow" });
    const zoomStart = async () => (await inspect(page)).zoom?.startValue ?? -1;
    await expect(full).toHaveAttribute("aria-pressed", "true");
    await page.getByTestId("replay-slider").fill("3000");
    await follow.click();
    await expect(follow).toHaveAttribute("aria-pressed", "true");
    const start = await zoomStart();
    expect(start).toBeGreaterThan(0);
    await page.getByTestId("replay-toggle").click();
    await expect.poll(zoomStart).toBeGreaterThan(start + 5);
    await page.getByTestId("telemetry").getByRole("button", { name: "Zoom in", exact: true }).click();
    await expect(follow).toHaveAttribute("aria-pressed", "false");
    const inspected = await zoomStart();
    await expect(page.getByTestId("replay-toggle")).toHaveText("Pause");
    await page.getByTestId("replay-slider").fill("7000");
    expect(await zoomStart()).toBe(inspected);

    await full.click();
    await expect(full).toHaveAttribute("aria-pressed", "true");
    expect((await inspect(page)).zoom).toMatchObject({ start: 0, end: 100 });
  });

  test("readout distinguishes the recorded finish from missing telemetry near the line", async ({ page }) => {
    await open(page);
    // A finishes at a supported line at 9600 ms. B's samples end before its 11200 ms finish.
    await page.getByTestId("replay-slider").fill("9600");
    await expect(page.getByTestId("readout-speed_kmh-A")).toHaveText("Finished");
    await expect(page.getByTestId("readout-speed_kmh-B")).toHaveText(/^\d+ km\/h$/);
    await expect.poll(async () => (await inspect(page)).cursorX.length).toBe(2);
    await page.getByTestId("replay-slider").fill("10100");
    await expect(page.getByTestId("readout-speed_kmh-B")).toHaveText("–");
    await expect(page.getByTestId("replay-status-B")).toContainText(/No position data/i);
    await page.getByTestId("replay-slider").fill("11200");
    await expect(page.getByTestId("readout-speed_kmh-B")).toHaveText("Finished");
    await page.getByTestId("replay-slider").fill("5000");
    await expect(page.getByTestId("readout-speed_kmh-A")).toHaveText(/^\d+ km\/h$/);
  });

  test("readout shows a dash inside a telemetry gap", async ({ page }) => {
    await open(page);
    const slider = page.getByTestId("telemetry-inspect");

    // 30 m: both laps have samples.
    await slider.fill("30");
    await expect(page.getByTestId("readout-speed_kmh-A")).toHaveText(/^\d+ km\/h$/);
    await expect(page.getByTestId("readout-speed_kmh-B")).toHaveText(/^\d+ km\/h$/);

    // 100 m: inside lap B's gap. B says Unavailable on every channel, A still reads.
    await slider.fill("100");
    for (const key of ["speed_kmh", "throttle_pct", "brake", "gear"]) {
      await expect(page.getByTestId(`readout-${key}-B`)).toHaveText("–");
      await expect(page.getByTestId(`readout-${key}-A`)).not.toHaveText("–");
    }
    // The text table says the same, and nothing reads as zero.
    const row = page.getByTestId("telemetry-table").getByRole("row", { name: /^Speed/ });
    await expect(row.getByRole("cell").nth(1)).toHaveText("–");
    await expect(row.getByRole("cell").nth(0)).toHaveText(/\d+ km\/h/);
    await expect(page.getByTestId("readout-speed_kmh-B")).not.toHaveText(/^0/);
  });

  test("the chart has a text summary and a table of the values at the cursor", async ({ page }) => {
    await open(page);
    await expect(chart(page)).toHaveAttribute("role", "img");
    const name = (await chart(page).getAttribute("aria-label")) ?? "";
    expect(name).toMatch(/Telemetry graph of speed, throttle, brake and gear against lap distance in metres/);
    expect(name).toContain("(role A)");
    const table = page.getByTestId("telemetry-table");
    await expect(table.getByRole("columnheader")).toHaveCount(3);
    await expect(table.getByRole("row")).toHaveCount(5);
    await expect(table.getByRole("rowheader", { name: "Brake status" })).toHaveCount(1);
    // The legend prints a driver code beside each key; roles are named in words.
    for (const role of ["A", "B"]) {
      await expect(page.getByTestId(`telemetry-key-${role}`)).toContainText(`Role ${role}`);
      await expect(page.getByTestId(`telemetry-key-${role}`)).toContainText("TS");
    }
  });

  test("keyboard: toggles and the inspect slider work without a pointer", async ({ page }) => {
    await open(page);
    await channelToggle(page, "gear").focus();
    await page.keyboard.press("Space");
    await expect(channelToggle(page, "gear")).toHaveAttribute("aria-pressed", "false");
    await page.keyboard.press("Enter");
    await expect(channelToggle(page, "gear")).toHaveAttribute("aria-pressed", "true");

    const slider = page.getByTestId("telemetry-inspect");
    await slider.focus();
    await page.keyboard.press("ArrowRight");
    await expect(page.getByTestId("replay-toggle")).toHaveText("Play");
    await expect(page.getByTestId("telemetry-position")).toHaveText(/^\d+ m$/);
    await page.keyboard.press("PageUp");
    await expect(page.getByTestId("telemetry-inspect")).toBeFocused();
  });

  test("copy has no em dash, no long caveat, and names no missing value as zero", async ({ page }) => {
    await open(page);
    const text = (await page.locator('[data-slot="telemetry"]').innerText()) + (await chart(page).getAttribute("aria-label"));
    expect(text).not.toContain("—");
    expect(text).not.toMatch(/not torque|not pressure|Lines break where/);
    expect(text).not.toMatch(/reference metres|provider code|retained samples/);
  });

  test("elapsed telemetry still draws when telemetry by distance is unavailable", async ({ page }) => {
    await mockTrackside(page, {
      transform: (fixture) => {
        for (const [key, value] of Object.entries(fixture.responses)) {
          if (!key.includes("/comparison?")) continue;
          const data = (value as { data: { availability: Record<string, string>; alignment: Record<string, string> } }).data;
          data.availability.distance = "unavailable";
          data.alignment = { A: "unavailable", B: "unavailable" };
        }
        return fixture;
      },
    });
    await page.goto("/trackside");
    await expect(chart(page)).toHaveAttribute("data-axis", "elapsed");
    await expect(page.getByTestId("telemetry-axis-distance")).toBeDisabled();
    // The one status line says which part is missing; the telemetry pane is not a failure frame.
    await expect(page.getByTestId("status-area")).toContainText("Partially available");
    await expect(page.getByTestId("status-area")).toContainText("telemetry by distance");
    await expect(page.locator('[data-slot="telemetry"] [data-status]')).toHaveCount(0);
  });

  test("elapsed replay controls work without a circuit reference", async ({ page }) => {
    await open(page, {
      transform: (fixture) => {
        for (const [key, value] of Object.entries(fixture.responses)) {
          if (!key.includes("/comparison?")) continue;
          const data = (value as { data: { availability: Record<string, string>; alignment: Record<string, string>; reference_id: string | null } }).data;
          data.reference_id = null;
          data.availability.reference = "unavailable";
          data.availability.distance = "unavailable";
          data.alignment = { A: "unavailable", B: "unavailable" };
        }
        return fixture;
      },
    });
    await expect(chart(page)).toHaveAttribute("data-axis", "elapsed");
    await expect(page.getByTestId("circuit-svg")).toHaveCount(0);
    const replay = page.getByRole("group", { name: "Lap replay" });
    const position = replay.getByRole("slider", { name: "Replay position" });
    await expect(replay.getByRole("button", { name: "Play" })).toBeEnabled();
    await expect(replay.getByRole("button", { name: "Next zone" })).toBeDisabled();
    await position.focus();
    await position.press("Home");
    await position.press("ArrowRight");
    await expect(position).toHaveValue("100");
    await expect.poll(async () => (await inspect(page)).cursorX).toContain(100);
    await replay.getByRole("button", { name: "Play" }).click();
    await expect(replay.getByRole("button", { name: "Pause" })).toBeVisible();
    await expect.poll(async () => Number(await position.inputValue())).toBeGreaterThan(100);
    await replay.getByRole("button", { name: "Pause" }).click();
  });

  test("mixed alignment withholds Lap Delta while keeping the individual telemetry", async ({ page }) => {
    await open(page);
    await page.getByLabel("Battle", { exact: true }).selectOption("C");
    await expect(chart(page)).toHaveAttribute("data-axis", "distance");
    await page.getByRole("tab", { name: "Lap Delta" }).click();
    await expect(page.getByTestId("telemetry-empty")).toHaveText("Lap delta is unavailable for these laps.");
  });

  test("available elapsed telemetry remains usable when distance fails", async ({ page }) => {
    await mockTrackside(page, { fail: ({ path }) => path.includes("series?axis=distance") });
    await page.goto("/trackside");
    await expect(chart(page)).toHaveAttribute("data-axis", "elapsed");
    await expect(page.getByTestId("telemetry-axis-distance")).toBeDisabled();
    await expect(page.getByTestId("announcer")).toHaveText("Could not load telemetry by distance.");
  });

  test("unavailable series show an error instead of an empty chart", async ({ page }) => {
    await mockTrackside(page, { fail: ({ path }) => path.includes("series?axis=") });
    await page.goto("/trackside");
    await expect(page.locator('[data-slot="telemetry"]')).toContainText("Temporarily unavailable");
    await expect(chart(page)).toHaveCount(0);
  });
});
