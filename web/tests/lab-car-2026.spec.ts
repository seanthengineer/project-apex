import { expect, test, type Page } from "@playwright/test";

/**
 * LAB PROTOTYPE (M10 Stage 2): the original 2026 car feasibility model on
 * /lab/car-2026, built inside FIA Section C Issue 21 reference volumes.
 */

async function ready(page: Page) {
  await page.waitForFunction(() => Boolean(window.__apexCar2026?.ready), undefined, { timeout: 30_000 });
}

test.describe("lab: 2026 car feasibility", () => {
  test("renders, is not indexed and names the regulation baseline", async ({ page }) => {
    const response = await page.goto("/lab/car-2026");
    expect(response?.status()).toBe(200);
    await expect(page.getByRole("heading", { level: 1 })).toHaveAccessibleName("2026 car feasibility study");
    await expect(page.locator('meta[name="robots"]')).toHaveAttribute("content", /noindex/);
    await expect(page.getByText(/Section C, Issue 21/).first()).toBeVisible();
  });

  test("every modelled component stays inside its envelope, in both aero modes", async ({ page }) => {
    await page.goto("/lab/car-2026");
    await ready(page);
    for (const mode of ["corner", "straight"] as const) {
      await page.evaluate((m) => window.__apexCar2026!.setMode(m), mode);
      await page.waitForFunction((m) => window.__apexCar2026!.info().mode === m, mode);
      const info = await page.evaluate(() => window.__apexCar2026!.info());
      expect(info.regulation).toContain("Issue 21");
      const names = info.checks.map((c) => c.name);
      expect(names).toEqual(expect.arrayContaining(["fw", "body", "sidepod", "airbox", "tail", "within-width"]));
      if (mode === "corner") expect(names).toContain("rw");
      for (const c of info.checks) {
        expect(c.vertices, c.name).toBeGreaterThan(0);
        expect(c.worstMm, `${c.name}: ${c.rule}`).toBeLessThanOrEqual(1);
      }
      expect(info.dims.wheelbaseMm).toBe(3400);
      // Tyres and rims may pass the 950 mm half-width line; the rest may not (checked above).
      expect(info.dims.widthMm).toBeLessThan(1950);
    }
  });

  test("the five review views can be selected", async ({ page }) => {
    await page.goto("/lab/car-2026");
    await ready(page);
    for (const v of ["three-quarter", "side", "top", "front", "rear-three-quarter"]) {
      await page.getByRole("button", { name: v.replace(/-/g, " "), exact: true }).click();
      expect(await page.evaluate(() => window.__apexCar2026!.info().view)).toBe(v);
    }
  });
});
