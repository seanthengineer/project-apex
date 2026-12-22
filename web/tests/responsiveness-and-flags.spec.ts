import { expect, test } from "@playwright/test";
import { mockTrackside } from "./trackside-helpers";

const IOS_IPHONE_CHROME_UA =
  "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/126.0.6478.108 Mobile/15E148 Safari/604.1";
const IOS_IPAD_CHROME_UA =
  "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/126.0.6478.108 Safari/604.1";

test.describe("metallic flags iOS/iPadOS Chrome transparency and Retina rendering", () => {
  for (const device of [
    { name: "iPhone Chrome (CriOS)", ua: IOS_IPHONE_CHROME_UA, width: 390, height: 844, dpr: 3 },
    { name: "iPad Chrome (desktop UA + CriOS)", ua: IOS_IPAD_CHROME_UA, width: 1024, height: 768, dpr: 2 },
  ]) {
    test(`${device.name}: renders true-alpha canvas with transparent corners and Retina backing store`, async ({ browser }) => {
      const ctx = await browser.newContext({
        viewport: { width: device.width, height: device.height },
        deviceScaleFactor: device.dpr,
        hasTouch: true,
        isMobile: device.width < 600,
        userAgent: device.ua,
      });
      const page = await ctx.newPage();
      await page.addInitScript(() => sessionStorage.setItem("apex-intro", "seen"));
      await page.goto("/");

      await page.evaluate(() => {
        document.getElementById("destinations")?.scrollIntoView({ behavior: "instant", block: "start" });
      });

      const flags = page.locator('[data-dest="trackside"] [data-renderer]');
      await expect(flags).toHaveAttribute("data-renderer", "canvas-alpha");
      // Never falls back to black-background MP4 or mix-blend-mode: lighten.
      await expect(flags.locator("video")).toHaveCount(0);

      const canvas = flags.locator("canvas");
      await expect(canvas).toHaveAttribute("data-ready", "true", { timeout: 15_000 });

      const inspection = await flags.evaluate((root) => {
        const c = root.querySelector("canvas")!;
        const img = root.querySelector("img")!;
        const rect = c.getBoundingClientRect();
        const ctx2d = c.getContext("2d")!;
        const topLeftAlpha = ctx2d.getImageData(2, 2, 1, 1).data[3];
        const topRightAlpha = ctx2d.getImageData(Math.max(0, c.width - 3), 2, 1, 1).data[3];
        const bottomLeftAlpha = ctx2d.getImageData(2, Math.max(0, c.height - 3), 1, 1).data[3];
        // Sample across the central band to confirm the flags themselves actually drew opaque pixels.
        const mid = ctx2d.getImageData(
          Math.floor(c.width * 0.2),
          Math.floor(c.height * 0.2),
          Math.max(1, Math.floor(c.width * 0.6)),
          Math.max(1, Math.floor(c.height * 0.6)),
        ).data;
        let opaquePixels = 0;
        for (let i = 3; i < mid.length; i += 4) {
          if (mid[i] > 200) opaquePixels++;
        }
        return {
          canvasW: c.width,
          canvasH: c.height,
          cssW: Math.round(rect.width),
          blend: getComputedStyle(c).mixBlendMode,
          imgSrc: img.getAttribute("src"),
          topLeftAlpha,
          topRightAlpha,
          bottomLeftAlpha,
          opaquePixels,
        };
      });

      expect(inspection.blend).toBe("normal");
      expect(inspection.imgSrc).toContain("alpha");
      expect(inspection.topLeftAlpha).toBe(0);
      expect(inspection.topRightAlpha).toBe(0);
      expect(inspection.bottomLeftAlpha).toBe(0);
      expect(inspection.opaquePixels).toBeGreaterThan(1000);
      // Retina backing resolution exceeds CSS width at DPR >= 2.
      expect(inspection.canvasW).toBeGreaterThan(inspection.cssW);

      await ctx.close();
    });
  }

  test("reduced motion renders static alpha poster with no video or canvas", async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.addInitScript(() => sessionStorage.setItem("apex-intro", "seen"));
    await page.goto("/");
    const flags = page.locator('[data-dest="trackside"] [data-renderer]');
    await expect(flags).toHaveAttribute("data-renderer", "static");
    await expect(flags.locator("video")).toHaveCount(0);
    await expect(flags.locator("canvas")).toHaveCount(0);
    await expect(flags.locator("img")).toHaveAttribute("src", /resting-alpha/);
  });
});

