import { expect, test } from "@playwright/test";
import type { Locator, Page } from "@playwright/test";

import type { FixtureFile } from "../lib/trackside/contract";
import { mockTrackside } from "./trackside-helpers";

// The interactive circuit and replay controls, driven by the synthetic fixture (a 400 m square
// reference; lap A is 9600 ms, lap B runs to 10000 ms with a position gap from 2000 to 4000 ms;
// the official replay duration is 11200 ms). Everything here is synthetic development data.

test.use({ reducedMotion: "reduce" });

const REFERENCE = "/references/synthetic-reference-v1";

type ReferenceData = { markers: unknown[]; zones: Array<Record<string, unknown>> };

function editReference(edit: (data: ReferenceData) => void) {
  return (fixture: FixtureFile): FixtureFile => {
    const response = fixture.responses[REFERENCE] as { data: ReferenceData };
    edit(response.data);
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

async function open(page: Page, options: Parameters<typeof mockTrackside>[1] = {}) {
  await mockTrackside(page, options);
  await page.goto("/trackside");
  await expect(page.getByTestId("circuit-svg")).toBeVisible();
  await expect(page.getByTestId("replay-slider")).toBeEnabled();
}

const svg = (page: Page) => page.getByTestId("circuit-svg");
const toggle = (page: Page) => page.getByTestId("replay-toggle");
const slider = (page: Page) => page.getByTestId("replay-slider");
const marker = (page: Page, role: "A" | "B") => page.getByTestId(`circuit-driver-${role}`);
const chip = (page: Page, role: "A" | "B") => page.getByTestId(`replay-status-${role}`);
const zoneButton = (page: Page, label: RegExp | string) => page.getByRole("button", { name: label });

/** The client position of a point a fraction of the way along the drawn line. */
async function trackPoint(page: Page, fraction: number) {
  const track = page.getByTestId("circuit-track");
  await track.scrollIntoViewIfNeeded();
  return track.evaluate((el, f) => {
    const path = el as unknown as SVGPathElement;
    const p = path.getPointAtLength(path.getTotalLength() * f);
    const m = path.getScreenCTM()!;
    return { x: m.a * p.x + m.c * p.y + m.e, y: m.b * p.x + m.d * p.y + m.f };
  }, fraction);
}

const zoomOf = async (page: Page) => Number(await svg(page).getAttribute("data-zoom"));

async function scrub(page: Page, stationM: number) {
  await page.getByTestId("circuit-well").evaluate((el, s) => {
    el.dispatchEvent(new CustomEvent("trackside:scrub-distance", { detail: { stationM: s } }));
  }, stationM);
}

const stationOf = async (locator: Locator) => Number(await locator.getAttribute("data-station"));

test.describe("trackside circuit", () => {
  test("map renders reference line, timing lines and zones from fixture", async ({ page }) => {
    await open(page);
    const track = page.getByTestId("circuit-track");
    await expect(track).toHaveAttribute("d", /^M[\d.]+ [\d.]+L/);
    // Start/finish tick with its label; no other timing line is in the fixture.
    const timing = page.getByTestId("circuit-timing-line");
    await expect(timing).toHaveCount(1);
    await expect(timing).toContainText("Start/finish");
    // The zone is a focusable control with its label drawn on the map.
    await expect(zoneButton(page, /^Zone 1/)).toHaveAttribute("aria-pressed", "false");
    await expect(page.getByTestId("circuit-zone-label")).toContainText("Zone 1");
    await expect(svg(page)).toHaveAttribute("data-zoom", "1.00");
    await expect(page.getByText("Positions follow one registered reference line. Lateral racing lines are not measured.")).toBeVisible();
    await expect(page.getByTestId("synthetic-label")).toHaveCount(1);
    // Role markers are named by driver code and style: circle for A, square for B.
    await expect(marker(page, "A").locator("circle").last()).toHaveCount(1);
    await expect(marker(page, "B").locator("rect").last()).toHaveCount(1);
  });

  test("missing markers shows zone labels only", async ({ page }) => {
    await open(page);
    await expect(page.getByTestId("circuit-marker")).toHaveCount(0);
    await expect(page.getByTestId("circuit-zone-label")).not.toHaveCount(0);
    await expect(page.getByText("Corner numbers unavailable for this session")).toBeVisible();
  });

  test("numbered markers are rings distinct from zone labels", async ({ page }) => {
    await open(page, {
      transform: editReference((d) => {
        d.markers = [
          { station_m: 50, x_m: 50, y_m: 0, label: "1", offset_m: 0.4, source_ref: "synthetic" },
          { station_m: 250, x_m: 50, y_m: 100, label: "2", offset_m: -0.3, source_ref: "synthetic" },
        ];
      }),
    });
    const markers = page.getByTestId("circuit-marker");
    await expect(markers).toHaveCount(2);
    await expect(markers.first().locator("circle")).toHaveCount(1);
    await expect(markers.first()).toContainText("1");
    await expect(page.getByText("Corner numbers unavailable for this session")).toHaveCount(0);
    await expect(page.getByTestId("circuit-zone-label")).toContainText("Zone 1");
  });

  test("select zone by click and keyboard updates store and inspector slot", async ({ page }) => {
    await open(page, {
      transform: editReference((d) => {
        d.zones = [zoneOf(1, 0, 130), zoneOf(2, 130, 270), zoneOf(3, 270, 400)];
      }),
    });
    const inspector = page.locator('[data-slot="inspector"]');
    await expect(inspector).toContainText("Select a corner on the circuit to inspect it.");

    // Click the line inside zone 1 (a point near 12% of the lap, about 48 m).
    const at = await trackPoint(page, 0.12);
    await page.mouse.click(at.x, at.y);
    await expect(zoneButton(page, /^Zone 1/)).toHaveAttribute("aria-pressed", "true");
    await expect(page).toHaveURL(/zone=1/);
    await expect(inspector).not.toContainText("Select a corner on the circuit to inspect it.");

    // Roving tab stop: arrows move focus, Enter selects, Space selects.
    const z1 = zoneButton(page, /^Zone 1/);
    const z2 = zoneButton(page, /^Zone 2/);
    const z3 = zoneButton(page, /^Zone 3/);
    await z1.focus();
    await page.keyboard.press("ArrowRight");
    await expect(z2).toBeFocused();
    await expect(z2).toHaveAttribute("tabindex", "0");
    await expect(z1).toHaveAttribute("tabindex", "-1");
    await expect(z3).toHaveAttribute("tabindex", "-1");
    await page.keyboard.press("End");
    await expect(z3).toBeFocused();
    await page.keyboard.press("ArrowRight");
    await expect(z1).toBeFocused();
    await page.keyboard.press("ArrowLeft");
    await expect(z3).toBeFocused();
    await page.keyboard.press("Enter");
    await expect(z3).toHaveAttribute("aria-pressed", "true");
    await expect(z1).toHaveAttribute("aria-pressed", "false");
    await expect(page).toHaveURL(/zone=3/);
    await page.keyboard.press("Home");
    await page.keyboard.press("Space");
    await expect(z1).toHaveAttribute("aria-pressed", "true");
  });

  test("hovering the line shares a cursor station and clears on leave", async ({ page }) => {
    await open(page);
    const cursor = page.getByTestId("circuit-cursor");
    await expect(cursor).toHaveCSS("visibility", "hidden");
    const at = await trackPoint(page, 0.3);
    await page.mouse.move(at.x, at.y);
    await expect(cursor).toHaveCSS("visibility", "visible");
    const well = (await page.getByTestId("circuit-well").boundingBox())!;
    await page.mouse.move(well.x + 4, well.y + 4);
    await expect(cursor).toHaveCSS("visibility", "hidden");
  });

  test("play advances both markers and stops at longer lap", async ({ page }) => {
    await open(page);
    await page.getByLabel("Replay rate").selectOption("4");
    await expect(toggle(page)).toHaveText("Play");
    await toggle(page).click();
    await expect(toggle(page)).toHaveText("Pause");

    const a = marker(page, "A");
    const b = marker(page, "B");
    await expect(a).toHaveAttribute("data-state", "running");
    await expect(b).toHaveAttribute("data-state", "running");
    const a0 = await stationOf(a);
    await expect.poll(() => stationOf(a)).toBeGreaterThan(a0);
    // B covers less ground per second than A, so the two markers separate.
    await expect.poll(async () => (await stationOf(a)) - (await stationOf(b))).toBeGreaterThan(5);

    // Playback ends at the longer official lap (11200 ms) and does not loop.
    await expect(toggle(page)).toHaveText("Play", { timeout: 15_000 });
    await expect(page.getByTestId("replay-readout")).toHaveText("11.200 / 11.200");
    await expect(chip(page, "A")).toContainText("Finished");
    await expect(chip(page, "B")).toContainText("Finished");
    await expect(slider(page)).toHaveAttribute("aria-valuetext", "11.2 s of 11.200");
  });

  test("shorter lap shows Finished", async ({ page }) => {
    await open(page);
    await slider(page).fill("9800");
    await expect(chip(page, "A")).toContainText("Finished");
    await expect(chip(page, "A")).toHaveAttribute("data-status", "finished");
    await expect(chip(page, "B")).toContainText("Running");
    await expect(marker(page, "A")).toBeHidden();
    await expect(marker(page, "B")).toBeVisible();
    await expect(slider(page)).toHaveAttribute("aria-valuetext", "9.8 s of 11.200");
    await expect(page.getByTestId("replay-readout")).toHaveText("9.800 / 11.200");
  });

  test("marker hidden inside gap", async ({ page }) => {
    await open(page);
    await slider(page).fill("3000");
    await expect(chip(page, "B")).toContainText("No position data");
    await expect(marker(page, "B")).toBeHidden();
    await expect(chip(page, "A")).toContainText("Running");
    await expect(marker(page, "A")).toBeVisible();
    await slider(page).fill("5000");
    await expect(chip(page, "B")).toContainText("Running");
    await expect(marker(page, "B")).toBeVisible();
    // Every chip carries the driver code and the word, never colour alone.
    await expect(chip(page, "A")).toContainText("TSA");
    await expect(chip(page, "B")).toContainText("TSB");
  });

  test("scrub pauses replay", async ({ page }) => {
    await open(page);
    await toggle(page).click();
    await expect(toggle(page)).toHaveText("Pause");
    await scrub(page, 50);
    await expect(toggle(page)).toHaveText("Play");
    await expect(page.getByText("Inspecting a station on the line")).toBeVisible();
    // Both markers sit at the shared station, separated across the track and outlined.
    const a = marker(page, "A");
    const b = marker(page, "B");
    await expect(a).toHaveAttribute("data-station", "50.0");
    await expect(b).toHaveAttribute("data-station", "50.0");
    const boxA = await a.locator("circle").last().boundingBox();
    const boxB = await b.locator("rect").last().boundingBox();
    const centre = (box: { x: number; y: number; width: number; height: number }) => [box.x + box.width / 2, box.y + box.height / 2];
    const [ax, ay] = centre(boxA!);
    const [bx, by] = centre(boxB!);
    // About 7 px either side of the line.
    expect(Math.hypot(ax - bx, ay - by)).toBeGreaterThan(11);
    // B has no position coverage near 100 m: its marker is hidden there, A's is not.
    await scrub(page, 100);
    await expect(b).toBeHidden();
    await expect(a).toBeVisible();
    // Playing again returns to elapsed mode.
    await toggle(page).click();
    await expect(page.getByText("Inspecting a station on the line")).toHaveCount(0);
    await toggle(page).click();
  });

  test("selection change resets replay and zone", async ({ page }) => {
    await open(page);
    await slider(page).fill("5000");
    await zoneButton(page, /^Zone 1/).focus();
    await page.keyboard.press("Enter");
    await expect(zoneButton(page, /^Zone 1/)).toHaveAttribute("aria-pressed", "true");
    // Battle B is rejected in the fixture: the map gives way to its frame, and nothing is kept.
    await page.getByLabel("Battle", { exact: true }).selectOption("B");
    await expect(page.getByTestId("circuit-svg")).toHaveCount(0);
    await page.getByLabel("Battle", { exact: true }).selectOption("A");
    await expect(page.getByTestId("replay-slider")).toBeEnabled();
    await expect(page.getByTestId("replay-readout")).toHaveText(/^0\.000 \//);
    await expect(zoneButton(page, /^Zone 1/)).toHaveAttribute("aria-pressed", "false");
  });

  test("zoom buttons and reset", async ({ page }) => {
    await open(page);
    const zoomIn = page.getByRole("button", { name: "Zoom in" });
    const zoomOut = page.getByRole("button", { name: "Zoom out" });
    const reset = page.getByRole("button", { name: "Reset view" });
    await expect(zoomOut).toBeDisabled();
    await expect(reset).toBeDisabled();
    await zoomIn.click();
    expect(await zoomOf(page)).toBeGreaterThan(1.5);
    await expect(zoomOut).toBeEnabled();
    await expect(reset).toBeEnabled();
    await zoomOut.click();
    await expect(svg(page)).toHaveAttribute("data-zoom", "1.00");
    for (let i = 0; i < 8; i++) {
      if (await zoomIn.isDisabled()) break;
      await zoomIn.click();
    }
    await expect(svg(page)).toHaveAttribute("data-zoom", "8.00");
    await expect(zoomIn).toBeDisabled();
    await reset.click();
    await expect(svg(page)).toHaveAttribute("data-zoom", "1.00");

    // Keys act while focus is inside the map.
    await zoneButton(page, /^Zone 1/).focus();
    await page.keyboard.press("+");
    expect(await zoomOf(page)).toBeGreaterThan(1.5);
    await page.keyboard.press("-");
    await expect(svg(page)).toHaveAttribute("data-zoom", "1.00");
    await page.keyboard.press("=");
    await page.keyboard.press("0");
    await expect(svg(page)).toHaveAttribute("data-zoom", "1.00");

    // Unit-size labels: zooming scales positions, not text.
    await zoomIn.click();
    await expect(page.getByTestId("circuit-zone-label").locator("text").first()).toBeVisible();
  });

  test("next and previous zone select and centre", async ({ page }) => {
    await open(page, {
      transform: editReference((d) => {
        d.zones = [zoneOf(1, 0, 130), zoneOf(2, 130, 270), zoneOf(3, 270, 400)];
      }),
    });
    await page.getByRole("button", { name: "Next zone" }).click();
    await expect(zoneButton(page, /^Zone 1/)).toHaveAttribute("aria-pressed", "true");
    expect(await zoomOf(page)).toBeGreaterThanOrEqual(2.5);
    await page.getByRole("button", { name: "Next zone" }).click();
    await expect(zoneButton(page, /^Zone 2/)).toHaveAttribute("aria-pressed", "true");
    await page.getByRole("button", { name: "Previous zone" }).click();
    await expect(zoneButton(page, /^Zone 1/)).toHaveAttribute("aria-pressed", "true");
    await page.getByRole("button", { name: "Previous zone" }).click();
    await expect(zoneButton(page, /^Zone 3/)).toHaveAttribute("aria-pressed", "true");
  });

  test("rate select changes the replay rate", async ({ page }) => {
    await open(page);
    const rate = page.getByLabel("Replay rate");
    await expect(rate).toHaveValue("1");
    await rate.selectOption("0.25");
    await expect(rate).toHaveValue("0.25");
    const options = await rate.locator("option").allTextContents();
    expect(options).toEqual(["0.25×", "0.5×", "1×", "2×", "4×"]);
  });

  test("expand dialog traps and restores focus", async ({ page }) => {
    await open(page);
    const expand = page.getByRole("button", { name: "Expand map" });
    await expand.focus();
    await expand.click();
    const dialog = page.getByTestId("circuit-dialog");
    await expect(dialog).toBeVisible();
    expect(await dialog.evaluate((d) => (d as HTMLDialogElement).open)).toBe(true);
    await expect(dialog.getByTestId("circuit-svg")).toBeVisible();
    await expect(dialog.getByTestId("replay-bar")).toBeVisible();
    await expect(dialog.getByTestId("synthetic-label")).toBeVisible();
    await expect(page.getByRole("button", { name: "Close expanded map" })).toBeVisible();

    // Focus is inside the dialog and stays there while tabbing.
    const inside = () => page.evaluate(() => !!document.activeElement?.closest("dialog"));
    expect(await inside()).toBe(true);
    for (let i = 0; i < 16; i++) {
      await page.keyboard.press("Tab");
      expect(await inside()).toBe(true);
    }

    await page.keyboard.press("Escape");
    await expect(dialog).toBeHidden();
    await expect(page.getByRole("button", { name: "Expand map" })).toBeFocused();

    // The same instrument opens and closes again from its own button.
    await page.getByRole("button", { name: "Expand map" }).click();
    await expect(dialog).toBeVisible();
    await page.getByRole("button", { name: "Close expanded map" }).click();
    await expect(dialog).toBeHidden();
    await expect(page.getByRole("button", { name: "Expand map" })).toBeFocused();
  });

  test("no animation frames while paused (rAF count)", async ({ page }) => {
    await page.addInitScript(() => {
      const w = window as unknown as { __raf: number };
      w.__raf = 0;
      const original = window.requestAnimationFrame.bind(window);
      window.requestAnimationFrame = (cb: FrameRequestCallback) => {
        w.__raf += 1;
        return original(cb);
      };
    });
    await open(page);
    const frames = () => page.evaluate(() => (window as unknown as { __raf: number }).__raf);

    // Let load-time work settle, then count over a quiet window.
    await page.waitForTimeout(400);
    const idleStart = await frames();
    await page.waitForTimeout(600);
    expect(await frames()).toBe(idleStart);

    // Playing drives frames; pausing stops them again.
    await toggle(page).click();
    await expect.poll(frames).toBeGreaterThan(idleStart + 3);
    await toggle(page).click();
    await expect(toggle(page)).toHaveText("Play");
    await page.waitForTimeout(100);
    const pausedAt = await frames();
    await page.waitForTimeout(600);
    expect(await frames()).toBe(pausedAt);

    // Hovering and zooming are not animation either.
    const at = await trackPoint(page, 0.4);
    await page.mouse.move(at.x, at.y);
    await page.getByRole("button", { name: "Zoom in" }).click();
    await page.waitForTimeout(300);
    expect(await frames()).toBe(pausedAt);
  });
});

test.describe("circuit draw-in", () => {
  test.use({ reducedMotion: "no-preference" });

  test("strokes in once for a new reference and not again after expand", async ({ page }) => {
    await mockTrackside(page);
    await page.goto("/trackside");
    const track = page.getByTestId("circuit-track");
    await expect(track).toBeVisible();
    // The reveal mask is on the line group while drawing and removed when it ends.
    const group = track.locator("..");
    await expect(group).not.toHaveAttribute("mask", /.+/, { timeout: 5000 });
    await expect(svg(page)).toBeVisible();

    await page.getByRole("button", { name: "Expand map" }).click();
    await expect(page.getByTestId("circuit-dialog")).toBeVisible();
    const inDialog = page.getByTestId("circuit-dialog").getByTestId("circuit-track");
    await expect(inDialog).toBeVisible();
    await expect(inDialog.locator("..")).not.toHaveAttribute("mask", /.+/);
  });
});
