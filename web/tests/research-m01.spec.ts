import { readFileSync } from "node:fs";
import path from "node:path";
import { expect, test, type Page } from "@playwright/test";

/**
 * The M01 research chapter at /research/m01. Checks the single-URL journey
 * (homepage, Research Lab, M01, Back and Forward), the recorded values it
 * prints, the absence of development notes, the sample cursor's
 * no-interpolation contract against the extract, the original figures, the
 * entrance and its reduced-motion behaviour, and layout at phone width.
 */

const URL = "/research/m01";
const RECORD = "https://github.com/seanthengineer/project-apex/blob/main/research/m01/README.md";
const QUESTION =
  "Which differences in speed, throttle, brake state and gear selection can I describe from public telemetry, before attempting shared-location timing analysis?";

type Lap = { driver: string; car: { distance: number[]; speed: number[] } };
const extract = JSON.parse(
  readFileSync(path.join(__dirname, "..", "components", "m01", "data", "m01-laps.json"), "utf-8"),
) as { laps: Lap[] };
const sampleDistances = new Set(extract.laps.flatMap((l) => l.car.distance.map((d) => Math.round(d * 10) / 10)));

/** Visit once in this browser context so the entrance is already spent. */
async function openSettled(page: Page) {
  await page.addInitScript(() => sessionStorage.setItem("apex-lab-m01-intro", "1"));
  await page.goto(URL);
  await expect(page.locator("html")).toHaveAttribute("data-m01-intro", "off");
}

