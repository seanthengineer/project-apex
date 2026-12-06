import { expect, test, type Page } from "@playwright/test";

/**
 * LAB PROTOTYPE (M10 Research Lab Prototype 01): milestone cards on the APEX
 * corner arc at /lab/research-gallery. The suite's server sets APEX_LAB=1.
 */

const URL = "/lab/research-gallery";
const CODES = ["M01", "M02", "M03", "M04", "M05", "M06", "M07", "M08", "M08A", "M09", "M10"];

async function ready(page: Page) {
  await page.waitForFunction(() => Boolean(window.__apexGallery));
}

const state = (page: Page) => page.evaluate(() => window.__apexGallery!.state());

/** Scroll to a fractional stop without smoothing. */
async function scrollToStop(page: Page, k: number) {
  await page.evaluate((k) => {
    const s = window.__apexGallery!.state();
    window.scrollTo({ top: s.pinStart + k * s.step, behavior: "instant" });
  }, k);
}

async function settledOn(page: Page, i: number) {
  await expect.poll(async () => (await state(page)).active, { timeout: 5000 }).toBe(i);
  await expect
    .poll(
      async () => {
        const s = await state(page);
        return Math.abs(s.target - i) < 0.01 && Math.abs(s.shown - i) < 0.01;
      },
      { timeout: 5000 },
    )
    .toBe(true);
}

/** Click a point on screen where hit testing really lands on card i (cards are rotated, so not its box centre). */
async function clickVisiblePart(page: Page, i: number) {
  const point = await page.evaluate((i) => {
    const card = document.querySelectorAll<HTMLElement>("[data-gallery] ol a")[i];
    const r = card.getBoundingClientRect();
    const vw = document.documentElement.clientWidth;
    for (let fy = 0.5; fy < 0.95; fy += 0.05) {
      for (let x = Math.max(r.left, 2); x < Math.min(r.right, vw - 2); x += 4) {
        const y = r.top + r.height * fy;
        if (card.contains(document.elementFromPoint(x, y))) return { x, y };
      }
    }
    return null;
  }, i);
  expect(point, `card ${i} has a visible, clickable part`).not.toBeNull();
  await page.mouse.click(point!.x, point!.y);
}

