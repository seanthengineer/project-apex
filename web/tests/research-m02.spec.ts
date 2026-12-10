import { readFileSync } from "node:fs";
import path from "node:path";
import { expect, test, type Page } from "@playwright/test";

/**
 * The M02 research chapter at /research/m02. Checks the journey (Research
 * Lab, M02, Back and Forward, onward to M03), the recorded values it prints,
 * that no corner-time allocation and no development note appears, that every
 * figure carries its status, both instruments' contracts against the
 * committed data, the published figures, the entrance and reduced motion,
 * and layout at phone width.
 */

const URL = "/research/m02";
const RECORD = "https://github.com/seanthengineer/project-apex/blob/main/research/m02/README.md";
const QUESTION =
  "How much registration error remains when telemetry traces are placed on a shared circuit reference, and when does that error prevent a valid corner-time estimate?";
const ROOT = path.join(__dirname, "..", "..");

type Lap = { driver: string; car: { distance: number[]; speed: number[] } };
const extract = JSON.parse(
  readFileSync(path.join(__dirname, "..", "components", "m01", "data", "m01-laps.json"), "utf-8"),
) as { laps: Lap[] };
const sampleDistances = new Set(extract.laps.flatMap((l) => l.car.distance.map((d) => Math.round(d * 10) / 10)));

