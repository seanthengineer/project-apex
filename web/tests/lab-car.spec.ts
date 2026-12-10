import { expect, test, type Page } from "@playwright/test";

/**
 * LAB PROTOTYPE (M10 Stage 2): rendering feasibility on /lab/car, and the
 * isolation of three.js from the production pages.
 */

async function sceneReady(page: Page) {
  await page.waitForFunction(
    () => Boolean(window.__apexCar?.built) && (window.__apexCar?.frames() ?? 0) > 0,
    undefined,
    { timeout: 30_000 },
  );
}

test.describe("lab: car rendering feasibility", () => {
  test("renders, is not indexed and labels the subject as not a car", async ({ page }) => {
    const response = await page.goto("/lab/car");
    expect(response?.status()).toBe(200);
    await expect(page.getByRole("heading", { level: 1 })).toHaveAccessibleName(
      "Car rendering feasibility",
    );
    await expect(page.locator('meta[name="robots"]')).toHaveAttribute("content", /noindex/);
    await expect(page.getByRole("img", { name: /Not a car/ })).toBeVisible();
  });

  test("the reveal finishes and rendering then stops (on-demand frame loop)", async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "no-preference" });
    await page.goto("/lab/car");
    await sceneReady(page);
    await page.waitForFunction(() => !window.__apexCar!.state().playing, undefined, {
      timeout: 15_000,
    });
    const before = await page.evaluate(() => window.__apexCar!.frames());
    await page.waitForTimeout(1000);
    const after = await page.evaluate(() => window.__apexCar!.frames());
    expect(after).toBe(before);

    // Seeking asks for exactly the frames it needs.
    await page.evaluate(() => window.__apexCar!.seek(1.2));
    await page.waitForFunction((n) => window.__apexCar!.frames() > n, after);
    expect(await page.evaluate(() => window.__apexCar!.state())).toEqual({ t: 1.2, playing: false });
  });

  test("reduced motion shows the final frame without the reveal", async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto("/lab/car");
    await sceneReady(page);
    const state = await page.evaluate(() => window.__apexCar!.state());
    expect(state.playing).toBe(false);
    expect(state.t).toBeCloseTo(2.8, 5);
  });

  test("three.js is not shipped to the production pages", async ({ page, request }) => {
    const scriptsOn = async (path: string) => {
      await page.goto(path);
      if (path === "/lab/car") await sceneReady(page);
      const urls = await page.evaluate(() =>
        performance
          .getEntriesByType("resource")
          .map((e) => e.name)
          .filter((n) => n.endsWith(".js")),
      );
      return Promise.all(urls.map(async (u) => ({ u, body: await (await request.get(u)).text() })));
    };
    // Positive control: the marker string is present where three.js is loaded.
    const lab = await scriptsOn("/lab/car");
    expect(lab.some((s) => s.body.includes("WebGLRenderer"))).toBe(true);

    for (const path of ["/trackside", "/research"]) {
      const scripts = await scriptsOn(path);
      expect(scripts.length).toBeGreaterThan(0);
      for (const s of scripts) {
        expect(s.body, `${path} loads ${s.u}`).not.toContain("WebGLRenderer");
      }
    }

    // Since Stage 2d the homepage has a car scene, but only as a lazily loaded chunk: nothing
    // the server HTML references (the bundle evaluated at hydration) contains three.js.
    const html = await (await request.get("/")).text();
    const initial = [...html.matchAll(/<(?:script[^>]*\ssrc|link[^>]*\shref)="([^"]+\.js)"/g)].map((m) => m[1]);
    expect(initial.length).toBeGreaterThan(0);
    for (const u of initial) {
      expect(await (await request.get(u)).text(), `/ references ${u}`).not.toContain("WebGLRenderer");
    }
  });

  test("no em dashes and no horizontal overflow on /lab/car", async ({ page }) => {
    await page.goto("/lab/car");
    await sceneReady(page);
    const text = await page.locator("body").innerText();
    expect(text).not.toContain("—");
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(overflow).toBeLessThanOrEqual(0);
  });
});
