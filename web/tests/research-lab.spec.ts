import { expect, test, type Page } from "@playwright/test";

/**
 * The Research Lab at /research: the owner-approved light exhibition gallery
 * (Research Lab Prototype 02), promoted to production in M10 Stage 3B. The
 * lab route /lab/research-gallery-02 renders the same component with a
 * prototype note and is checked at the end.
 */

const URL = "/research";
const LAB_URL = "/lab/research-gallery-02";
const HEADING = "Nine chapters exploring the science of Formula 1 qualifying performance.";
const CODES = ["M01", "M02", "M03", "M04", "M05", "M06", "M07", "M08", "M09"];

/** Owner-approved gallery copy (final revision, 5 December 2026), verbatim. */
const DESCRIPTIONS = [
  "Investigating what speed, throttle, braking state and gear telemetry reveal about differences between two qualifying laps.",
  "Exploring how separate laps can be aligned to a shared circuit reference, and how registration errors influence measurement accuracy.",
  "Identifying the laps that determine pole position and qualifying progression through official classification rules and timing evidence.",
  "Examining braking, minimum speed, throttle application and corner-exit behavior using spatially aligned telemetry.",
  "Testing whether performance differences persist across repeated qualifying laps and how speed differences develop along subsequent straights.",
  "Quantifying reconstruction errors across circuits and investigating the uncertainty associated with local timing estimates.",
  "Developing a reproducible framework that connects official qualifying results with multi-season telemetry and corner-level comparisons.",
  "Investigating the reliability of position data, official timing labels and the evidence required to support scientific claims.",
  "Examining braking, corner speed, throttle and gear patterns across qualifying battles while evaluating repeatability and measurement uncertainty.",
];
const SUBJECTS = [
  "Lap telemetry",
  "Spatial registration",
  "Qualifying boundaries",
  "Corner atlas",
  "Lap repeatability",
  "Timing uncertainty",
  "Integrated analysis",
  "Measurement integrity",
  "Corner dynamics",
];

const plates = (page: Page) => page.locator("[data-slug]");
const trigger = (page: Page) => page.locator("button[class*='menuTrigger']");

async function open(page: Page, path = URL) {
  // Returning visitor by default: the entrance is tested on its own.
  await page.addInitScript(() => sessionStorage.setItem("apex-research-intro", "1"));
  await page.goto(path);
  await page.waitForFunction(() => Boolean(window.__apexGallery02));
}

async function settledOn(page: Page, i: number) {
  await expect
    .poll(
      () =>
        page.evaluate(() => ({ t: window.__apexGallery02!.target, p: window.__apexGallery02!.p })),
      { timeout: 6000 },
    )
    .toEqual({ t: i, p: expect.closeTo(i, 2) });
}

/** A point where hit testing really lands on plate i (plates are turned in 3D). */
async function visiblePoint(page: Page, i: number) {
  const point = await page.evaluate((i) => {
    const card = document.querySelectorAll<HTMLElement>("[data-slug]")[i];
    const r = card.getBoundingClientRect();
    const vw = document.documentElement.clientWidth;
    for (let fy = 0.3; fy < 0.9; fy += 0.05) {
      for (let x = Math.max(r.left, 2); x < Math.min(r.right, vw - 2); x += 4) {
        const y = r.top + r.height * fy;
        if (card.contains(document.elementFromPoint(x, y))) return { x, y };
      }
    }
    return null;
  }, i);
  expect(point, `plate ${i} has a visible, selectable part`).not.toBeNull();
  return point!;
}

