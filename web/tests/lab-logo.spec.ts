import { expect, test, type Page } from "@playwright/test";

/**
 * LAB PROTOTYPE (M10 Stage 2): corner-to-APEX reveal on /lab/logo.
 * The suite's server sets APEX_LAB=1; production deployments do not.
 */

type Snapshot = {
  mode: string;
  wipeX: number;
  glintX: number;
  lineOffset: number;
  lineOpacity: number;
  lineD: string;
  cornerOpacity: number;
  outlineOpacity: number;
  terminalOpacity: number;
};

async function waitForTimeline(page: Page) {
  await page.waitForFunction(() => Boolean(window.__apexLogo?.timeline));
}

/** Seek the reveal timeline (seconds) and read the state that matters. */
async function at(page: Page, time: number | "end"): Promise<Snapshot> {
  return page.evaluate((time) => {
    const logo = window.__apexLogo!;
    const tl = logo.timeline;
    tl.pause();
    if (time === "end") tl.progress(1);
    else tl.seek(time);
    const el = (l: string) => document.querySelector<SVGElement>(`[data-l="${l}"]`)!;
    const num = (l: string, a: string) => Number(el(l).getAttribute(a));
    const opacity = (l: string) => Number(getComputedStyle(el(l)).opacity);
    return {
      mode: logo.mode,
      wipeX: num("wipe", "x"),
      glintX: num("glint", "x"),
      lineOffset: num("line", "stroke-dashoffset"),
      lineOpacity: opacity("line"),
      lineD: el("line").getAttribute("d") ?? "",
      cornerOpacity: opacity("corner"),
      outlineOpacity: opacity("outline"),
      terminalOpacity: opacity("terminal"),
    };
  }, time);
}

test.describe("lab: logo reveal", () => {
  test("renders, is not indexed and names the mark APEX", async ({ page }) => {
    const response = await page.goto("/lab/logo");
    expect(response?.status()).toBe(200);
    await expect(page.getByRole("heading", { level: 1 })).toHaveAccessibleName(
      "Corner-to-APEX reveal",
    );
    await expect(page.locator('meta[name="robots"]')).toHaveAttribute(
      "content",
      /noindex/,
    );
    await expect(page.getByRole("img", { name: "APEX", exact: true })).toBeVisible();
  });

  test("full sequence: starts hidden, ends on the finished mark", async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "no-preference" });
    await page.goto("/lab/logo");
    await waitForTimeline(page);

    const start = await at(page, 0);
    expect(start.mode).toBe("full");
    expect(start.lineOffset).toBe(1); // racing line not yet drawn
    expect(start.wipeX).toBe(-840); // metal letters fully clipped
    expect(start.terminalOpacity).toBe(0);

    const end = await at(page, "end");
    expect(end.wipeX).toBe(-100); // the same clip as the server-rendered final state
    expect(end.glintX).toBe(590); // the glint has left the letters
    expect(end.cornerOpacity).toBe(0);
    expect(end.outlineOpacity).toBe(0);
    expect(end.lineOpacity).toBe(0);
    expect(end.terminalOpacity).toBe(1);
  });

  test("scrubbing draws the line progressively and reshapes it", async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "no-preference" });
    await page.goto("/lab/logo");
    await waitForTimeline(page);

    // Regression: CSS tweening rounded the px offset, so the line snapped on.
    const mid = await at(page, 0.6);
    expect(mid.lineOffset).toBeGreaterThan(0.05);
    expect(mid.lineOffset).toBeLessThan(0.95);

    // Regression: seek() suppresses callbacks, so an onUpdate-driven morph went stale.
    const corner = await at(page, 0.8);
    const arc = await at(page, "end");
    const backAtCorner = await at(page, 0.8);
    expect(arc.lineD).not.toBe(corner.lineD);
    expect(backAtCorner.lineD).toBe(corner.lineD);
  });

  test("Escape on the stage skips to the finished mark", async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "no-preference" });
    await page.goto("/lab/logo");
    await waitForTimeline(page);
    await page.evaluate(() => {
      window.__apexLogo!.timeline.pause(0);
    });
    const stage = page.getByRole("group", { name: /Logo reveal stage/ });
    await stage.focus();
    await page.keyboard.press("Escape");
    expect(await page.evaluate(() => window.__apexLogo!.timeline.progress())).toBe(1);
  });

  test("reduced motion: finished mark with a fade, nothing draws", async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto("/lab/logo");
    await waitForTimeline(page);
    await expect(page.getByTestId("reveal-mode")).toContainText("reduced motion");

    const duration = await page.evaluate(() => window.__apexLogo!.timeline.duration());
    expect(duration).toBeLessThanOrEqual(0.25);
    for (const t of [0, duration / 2, "end"] as const) {
      const s = await at(page, t);
      expect(s.mode).toBe("reduced");
      expect(s.wipeX).toBe(-100);
      expect(s.cornerOpacity).toBe(0);
      expect(s.outlineOpacity).toBe(0);
      expect(s.lineOpacity).toBe(0);
    }
  });

  test("the preview box switches to the reduced-motion state", async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "no-preference" });
    await page.goto("/lab/logo");
    await waitForTimeline(page);
    await page.getByLabel("Preview reduced motion").check();
    await expect(page.getByTestId("reveal-mode")).toContainText("reduced motion");
    expect(await page.evaluate(() => window.__apexLogo!.mode)).toBe("reduced");
  });

  for (const route of ["/lab", "/lab/logo"]) {
    test(`no em dashes and no horizontal overflow on ${route}`, async ({ page }) => {
      await page.goto(route);
      const text = await page.locator("body").innerText();
      expect(text).not.toContain("—");
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
      );
      expect(overflow).toBeLessThanOrEqual(0);
    });
  }
});