test.describe("Research Lab gallery prototype", () => {
  test("renders every chapter in order, each with a description, M01 at the apex", async ({ page }) => {
    await page.goto(URL);
    await ready(page);
    const cards = page.getByRole("list", { name: "Research chapters, M01 to M10" }).getByRole("link");
    await expect(cards).toHaveCount(CODES.length);
    for (const [i, code] of CODES.entries()) {
      const card = cards.nth(i);
      await expect(card).toContainText(code);
      await expect(card).toHaveAttribute("href", `/research/${code.toLowerCase()}`);
      const described = await card.getAttribute("aria-describedby");
      const text = (await page.locator(`#${described}`).textContent()) ?? "";
      expect(text.length).toBeGreaterThan(40);
      // One or two sentences, and no em dashes (public copy rule).
      expect(text.split(/[.?!](?:\s|$)/).filter((s) => s.trim()).length).toBeLessThanOrEqual(2);
      expect(text).not.toContain("—");
    }
    await expect(cards.nth(0)).toHaveAttribute("aria-current", "step");
    await expect(cards.nth(8)).toContainText("Supplement to M08");
    await settledOn(page, 0);
  });

  test("the apex card is upright and centred; its neighbours lean down the arc", async ({ page }) => {
    await page.goto(URL);
    await ready(page);
    await scrollToStop(page, 4);
    await settledOn(page, 4);
    // "Settled" allows 0.01 of a stop (0.14 degrees); wait for the damping to finish exactly.
    await expect
      .poll(() => page.evaluate(() => {
        const s = window.__apexGallery!.state();
        return s.shown === s.target;
      }), { timeout: 5000 })
      .toBe(true);
    const geo = await page.evaluate(() => {
      const cards = [...document.querySelectorAll<HTMLElement>("[data-gallery] ol a")];
      const r = (el: HTMLElement) => el.getBoundingClientRect();
      const lean = (el: HTMLElement) => parseFloat(getComputedStyle(el.parentElement!).rotate) || 0;
      return {
        vw: document.documentElement.clientWidth,
        centre: (r(cards[4]).left + r(cards[4]).right) / 2,
        rotations: [lean(cards[3]), lean(cards[4]), lean(cards[5])],
        bottoms: [r(cards[3]).bottom, r(cards[4]).bottom, r(cards[5]).bottom],
      };
    });
    expect(Math.abs(geo.centre - geo.vw / 2)).toBeLessThan(2);
    expect(Math.abs(geo.rotations[1])).toBeLessThan(0.05);
    expect(geo.rotations[0]).toBeLessThan(-5);
    expect(geo.rotations[2]).toBeGreaterThan(5);
    expect(geo.bottoms[0]).toBeGreaterThan(geo.bottoms[1]);
    expect(geo.bottoms[2]).toBeGreaterThan(geo.bottoms[1]);
  });

  test("a partial scroll settles on the next card in the direction of travel", async ({ page }) => {
    await page.goto(URL);
    await ready(page);
    await scrollToStop(page, 2);
    await settledOn(page, 2);
    await scrollToStop(page, 2.3);
    await settledOn(page, 3);
    await scrollToStop(page, 2.8);
    await settledOn(page, 2);
  });

  test("arrow keys step along the arc and Enter opens the apex chapter", async ({ page }, testInfo) => {
    test.skip(testInfo.project.name === "mobile", "keyboard model is desktop");
    await page.goto(URL);
    await ready(page);
    await scrollToStop(page, 0);
    await settledOn(page, 0);
    await page.keyboard.press("ArrowRight");
    await settledOn(page, 1);
    await page.keyboard.press("ArrowRight");
    await settledOn(page, 2);
    await page.keyboard.press("ArrowLeft");
    await settledOn(page, 1);
    await page.keyboard.press("Enter");
    await expect(page).toHaveURL(/\/research\/m02$/);
  });

  test("two quick presses move two cards; a stalled step still lands on its card", async ({ page }, testInfo) => {
    test.skip(testInfo.project.name === "mobile", "keyboard model is desktop");
    await page.goto(URL);
    await ready(page);
    await scrollToStop(page, 3);
    await settledOn(page, 3);
    await page.keyboard.press("ArrowRight");
    await page.keyboard.press("ArrowRight");
    await settledOn(page, 5);
    // Block the main thread mid-step for longer than the settle delay (a device hitch).
    await page.keyboard.press("ArrowLeft");
    await page.waitForTimeout(60);
    await page.evaluate(() => {
      const t = performance.now();
      while (performance.now() - t < 400) {
        /* busy */
      }
    });
    await settledOn(page, 4);
  });

  test("Tab moves focus card by card and centres the focused card", async ({ page }, testInfo) => {
    test.skip(testInfo.project.name === "mobile", "keyboard model is desktop");
    await page.goto(URL);
    await ready(page);
    await scrollToStop(page, 0);
    await settledOn(page, 0);
    const cards = page.locator("[data-gallery] ol a");
    await cards.nth(0).focus();
    await page.keyboard.press("Tab");
    await expect(cards.nth(1)).toBeFocused();
    await settledOn(page, 1);
    await page.keyboard.press("ArrowRight");
    await expect(cards.nth(2)).toBeFocused();
    await settledOn(page, 2);
    await page.keyboard.press("Enter");
    await expect(page).toHaveURL(/\/research\/m03$/);
  });

  test("a click away from the apex brings that card to the apex; a click on the apex card opens it", async ({ page }) => {
    await page.goto(URL);
    await ready(page);
    await scrollToStop(page, 5);
    await settledOn(page, 5);
    await clickVisiblePart(page, 6);
    await settledOn(page, 6);
    await expect(page).toHaveURL(new RegExp(`${URL}$`));
    await clickVisiblePart(page, 6);
    await expect(page).toHaveURL(/\/research\/m07$/);
  });

  test("reduced motion: no entrance, and the cards step between stops without travelling", async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto(URL);
    await ready(page);
    await expect(page.locator("[data-gallery] [data-ready]")).toHaveAttribute("data-ready", "instant");
    await scrollToStop(page, 3.3);
    await page.waitForTimeout(50);
    expect(Number.isInteger((await state(page)).shown)).toBe(true);
    await settledOn(page, 4);
  });

  test("the stage fills the window below the header and nothing overflows sideways", async ({ page }) => {
    await page.goto(URL);
    await ready(page);
    await scrollToStop(page, 7);
    await settledOn(page, 7);
    const m = await page.evaluate(() => {
      const r = document.querySelector<HTMLElement>("[data-gallery] [data-ready]")!.getBoundingClientRect();
      const header = document.querySelector("body > header, header")!.getBoundingClientRect();
      return {
        top: r.top,
        bottom: r.bottom,
        width: r.width,
        vw: document.documentElement.clientWidth,
        vh: window.innerHeight,
        headerBottom: header.bottom,
        overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
      };
    });
    expect(Math.abs(m.top - m.headerBottom)).toBeLessThan(2);
    expect(Math.abs(m.bottom - m.vh)).toBeLessThan(2);
    expect(m.width).toBe(m.vw);
    expect(m.overflow).toBe(0);
  });

  test("the entrance plays once per session; a reload opens on the resting arc", async ({ page }) => {
    await page.goto(URL);
    await ready(page);
    const stage = page.locator("[data-gallery] [data-ready]");
    await expect(stage).toHaveAttribute("data-ready", "intro");
    await page.reload();
    await ready(page);
    await expect(stage).toHaveAttribute("data-ready", "instant");
    expect(await page.evaluate(() => document.documentElement.dataset.galleryIntro)).toBe("off");
  });

  test("without JavaScript the sequence still renders on the arc, M01 at the apex", async ({ browser }) => {
    const ctx = await browser.newContext({ javaScriptEnabled: false, viewport: { width: 1440, height: 900 } });
    const page = await ctx.newPage();
    await page.goto(URL);
    await page.waitForTimeout(1800); // the CSS entrance
    const card = page.locator("[data-gallery] ol a").first();
    await expect(card).toBeVisible();
    const box = (await card.boundingBox())!;
    expect(Math.abs(box.x + box.width / 2 - 720)).toBeLessThan(3);
    expect(await card.evaluate((el) => getComputedStyle(el).opacity)).toBe("1");
    await ctx.close();
  });
});