test.describe("Research Lab", () => {
  test("nine plates, M01 to M09, M08A folded into M08, counter 01 / 09", async ({ page }) => {
    await open(page);
    await expect(plates(page)).toHaveCount(9);
    const codes = await plates(page).evaluateAll((els) =>
      els.map((e) => e.querySelector("[class*='plateCode']")?.textContent),
    );
    expect(codes).toEqual(CODES);
    await expect(page.locator("[data-slug='m08a']")).toHaveCount(0);
    await expect(page.locator("[data-slug='m10']")).toHaveCount(0);
    await expect(page.locator("[data-counter]")).toHaveText(/01\s*\/\s*09/);
    // Every plate carries a drawing and an accessible description of it.
    for (const [i, code] of CODES.entries()) {
      const plate = plates(page).nth(i);
      await expect(plate).toHaveAccessibleName(new RegExp(`^${code}\\b`));
      await expect(plate.locator("svg[viewBox='0 0 300 300']")).toHaveCount(1);
      const described = await plate.evaluate(
        (el) =>
          (el.getAttribute("aria-describedby") ?? "")
            .split(" ")
            .map((id) => document.getElementById(id)?.textContent?.trim() ?? "")
            .filter(Boolean).length,
      );
      expect(described, `${code} caption and drawing description`).toBe(2);
    }
    // M08A keeps its own record and route, reachable from the M08 entry.
    await page.evaluate(() => window.__apexGallery02!.goTo(7));
    await settledOn(page, 7);
    await expect(page.getByRole("link", { name: /M08A, / }).first()).toHaveAttribute(
      "href",
      "/research/m08a",
    );
  });

  test("introduction, approved descriptions and subject labels; no status labels", async ({
    page,
  }) => {
    await open(page);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(HEADING);
    await expect(
      page.getByText(
        "From telemetry measurement and spatial alignment to corner dynamics, repeatability, timing uncertainty and the interpretation of evidence.",
      ),
    ).toBeAttached();
    const described = await plates(page).evaluateAll((els) =>
      els.map((el) =>
        (el.getAttribute("aria-describedby") ?? "")
          .split(" ")
          .map((id) => document.getElementById(id)?.querySelector("[class*='captionText']")?.textContent?.trim())
          .find(Boolean),
      ),
    );
    expect(described).toEqual(DESCRIPTIONS);
    const subjects = await plates(page).evaluateAll((els) =>
      els.map((el) => el.querySelector("[class*='stateText']")?.textContent?.trim()),
    );
    expect(subjects).toEqual(SUBJECTS);
    // No progress or verdict status in the gallery's text: plates, captions,
    // chrome and index. (The approved drawings are SVG and are left out: M07's
    // diagram labels its backend's complete, limited and rejected outcomes.)
    const shown = await page.locator("[data-immersive]").evaluate((root) => {
      const c = root.cloneNode(true) as HTMLElement;
      c.querySelectorAll("svg, [hidden]").forEach((n) => n.remove());
      return c.textContent ?? "";
    });
    expect(shown).not.toMatch(/\b(complete|open limits|in progress|software verified|acceptance not met)\b/i);
  });

  test("the header's logo is centred and stays centred, with no lab banner", async ({ page }) => {
    // Since the visual refinement (10 Dec 2026) the permanent site header replaces the gallery's
    // own wordmark: its logo, not a second mark, is the centred anchor over the gallery.
    await open(page);
    await expect(page.locator("body > header")).toBeVisible();
    await expect(page.getByText("Isolated work for owner review")).toBeHidden();
    const logo = page.locator("body > header").getByRole("link", { name: "APEX home" });
    const centre = async () =>
      logo.evaluate((el) => {
        const r = el.getBoundingClientRect();
        return r.left + r.width / 2 - document.documentElement.clientWidth / 2;
      });
    expect(Math.abs(await centre())).toBeLessThan(1);
    await page.evaluate(() => window.__apexGallery02!.goTo(6));
    await settledOn(page, 6);
    expect(Math.abs(await centre())).toBeLessThan(1);
    await trigger(page).click();
    await expect(page.getByRole("dialog", { name: "Site index" })).toBeVisible();
    await page.waitForTimeout(700);
    expect(Math.abs(await centre())).toBeLessThan(1);
  });

  test("no horizontal overflow", async ({ page }) => {
    await open(page);
    for (const i of [0, 4, 8]) {
      await page.evaluate((i) => window.__apexGallery02!.goTo(i), i);
      await settledOn(page, i);
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
      );
      expect(overflow).toBeLessThanOrEqual(0);
    }
  });

  test("neighbours stay visible", async ({ page }) => {
    await open(page);
    await page.evaluate(() => window.__apexGallery02!.goTo(4));
    await settledOn(page, 4);
    const opacity = await plates(page).evaluateAll((els) =>
      els.map((e) => Number(getComputedStyle(e).opacity)),
    );
    expect(opacity[4]).toBe(1);
    expect(opacity[3]).toBeGreaterThan(0.99);
    expect(opacity[5]).toBeGreaterThan(0.99);
    expect(opacity[2]).toBeGreaterThan(0.7);
    expect(opacity[6]).toBeGreaterThan(0.7);
  });

  test("arrow keys step one chapter, announce it and update the address", async ({ page }) => {
    await open(page);
    await page.keyboard.press("ArrowRight");
    await settledOn(page, 1);
    await page.keyboard.press("ArrowDown");
    await page.keyboard.press("ArrowDown");
    await settledOn(page, 3);
    await page.keyboard.press("ArrowLeft");
    await settledOn(page, 2);
    await expect(page.locator("[aria-live='polite']")).toHaveText(
      "M03, Decisive qualifying battles. Chapter 3 of 9.",
    );
    await expect(page.locator("[data-counter]")).toHaveText(/03\s*\/\s*09/);
    await expect(page).toHaveURL(/#m03$/);
  });

  test("a direct link opens on its chapter", async ({ page }) => {
    await open(page, `${URL}#m06`);
    await settledOn(page, 5);
    await expect(page.locator("[data-counter]")).toHaveText(/06\s*\/\s*09/);
  });

  test("selecting a neighbour centres it; selecting the centred plate opens the chapter", async ({
    page,
  }) => {
    await open(page);
    const p = await visiblePoint(page, 1);
    await page.mouse.click(p.x, p.y);
    await settledOn(page, 1);
    await expect(page).toHaveURL(new RegExp(`${URL}(#m0[12])?$`));
    const c = await visiblePoint(page, 1);
    await page.mouse.click(c.x, c.y);
    await expect(page).toHaveURL(/\/research\/m02$/);
  });

  test("Tab focus brings the focused plate to the centre", async ({ page, isMobile }) => {
    test.skip(isMobile, "keyboard focus is a desktop interaction");
    await open(page);
    await plates(page).nth(0).focus();
    await page.keyboard.press("Tab");
    await expect(plates(page).nth(1)).toBeFocused();
    await settledOn(page, 1);
    await page.keyboard.press("Tab");
    await expect(plates(page).nth(2)).toBeFocused();
    await settledOn(page, 2);
  });

  test("index: opens, makes the page inert, closes on Escape and returns focus", async ({ page }) => {
    await open(page);
    await expect(trigger(page)).toHaveAttribute("aria-expanded", "false");
    await trigger(page).click();
    const dialog = page.getByRole("dialog", { name: "Site index" });
    await expect(dialog).toBeVisible();
    await expect(trigger(page)).toHaveAttribute("aria-expanded", "true");
    await expect(dialog.getByRole("link", { name: /Home/ })).toBeFocused();
    for (const name of ["Home", "Trackside", "Research Lab"]) {
      await expect(dialog.getByRole("link", { name: new RegExp(name) }).first()).toBeVisible();
    }
    await expect(dialog.getByRole("link", { name: /Research Lab/ }).first()).toHaveAttribute(
      "aria-current",
      "page",
    );
    // The gallery behind is inert while the sheet is open.
    expect(await plates(page).first().evaluate((el) => Boolean(el.closest("[inert]")))).toBe(true);
    await page.keyboard.press("Escape");
    await expect(dialog).toBeHidden();
    await expect(trigger(page)).toBeFocused();
    expect(await plates(page).first().evaluate((el) => Boolean(el.closest("[inert]")))).toBe(false);
  });

  test("index: a chapter link centres and focuses that plate", async ({ page }) => {
    await open(page);
    await trigger(page).click();
    await page
      .getByRole("dialog", { name: "Site index" })
      .getByRole("link", { name: /^M07/ })
      .click();
    await settledOn(page, 6);
    await expect(plates(page).nth(6)).toBeFocused();
  });

  test("the entrance plays once per session", async ({ page }) => {
    await page.goto(URL);
    await page.waitForFunction(() => Boolean(window.__apexGallery02));
    expect(await page.evaluate(() => document.documentElement.dataset.g2Intro)).toMatch(
      /play|done/,
    );
    await expect
      .poll(() => page.evaluate(() => window.__apexGallery02!.intro), { timeout: 6000 })
      .toBe(0);
    await page.reload();
    await page.waitForFunction(() => Boolean(window.__apexGallery02));
    expect(await page.evaluate(() => document.documentElement.dataset.g2Intro)).toBe("off");
    expect(await page.evaluate(() => window.__apexGallery02!.intro)).toBe(0);
  });

  test.describe("reduced motion", () => {
    test.use({ reducedMotion: "reduce" });

    test("no entrance, and plates change place without travelling", async ({ page }) => {
      await page.goto(URL);
      await page.waitForFunction(() => Boolean(window.__apexGallery02));
      expect(await page.evaluate(() => document.documentElement.dataset.g2Intro)).toBe("off");
      expect(await page.evaluate(() => window.__apexGallery02!.intro)).toBe(0);
      await page.evaluate(() => window.__apexGallery02!.goTo(3));
      // The next frames already show chapter 4: no intermediate positions.
      const seen = await page.evaluate(
        () =>
          new Promise<number[]>((resolve) => {
            const out: number[] = [];
            const f = () => {
              out.push(window.__apexGallery02!.p);
              if (out.length < 8) requestAnimationFrame(f);
              else resolve(out);
            };
            requestAnimationFrame(f);
          }),
      );
      expect(seen.slice(1).every((v) => v === 3)).toBe(true);
    });
  });

  test("resizing keeps the chapter in view", async ({ page, isMobile }) => {
    test.skip(isMobile, "window resizing is a desktop case");
    await open(page);
    await page.evaluate(() => window.__apexGallery02!.goTo(4));
    await settledOn(page, 4);
    for (const size of [
      { width: 844, height: 390 },
      { width: 834, height: 1194 },
      { width: 1440, height: 900 },
    ]) {
      await page.setViewportSize(size);
      await settledOn(page, 4);
    }
  });

  test("homepage destination opens it; Back and Forward move between them", async ({ page }) => {
    await page.addInitScript(() => sessionStorage.setItem("apex-research-intro", "1"));
    await page.goto("/");
    await page
      .getByRole("navigation", { name: "Destinations" })
      .getByRole("link", { name: "Research Lab", exact: true })
      .click();
    // Server latency under the full parallel suite: see home.spec.ts.
    // The gallery may record the chapter in view (#m01) once the page has scrolled.
    await expect(page).toHaveURL(/\/research(#m01)?$/, { timeout: 15_000 });
    await page.waitForFunction(() => Boolean(window.__apexGallery02));
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(HEADING);
    await expect(plates(page)).toHaveCount(9);
    await page.goBack();
    await expect(page).toHaveURL(/\/$/);
    expect(await page.evaluate(() => document.documentElement.hasAttribute("data-research-lab"))).toBe(false);
    await page.goForward();
    await expect(page).toHaveURL(/\/research(#m01)?$/);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(HEADING);
    await expect(plates(page)).toHaveCount(9);
  });

  test("production page: no prototype note, every plate links its chapter, M08A from M08", async ({
    page,
  }) => {
    await open(page);
    await expect(page.getByText(/lab only|prototype/i)).toHaveCount(0);
    const slugs = CODES.map((c) => c.toLowerCase());
    for (const [i, slug] of slugs.entries()) {
      await expect(plates(page).nth(i)).toHaveAttribute("href", `/research/${slug}`);
    }
    await expect(page.locator("a[href='/research/m10']")).toHaveCount(0);
    // M08A is reached from M08: its caption, and the index sheet.
    await page.evaluate(() => window.__apexGallery02!.goTo(7));
    await settledOn(page, 7);
    const m08a = page.locator("[class*='captionMore'] a[href='/research/m08a']");
    await expect(m08a).toBeVisible();
    await m08a.click();
    await expect(page).toHaveURL(/\/research\/m08a$/);
    await expect(page.getByRole("heading", { level: 1 })).toContainText("the evidence it depends on");
  });

  test("Back from a chapter returns to the plate it was opened from; Forward reopens it", async ({
    page,
  }) => {
    await open(page);
    await page.keyboard.press("ArrowRight");
    await page.keyboard.press("ArrowRight");
    await settledOn(page, 2);
    await expect(page).toHaveURL(/\/research#m03$/);
    const c = await visiblePoint(page, 2);
    await page.mouse.click(c.x, c.y);
    await expect(page).toHaveURL(/\/research\/m03$/);
    await page.goBack();
    await expect(page).toHaveURL(/\/research#m03$/);
    await page.waitForFunction(() => Boolean(window.__apexGallery02));
    await settledOn(page, 2);
    await expect(page.locator("[data-counter]")).toHaveText(/03\s*\/\s*09/);
    await page.goForward();
    await expect(page).toHaveURL(/\/research\/m03$/);
  });

  test("one wheel notch travels to the next chapter", async ({ page, isMobile }) => {
    test.skip(isMobile, "the wheel is a desktop input; touch is covered by the swipe evidence");
    await open(page);
    await page.mouse.move(720, 450);
    await page.mouse.wheel(0, 120);
    // The plates travel through intermediate positions (scroll-linked motion), then settle on 1.
    const seen = await page.evaluate(
      () =>
        new Promise<number[]>((resolve) => {
          const out: number[] = [];
          const f = () => {
            out.push(window.__apexGallery02!.p);
            if (out.length < 40) requestAnimationFrame(f);
            else resolve(out);
          };
          requestAnimationFrame(f);
        }),
    );
    expect(seen.some((v) => v > 0.02 && v < 0.98)).toBe(true);
    await settledOn(page, 1);
  });

  test("the lab prototype is kept for comparison, with its note", async ({ page }, info) => {
    test.skip(process.env.APEX_TEST_SITE_ONLY === "1", "the lab is not built in the site-only run");
    await page.addInitScript(() => sessionStorage.setItem("apex-lab-gallery02-intro", "1"));
    await page.goto(LAB_URL);
    await page.waitForFunction(() => Boolean(window.__apexGallery02));
    await expect(plates(page)).toHaveCount(9);
    // Under the introduction. (Its second copy sat at the foot of the gallery's own index sheet,
    // which the visual refinement replaced with the site-wide header menu.)
    await expect(page.getByText("Prototype 02 · lab only")).toHaveCount(1);
    // Phones hide it with the lede, as they always have (gallery.module.css).
    if (info.project.name === "desktop") await expect(page.getByText("Prototype 02 · lab only")).toBeVisible();
  });
});