test.describe("M01 research chapter", () => {
  test("one URL: homepage to Research Lab to M01, then Back, Forward and home", async ({ page }) => {
    // Returning visitor for the homepage and gallery entrances, which have their own tests.
    await page.addInitScript(() => {
      sessionStorage.setItem("apex-research-intro", "1");
      sessionStorage.setItem("apex-lab-m01-intro", "1");
    });
    await page.goto("/");
    await page
      .getByRole("navigation", { name: "Destinations" })
      .getByRole("link", { name: "Research Lab", exact: true })
      .click();
    await expect(page).toHaveURL(/\/research(#m01)?$/, { timeout: 15_000 });
    await page.waitForFunction(() => Boolean(window.__apexGallery02));
    await expect(page.locator("[data-slug]")).toHaveCount(9);

    await page.locator("[data-slug='m01']").click();
    await expect(page).toHaveURL(/\/research\/m01$/);
    await expect(page.getByRole("heading", { level: 1 })).toHaveAccessibleName("M01 First telemetry comparison");
    await expect(page.getByRole("slider")).toBeVisible();
    await expect(page.locator("html")).toHaveAttribute("data-m01-chapter", "");

    await page.goBack();
    await expect(page).toHaveURL(/\/research(#m01)?$/);
    await page.waitForFunction(() => Boolean(window.__apexGallery02));
    await expect(page.locator("html")).not.toHaveAttribute("data-m01-chapter", "");
    await expect(page.locator("[data-slug]")).toHaveCount(9);

    await page.goForward();
    await expect(page).toHaveURL(/\/research\/m01$/);
    await expect(page.locator("html")).toHaveAttribute("data-m01-chapter", "");
    await expect(page.getByRole("slider")).toBeVisible();

    // The header's logo returns home; neither chapter theme leaks onto the homepage.
    await page.getByRole("link", { name: "APEX home" }).click();
    await expect(page).toHaveURL(/\/$/);
    await expect(page.locator("html")).not.toHaveAttribute("data-m01-chapter", "");
    expect(await page.evaluate(() => document.documentElement.hasAttribute("data-research-lab"))).toBe(false);
    await expect(page.getByRole("heading", { level: 1 })).toHaveAccessibleName("APEX");
  });

  test("prints the recorded M01 values and the seven scenes in order", async ({ page }) => {
    await openSettled(page);
    await expect(page).toHaveTitle(/M01: First telemetry comparison/);
    await expect(page.getByRole("heading", { level: 1 })).toHaveAccessibleName("M01 First telemetry comparison");
    await expect(page.getByText(QUESTION)).toBeVisible();
    const h2 = await page.getByRole("heading", { level: 2 }).allInnerTexts();
    expect(h2.map((t) => t.replace(/\s+/g, " "))).toEqual([
      "A lap is a few hundred measurements",
      "Two laps, two rulers",
      "The telemetry, sample by sample",
      "Two measurements, two resolutions",
      "What the samples show, and what they cannot",
      "How can two independently sampled laps be compared at the same physical locations on the circuit?",
    ]);
    const body = (await page.locator("[data-m01-root]").innerText()).replace(/ /g, " ");
    for (const v of [
      "1:26.983",
      "1:26.995",
      "+0.012 s",
      "323 car samples per lap",
      "329 and 330 position samples",
      "5,781.9 m",
      "5,775.6 m",
      "5,807 m",
      "36 samples (VER) and 34 (NOR)",
      "74 to 325 km/h",
    ]) {
      expect(body, v).toContain(v);
    }
    // The resolution scene never casts doubt on the official result.
    await expect(page.locator("#resolution")).toContainText("The gap is valid at that resolution");
  });

  test("reads as a research publication: no development notes, one link to the full record", async ({ page }) => {
    await openSettled(page);
    const body = await page.locator("body").innerText();
    for (const banned of [
      /lab concept/i,
      /prototype/i,
      /owner review/i,
      /\bstage \d/i,
      /notebooks?\//i,
      /\.py\b/,
      /\.png\b/,
      /assets\/figures/,
      /local cache/i,
      /web\/scripts/,
      /README\.md/,
      /development build/i,
      /—/,
    ]) {
      expect(body, String(banned)).not.toMatch(banned);
    }
    const record = page.getByRole("link", { name: "Read the full M01 research" });
    await expect(record).toHaveCount(1);
    await expect(record).toHaveAttribute("href", RECORD);
    // The M01-to-M02 ending stays intact.
    await expect(page.getByRole("link", { name: /M02, spatial and timing alignment/ })).toHaveAttribute("href", "/research/m02");
  });

  test("reading text is Times New Roman; display type keeps the approved face", async ({ page }) => {
    await openSettled(page);
    const lede = await page.locator("#distance p").first().evaluate((el) => getComputedStyle(el).fontFamily);
    expect(lede).toMatch(/Times New Roman/);
    const title = await page.locator("h1 span").first().evaluate((el) => getComputedStyle(el).fontFamily);
    expect(title).not.toMatch(/Times/);
    const readout = await page.locator("table").evaluate((el) => getComputedStyle(el).fontFamily);
    expect(readout).not.toMatch(/Times/);
  });

  test("the sample cursor only ever stops on measured samples", async ({ page }) => {
    await openSettled(page);
    const slider = page.getByRole("slider");
    await slider.scrollIntoViewIfNeeded();
    await expect(page.locator("table")).toContainText("160 of 323");
    await slider.focus();
    for (let k = 0; k < 6; k++) {
      await page.keyboard.press("ArrowRight");
      const v = Number(await slider.getAttribute("aria-valuenow"));
      expect(sampleDistances.has(Math.round(v * 10) / 10), `stop ${v} m is a sample`).toBe(true);
    }
    await page.keyboard.press("End");
    const end = Number(await slider.getAttribute("aria-valuenow"));
    expect(sampleDistances.has(Math.round(end * 10) / 10)).toBe(true);
    await expect(slider).toHaveAttribute("aria-valuetext", /VER sample \d+: .*NOR sample \d+: /);
  });

  test("range presets switch the shown distance range", async ({ page }) => {
    await openSettled(page);
    const full = page.getByRole("button", { name: /Full lap/ });
    const low = page.getByRole("button", { name: /Lowest-speed section/ });
    await expect(full).toHaveAttribute("aria-pressed", "true");
    await low.click();
    await expect(low).toHaveAttribute("aria-pressed", "true");
    await expect(full).toHaveAttribute("aria-pressed", "false");
    await expect(page.getByRole("slider")).toHaveAttribute("aria-valuemin", "2550");
    await expect(page.getByRole("slider")).toHaveAttribute("aria-valuemax", "3250");
  });

  test("the five original figures are one click away, unchanged", async ({ page, request }) => {
    await openSettled(page);
    const links = page.locator("a[href^='/research/m01/figures/']");
    await expect(links).toHaveCount(5);
    for (const href of await links.evaluateAll((as) => as.map((a) => a.getAttribute("href")!))) {
      const res = await request.get(href);
      expect(res.status(), href).toBe(200);
      expect(res.headers()["content-type"]).toBe("image/png");
      const original = readFileSync(path.join(__dirname, "..", "..", "assets", "figures", href.split("/").pop()!));
      expect(Buffer.compare(await res.body(), original), `${href} is byte-identical`).toBe(0);
    }
    expect((await request.get("/research/m01/figures/secret.txt")).status()).toBe(404);
  });

  test("entrance plays once per session and any key finishes it", async ({ page }) => {
    await page.goto(URL);
    const overlay = page.locator("[class*='entrance']").first();
    await expect(overlay).toBeVisible();
    await expect(page.locator("html")).toHaveAttribute("data-m01-intro", "running");
    await page.keyboard.press("Shift");
    await expect(page.locator("html")).toHaveAttribute("data-m01-intro", "done");
    await expect(overlay).toBeHidden();
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await page.reload();
    await expect(page.locator("html")).toHaveAttribute("data-m01-intro", "off");
    // The replay control was removed (owner's corrections, 10 Dec 2026): a second view in the
    // session opens straight onto the chapter.
    await expect(overlay).toBeHidden();
    await expect(page.getByRole("button", { name: "Replay entrance" })).toHaveCount(0);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  });

  test("reduced motion: no entrance, no replay control, content complete", async ({ browser }) => {
    const ctx = await browser.newContext({ reducedMotion: "reduce" });
    const page = await ctx.newPage();
    await page.goto(URL);
    await expect(page.locator("html")).toHaveAttribute("data-m01-intro", "off");
    await expect(page.locator("[class*='entrance']").first()).toBeHidden();
    await expect(page.getByRole("button", { name: "Replay entrance" })).toHaveCount(0);
    await page.locator("#resolution").scrollIntoViewIfNeeded();
    await expect(page.locator("#resolution h2")).toHaveCSS("opacity", "1");
    await ctx.close();
  });

  test("phone width: no horizontal overflow, phone interval chart shown", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await openSettled(page);
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(overflow).toBeLessThanOrEqual(0);
    await expect(page.locator("svg[class*='resNarrow']")).toBeVisible();
    await expect(page.locator("svg[class*='resWide']")).toBeHidden();
  });

  test("tablet widths: no horizontal overflow", async ({ page }) => {
    for (const width of [768, 820, 900, 1024]) {
      await page.setViewportSize({ width, height: 1180 });
      await openSettled(page);
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      expect(overflow, `overflow at ${width}px`).toBeLessThanOrEqual(0);
    }
  });

  // M02 is now a full chapter on the same paper theme, so leaving for it hands the page to
  // the M02 chapter's own theme attribute instead of the site theme. The site theme's return
  // is checked on Back to the gallery (first test) and when leaving M02 (research-m02.spec.ts).
  test("leaving for M02 hands the page to the M02 chapter; Back re-themes M01", async ({ page }) => {
    await page.addInitScript(() => sessionStorage.setItem("apex-lab-m02-intro", "1"));
    await openSettled(page);
    await page.getByRole("link", { name: /M02, spatial and timing alignment/ }).click();
    await expect(page).toHaveURL(/\/research\/m02$/);
    await expect(page.getByRole("heading", { level: 1 })).toHaveAccessibleName("M02 Spatial and timing alignment");
    await expect(page.locator("html")).not.toHaveAttribute("data-m01-chapter", "");
    await expect(page.locator("html")).toHaveAttribute("data-m02-chapter", "");
    await page.goBack();
    await expect(page).toHaveURL(new RegExp(`${URL}$`));
    await expect(page.locator("html")).toHaveAttribute("data-m01-chapter", "");
    await expect(page.locator("html")).not.toHaveAttribute("data-m02-chapter", "");
  });
});