/** The committed held-out table: error, ms, by "drv|lap|LINE|method". */
const heldOut = new Map<string, number>();
{
  const [head, ...rows] = readFileSync(path.join(ROOT, "docs", "research", "m02b", "results", "suzuka_heldout_all_methods.csv"), "utf-8")
    .replace(/\r\n/g, "\n")
    .trim()
    .split("\n");
  const cols = head.split(",");
  for (const line of rows) {
    const r = Object.fromEntries(line.split(",").map((v, i) => [cols[i], v]));
    heldOut.set(`${r.drv}|${r.lap}|${r.line.toUpperCase()}|${r.method}`, Number(r.err_ms));
  }
}
const signed1 = (v: number) => {
  const s = Math.abs(v).toLocaleString("en-GB", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  return Number(s) === 0 ? s : `${v < 0 ? "−" : "+"}${s}`;
};

const text = async (page: Page, sel = "[data-m02-root]") => (await page.locator(sel).innerText()).replace(/ /g, " ");

async function openSettled(page: Page) {
  await page.addInitScript(() => sessionStorage.setItem("apex-lab-m02-intro", "1"));
  await page.goto(URL);
  await expect(page.locator("html")).toHaveAttribute("data-m02-intro", "off");
}

test.describe("M02 research chapter", () => {
  test("one URL: Research Lab to M02, then Back and Forward", async ({ page }) => {
    await page.addInitScript(() => {
      sessionStorage.setItem("apex-research-intro", "1");
      sessionStorage.setItem("apex-lab-m02-intro", "1");
    });
    // The hash centres the M02 plate; selecting the centred plate opens the chapter.
    await page.goto("/research#m02");
    await page.waitForFunction(() => Boolean(window.__apexGallery02));
    await expect(page.locator("[data-counter]")).toHaveText(/02\s*\/\s*09/);
    await page.locator("[data-slug='m02']").click();
    await expect(page).toHaveURL(/\/research\/m02$/);
    await expect(page.getByRole("heading", { level: 1 })).toHaveAccessibleName("M02 Spatial and timing alignment");
    await expect(page.locator("html")).toHaveAttribute("data-m02-chapter", "");

    await page.goBack();
    await expect(page).toHaveURL(/\/research(#m02)?$/);
    await page.waitForFunction(() => Boolean(window.__apexGallery02));
    await expect(page.locator("html")).not.toHaveAttribute("data-m02-chapter", "");
    await expect(page.locator("[data-slug]")).toHaveCount(9);

    await page.goForward();
    await expect(page).toHaveURL(/\/research\/m02$/);
    await expect(page.locator("html")).toHaveAttribute("data-m02-chapter", "");
  });

  // Changed with the M03 chapter: /research/m03 is no longer the generic page, so leaving M02 for M03 hands
  // the page to the M03 chapter theme. The site-theme return is asserted when a chapter's return link
  // leaves for the Research Lab (research-chapters.spec.ts).
  test("the return link goes to the M02 plate; leaving for M03 hands the page to the M03 chapter", async ({ page }) => {
    await page.addInitScript(() => sessionStorage.setItem("apex-lab-m03-intro", "1"));
    await openSettled(page);
    await expect(page.locator("[data-m02-root] header a").first()).toHaveAttribute("href", "/research#m02");
    const onward = page.getByRole("link", { name: /M03, decisive qualifying battles/ });
    await expect(onward).toHaveAttribute("href", "/research/m03");
    await onward.click();
    await expect(page).toHaveURL(/\/research\/m03$/);
    await expect(page.getByRole("heading", { level: 1 })).toHaveAccessibleName("M03 Decisive qualifying battles");
    await expect(page.locator("html")).not.toHaveAttribute("data-m02-chapter", "");
    await expect(page.locator("html")).toHaveAttribute("data-m03-chapter", "");
    await page.goBack();
    await expect(page.locator("html")).toHaveAttribute("data-m02-chapter", "");
    await expect(page.locator("html")).not.toHaveAttribute("data-m03-chapter", "");
  });

  test("prints the recorded M02 values and the eight scenes in order", async ({ page }) => {
    await openSettled(page);
    await expect(page).toHaveTitle(/M02: Spatial and timing alignment/);
    await expect(page.getByText(QUESTION)).toBeVisible();
    const h2 = await page.getByRole("heading", { level: 2 }).allInnerTexts();
    expect(h2.map((t) => t.replace(/\s+/g, " "))).toEqual([
      "One lap, six rulers",
      "A metre of error, in milliseconds",
      "Seven ways to place a lap",
      "Tested where the answer is official",
      "A ranking that did not transfer",
      "What alignment established, and what it could not",
      "Which laps actually determined pole or progression?",
    ]);
    const body = await text(page);
    for (const v of [
      "of 292 lap rows met the alignment rules: 20 drivers, 10 teams",
      "withheld sector-line crossings, each predicted by 7 methods",
      "Not met",
      "5,781.9 / 5,775.6",
      "5,792.4 / 5,781.6",
      "0.07 to 0.09 m",
      "0.174 s against the official 0.012 s",
      "SD 33.5 [28.6, 38.2]",
      "SD 39.7 [32.9, 45.3]",
      "+6.1 ms [+1.2, +10.1]",
      "+8.0 ms [+3.6, +12.2]",
      "79 of 200",
      "22.6 ms early on average [−30.1, −14.6]",
      "71 % of held-out errors within one predicted SD, 98 % within two",
      "correlate at only 0.18",
      "held-out SD 56.9 ms against E-path 50.2 ms, unresolved",
    ]) {
      expect(body, v).toContain(v);
    }
  });

  test("no corner-time allocation, no development notes, one link to the full record", async ({ page }) => {
    await openSettled(page);
    const body = await text(page, "body");
    for (const banned of [
      /lab concept/i,
      /owner review/i,
      /\bstage \d/i,
      /\.py\b/,
      /\.png\b/,
      /\.csv\b/,
      /local cache/i,
      /README\.md/,
      /development build/i,
      /—/,
      // The slow-section and 60 m step values of the VER-NOR investigation (report 6.6) are not shown.
      /\b(71\.0|106\.3|159|164|231) ms\b/,
    ]) {
      expect(body, String(banned)).not.toMatch(banned);
    }
    const record = page.getByRole("link", { name: "Read the full M02 research" });
    await expect(record).toHaveCount(1);
    await expect(record).toHaveAttribute("href", RECORD);
  });

  test("every figure states what it is", async ({ page }) => {
    await openSettled(page);
    const caption = (id: string) => page.locator(`#${id} figcaption`).first();
    await expect(caption("opening")).toContainText("Calculated from real FastF1 telemetry");
    await expect(caption("rulers")).toContainText("none of these is a measured length");
    await expect(caption("cost")).toContainText("Not a measured error of either lap");
    await expect(caption("methods")).toContainText("SYNTHETIC, not real telemetry");
    await expect(caption("timing")).toContainText("not independent validation");
    await expect(caption("transfer")).toContainText("Development evidence");
  });

  test("error scale: the cursor stops only on measured samples; the error is the reader's input", async ({ page }) => {
    await openSettled(page);
    const slider = page.locator("#cost svg[role='slider']");
    await slider.scrollIntoViewIfNeeded();
    await slider.focus();
    for (let k = 0; k < 6; k++) {
      await page.keyboard.press("ArrowRight");
      const v = Number(await slider.getAttribute("aria-valuenow"));
      expect(sampleDistances.has(Math.round(v * 10) / 10), `stop ${v} m is a sample`).toBe(true);
    }
    const table = page.locator("#cost table");
    // At the default 2.3 m, each lap's error is 2.3 x 3,600 / v at its own sample.
    const row = async (label: string) =>
      (await table.locator("tr", { has: page.locator(`th:text-is("${label}")`) }).locator("td").allInnerTexts()).map((t) =>
        Number(t.replace(/,/g, "")),
      );
    const speeds = await row("Speed, km/h");
    const errs = await row("Error at 2.3 m, ms");
    speeds.forEach((v, i) => expect(errs[i]).toBeCloseTo((2.3 * 3600) / v, 1));

    const range = page.locator("#cost input[type='range']");
    await range.fill("10");
    await expect(page.locator("#cost")).toContainText("A chosen value.");
    const errs10 = await row("Error at 10.0 m, ms");
    speeds.forEach((v, i) => expect(errs10[i]).toBeCloseTo((10 * 3600) / v, 1));
    await page.getByRole("button", { name: /Reset to 2.3/ }).click();
    await expect(page.locator("#cost")).toContainText("Set to 2.3");
  });

  test("held-out crossings: the readout matches the committed table; one crossing is linked across methods", async ({ page }) => {
    await openSettled(page);
    const slider = page.locator("#timing svg[role='slider']");
    const table = page.locator("#timing table");
    const check = async () => {
      const cap = (await table.locator("caption").innerText()).trim();
      const m = cap.match(/^(\w+) lap (\d+), line (S[12])$/i)!;
      expect(m, cap).not.toBeNull();
      const [, drv, lap, line] = m;
      for (const method of ["A", "B", "C", "D", "E-time", "E-dist", "E-path"]) {
        const cell = table.locator("tr", { has: page.locator(`th:text-is("${method}")`) }).locator("td");
        await expect(cell).toHaveText(signed1(heldOut.get(`${drv}|${lap}|${line.toUpperCase()}|${method}`)!));
      }
      return cap;
    };
    await slider.scrollIntoViewIfNeeded();
    expect(await check()).toMatch(/^VER lap 16, line S2$/i);
    // Seven highlighted marks, one per method, for the selected crossing.
    await expect(page.locator("#timing svg[role='slider'] circle[class*='evSel']")).toHaveCount(7);
    await slider.focus();
    await page.keyboard.press("ArrowRight");
    await page.keyboard.press("ArrowRight");
    await check();
    await page.keyboard.press("Home");
    await check();

    // Showing one line keeps the selection on that line and reports that line's mean.
    const s2 = page.getByRole("button", { name: /Sector 2 line/ });
    await s2.click();
    await expect(s2).toHaveAttribute("aria-pressed", "true");
    expect(await check()).toMatch(/line S2$/i);
    await expect(page.locator("#timing svg[role='slider']")).toContainText("mean −23, SD");
  });

  test("three published figures, byte-identical; the time-difference figures are not served", async ({ page, request }) => {
    await openSettled(page);
    const links = page.locator("a[href^='/research/m02/figures/']");
    await expect(links).toHaveCount(3);
    const source: Record<string, string> = {
      "m02a1_openf1_diagnostics.png": path.join(ROOT, "docs", "research", "m02-history", "figures", "m02a1_openf1_diagnostics.png"),
      "m02b_synthetic_study.png": path.join(ROOT, "docs", "research", "m02b", "figures", "m02b_synthetic_study.png"),
      "m02b_suzuka_evidence.png": path.join(ROOT, "docs", "research", "m02b", "figures", "m02b_suzuka_evidence.png"),
    };
    for (const href of await links.evaluateAll((as) => as.map((a) => a.getAttribute("href")!))) {
      const name = href.split("/").pop()!;
      const res = await request.get(href);
      expect(res.status(), href).toBe(200);
      expect(res.headers()["content-type"]).toBe("image/png");
      expect(Buffer.compare(await res.body(), readFileSync(source[name])), `${href} is byte-identical`).toBe(0);
    }
    for (const hidden of ["m02a_alignment_diagnostics.png", "m02b_suzuka_development.png", "secret.txt"]) {
      expect((await request.get(`/research/m02/figures/${hidden}`)).status(), hidden).toBe(404);
    }
  });

  test("entrance plays once per session and any key finishes it", async ({ page }) => {
    await page.goto(URL);
    const overlay = page.locator("[class*='entrance']").first();
    await expect(overlay).toBeVisible();
    await expect(page.locator("html")).toHaveAttribute("data-m02-intro", "running");
    await page.keyboard.press("Shift");
    await expect(page.locator("html")).toHaveAttribute("data-m02-intro", "done");
    await expect(overlay).toBeHidden();
    await page.reload();
    await expect(page.locator("html")).toHaveAttribute("data-m02-intro", "off");
    // M01's entrance state is its own.
    expect(await page.evaluate(() => sessionStorage.getItem("apex-lab-m01-intro"))).toBeNull();
  });

  test("reduced motion: no entrance, no replay control, content complete", async ({ browser }) => {
    const ctx = await browser.newContext({ reducedMotion: "reduce" });
    const page = await ctx.newPage();
    await page.goto(URL);
    await expect(page.locator("html")).toHaveAttribute("data-m02-intro", "off");
    await expect(page.locator("[class*='entrance']").first()).toBeHidden();
    await expect(page.getByRole("button", { name: "Replay entrance" })).toHaveCount(0);
    await page.locator("#transfer").scrollIntoViewIfNeeded();
    await expect(page.locator("#transfer h2")).toHaveCSS("opacity", "1");
    await ctx.close();
  });

  test("phone width: no horizontal overflow, phone drawings shown", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await openSettled(page);
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(overflow).toBeLessThanOrEqual(0);
    await expect(page.locator("svg[class*='narrow']")).toHaveCount(3);
    for (const svg of await page.locator("svg[class*='narrow']").all()) await expect(svg).toBeVisible();
    for (const svg of await page.locator("svg[class*='wide']").all()) await expect(svg).toBeHidden();
  });
});