test.describe("universal responsiveness regressions (320px to 3840px, portrait & landscape)", () => {
  test("no horizontal overflow at 320px across Landing, Trackside, Research Lab and M04/M05/M07/M08", async ({ browser }) => {
    const ctx = await browser.newContext({
      viewport: { width: 320, height: 568 },
      hasTouch: true,
      isMobile: true,
    });
    const page = await ctx.newPage();
    await mockTrackside(page);
    await page.addInitScript(() => {
      sessionStorage.setItem("apex-intro", "seen");
      sessionStorage.setItem("apex-research-intro", "1");
      for (let i = 1; i <= 9; i++) sessionStorage.setItem(`apex-lab-m0${i}-intro`, "1");
    });

    for (const route of ["/", "/trackside", "/research", "/research/m04", "/research/m05", "/research/m07", "/research/m08"]) {
      await page.goto(route);
      if (route === "/trackside") {
        await page.waitForSelector('[data-testid="telemetry-chart"][data-ready="true"]', { timeout: 15_000 });
      }
      await page.waitForTimeout(250);
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
      );
      expect(overflow, `horizontal overflow on ${route} at 320x568`).toBeLessThanOrEqual(0);
    }
    await ctx.close();
  });

  test("landing statement clears fixed header in phone portrait (320x568) and phone landscape (844x390)", async ({ browser }) => {
    for (const vp of [
      { width: 320, height: 568 },
      { width: 844, height: 390 },
    ]) {
      const ctx = await browser.newContext({ viewport: vp, hasTouch: true, isMobile: true });
      const page = await ctx.newPage();
      await page.addInitScript(() => sessionStorage.setItem("apex-intro", "seen"));
      await page.goto("/");
      await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
      await page.waitForTimeout(350);

      const rects = await page.evaluate(() => {
        const hdr = document.querySelector("body > header")!.getBoundingClientRect();
        const body = document.querySelector('[aria-label="About APEX"] > div')!.getBoundingClientRect();
        return { hdrBottom: hdr.bottom, bodyTop: body.top };
      });
      expect(rects.bodyTop, `statement overlaps header at ${vp.width}x${vp.height}`).toBeGreaterThanOrEqual(rects.hdrBottom - 1);
      await ctx.close();
    }
  });

  test("research gallery does not overlap heading or counter in phone landscape (844x390)", async ({ browser }) => {
    const ctx = await browser.newContext({ viewport: { width: 844, height: 390 }, hasTouch: true, isMobile: true });
    const page = await ctx.newPage();
    await page.addInitScript(() => sessionStorage.setItem("apex-research-intro", "1"));
    await page.goto("/research");
    await page.waitForFunction(() => Boolean(window.__apexGallery02));
    await page.waitForTimeout(250);

    const overlap = await page.evaluate(() => {
      const h = document.querySelector("main h1")!.getBoundingClientRect();
      const plate = document.querySelector('[data-slug="m01"]')!.getBoundingClientRect();
      const counter = document.querySelector("[data-counter]")!.getBoundingClientRect();
      const hit = (a: DOMRect, b: DOMRect) => a.right > b.left && a.left < b.right && a.bottom > b.top && a.top < b.bottom;
      return { headingPlate: hit(h, plate), counterPlate: hit(counter, plate) };
    });

    expect(overlap.headingPlate).toBe(false);
    expect(overlap.counterPlate).toBe(false);
    await ctx.close();
  });

  test("orientation change between portrait and landscape keeps zero overflow on Trackside", async ({ browser }) => {
    const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });
    const page = await ctx.newPage();
    await mockTrackside(page);
    await page.goto("/trackside");
    await page.waitForSelector('[data-testid="telemetry-chart"][data-ready="true"]', { timeout: 15_000 });

    for (const vp of [
      { width: 844, height: 390 },
      { width: 768, height: 1024 },
      { width: 1024, height: 768 },
      { width: 390, height: 844 },
    ]) {
      await page.setViewportSize(vp);
      await page.waitForTimeout(250);
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
      );
      expect(overflow, `overflow after resize to ${vp.width}x${vp.height}`).toBeLessThanOrEqual(0);
    }
    await ctx.close();
  });

  test("touchscreen interactions work cleanly on Trackside controls and global site menu", async ({ browser }) => {
    const ctx = await browser.newContext({
      viewport: { width: 390, height: 844 },
      deviceScaleFactor: 3,
      hasTouch: true,
      isMobile: true,
    });
    const page = await ctx.newPage();
    await mockTrackside(page);
    await page.goto("/trackside");
    await page.waitForSelector('[data-testid="telemetry-chart"][data-ready="true"]', { timeout: 15_000 });

    // Circuit map layer toggles are comfortable >= 44px touch targets on touch devices and toggle on tap.
    const cornersBtn = page.getByRole("button", { name: "Corners", exact: true });
    const box = await cornersBtn.boundingBox();
    expect(box?.height ?? 0).toBeGreaterThanOrEqual(42);
    const beforePressed = await cornersBtn.getAttribute("aria-pressed");
    await cornersBtn.tap();
    const afterPressed = await cornersBtn.getAttribute("aria-pressed");
    expect(afterPressed).not.toBe(beforePressed);

    // Site menu drawer opens and closes smoothly via touch tap.
    const menuTrigger = page.locator("button[class*='menuTrigger']");
    const triggerBox = await menuTrigger.boundingBox();
    expect(triggerBox?.width ?? 0).toBeGreaterThanOrEqual(44);
    expect(triggerBox?.height ?? 0).toBeGreaterThanOrEqual(44);
    await menuTrigger.tap();
    await expect(page.getByRole("dialog", { name: "Site index" })).toBeVisible();
    await menuTrigger.tap();
    await expect(page.getByRole("dialog", { name: "Site index" })).toBeHidden();

    await ctx.close();
  });
});
