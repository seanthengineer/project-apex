import { expect, test, type Page } from "@playwright/test";

/**
 * LAB PROTOTYPE (M10 Stage 2): the engineering-to-carbon transition on
 * /lab/car-transition. The key property: it starts as a drawing and ends on
 * exactly the approved car in the approved studio and hero frame.
 */

async function ready(page: Page) {
  await page.waitForFunction(() => Boolean(window.__apexTransition?.ready), undefined, { timeout: 30_000 });
}

const at = (page: Page, t: number) =>
  page.evaluate((t) => {
    window.__apexTransition!.seek(t);
    return window.__apexTransition!.info();
  }, t);

test.describe("lab: engineering-to-carbon transition", () => {
  test("renders, is not indexed and is linked from the lab index", async ({ page }) => {
    const response = await page.goto("/lab/car-transition");
    expect(response?.status()).toBe(200);
    await expect(page.getByRole("heading", { level: 1 })).toHaveAccessibleName("Engineering-to-carbon transition");
    await expect(page.locator('meta[name="robots"]')).toHaveAttribute("content", /noindex/);
    await page.goto("/lab");
    await expect(page.getByRole("link", { name: /Engineering-to-carbon transition/ })).toHaveAttribute(
      "href",
      "/lab/car-transition",
    );
  });

  test("ends on the approved car, studio and hero frame", async ({ page }) => {
    await page.goto("/lab/car-2026");
    await page.waitForFunction(() => Boolean(window.__apexCar2026?.ready), undefined, { timeout: 30_000 });
    const approved = await page.evaluate(() => window.__apexCar2026!.info());

    await page.goto("/lab/car-transition");
    await ready(page);
    const end = await at(page, 12);
    expect(end.camera.fov).toBe(end.hero.fov);
    end.camera.pos.forEach((v, i) => expect(v).toBeCloseTo(end.hero.pos[i], 9));
    end.camera.target.forEach((v, i) => expect(v).toBeCloseTo(end.hero.target[i], 9));
    expect(end.maxExplode).toBe(0);
    expect(end.visible).toEqual({
      carbon: end.pieces,
      primer: 0,
      drawing: 0,
      envelope: false,
      grid: false,
      scanPlane: false,
    });
    expect(end.light).toBe(1);
    expect(end.envIntensity).toBe(1);
    expect(end.envRotation).toBeCloseTo(0, 12);
    expect(end.shadowOpacity).toBeCloseTo(0.42, 12);
    // Same car: same triangles, dimensions and envelope checks as the approved page.
    expect(end.triangles).toBe(approved.triangles);
    expect(end.dims).toEqual(approved.dims);
    for (const c of end.checks) expect(c.worstMm, c.name).toBeLessThanOrEqual(1);
  });

  test("starts as a drawing and passes through every layer", async ({ page }) => {
    await page.goto("/lab/car-transition");
    await ready(page);
    const start = await at(page, 0);
    expect(start.visible.carbon).toBe(0);
    expect(start.visible.primer).toBe(0);
    expect(start.light).toBe(0);
    expect(start.maxExplode).toBe(1);
    expect(start.envelopeDrawn).toBe(0);
    expect(start.camera.fov).toBe(16);

    const drawing = await at(page, 4.4);
    expect(drawing.visible.drawing).toBe(drawing.pieces);
    expect(drawing.visible.carbon).toBe(0);
    expect(drawing.maxExplode).toBe(1);

    const sweep = await at(page, 8.3);
    expect(sweep.maxExplode).toBe(0);
    expect(sweep.visible.carbon).toBeGreaterThan(0);
    expect(sweep.visible.primer).toBeGreaterThan(0);
    expect(sweep.visible.drawing).toBeGreaterThan(0);
    expect(sweep.visible.scanPlane).toBe(true);
  });

  test("scrubbing is deterministic in either direction", async ({ page }) => {
    await page.goto("/lab/car-transition");
    await ready(page);
    for (const t of [5.5, 8.6, 10.7]) {
      const a = await at(page, t);
      await at(page, 11.9);
      await at(page, 0.3);
      const b = await at(page, t);
      expect(b).toEqual(a);
    }
  });

  test("assembly checks report as their components dock", async ({ page }) => {
    await page.goto("/lab/car-transition");
    await ready(page);
    const caption = page.getByTestId("transition-caption");
    await at(page, 4.9);
    await expect(caption).toContainText("docking");
    await at(page, 6.99);
    await expect(caption).not.toContainText("docking");
    await expect(caption).toContainText("0.0 mm over");
  });

  test("plays on load with full motion", async ({ page }) => {
    await page.goto("/lab/car-transition");
    await ready(page);
    await expect
      .poll(() => page.evaluate(() => window.__apexTransition!.info().t), { timeout: 10_000 })
      .toBeGreaterThan(0.2);
    await expect(page.getByTestId("transition-mode")).toContainText("full sequence");
  });

  test("reduced motion opens on the finished car and jumps between stills", async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto("/lab/car-transition");
    await ready(page);
    await expect(page.getByTestId("transition-mode")).toContainText("reduced motion");
    const info = await page.evaluate(() => window.__apexTransition!.info());
    expect(info.t).toBe(12);
    expect(info.playing).toBe(false);
    await page.getByRole("button", { name: "Chapter 02, Section drawing" }).click();
    const still = await page.evaluate(() => window.__apexTransition!.info());
    expect(still.t).toBeCloseTo(4.45, 6);
    expect(still.playing).toBe(false);
  });
});
