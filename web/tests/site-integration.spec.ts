/**
 * Whole-site integration: the Research Lab as one part of the APEX site.
 *
 * Per-chapter behaviour (instruments, values, return link, next handover) is
 * covered by research-chapters.spec.ts, research-m01.spec.ts and
 * research-m02.spec.ts; the gallery by research-lab.spec.ts; the homepage by
 * home.spec.ts. This file adds what only a whole journey shows: the homepage
 * entry, all nine chapters walked in one session through their own closing
 * links, the way back out through browser history, and the two routes that stay
 * on the generic template (M08A, M10) saying what they are.
 */

import { expect, test } from "@playwright/test";
import { EXHIBITS } from "../components/research-lab/content";

const SLUGS = EXHIBITS.map((e) => e.slug);
const heading = (slug: string) =>
  `${slug.toUpperCase()} ${EXHIBITS.find((e) => e.slug === slug)!.title}`;

test.describe("site integration", () => {
  test("the nine plates are the nine chapters, M01 to M09", () => {
    expect(SLUGS).toEqual(["m01", "m02", "m03", "m04", "m05", "m06", "m07", "m08", "m09"]);
  });

  test("homepage to the Research Lab to M01 to M09 in one session, then out through history", async ({
    page,
  }) => {
    test.setTimeout(150_000);
    // A returning visitor: the entrances are covered by their own specs.
    await page.addInitScript((keys) => {
      for (const k of keys) sessionStorage.setItem(k, "1");
    }, [...SLUGS.map((s) => `apex-lab-${s}-intro`), "apex-research-intro"]);

    await page.goto("/");
    await page
      .getByRole("navigation", { name: "Destinations" })
      .getByRole("link", { name: "Research Lab", exact: true })
      .click();
    // Server latency under the full parallel suite: see home.spec.ts.
    await expect(page).toHaveURL(/\/research(#m01)?$/, { timeout: 15_000 });
    await page.waitForFunction(() => Boolean(window.__apexGallery02));
    await expect(page.locator("[data-slug]")).toHaveCount(9);

    // The first plate opens the first chapter.
    await page.locator("[data-slug='m01']").click();
    await expect(page).toHaveURL(/\/research\/m01$/, { timeout: 15_000 });
    await expect(page.getByRole("heading", { level: 1 })).toHaveAccessibleName(heading("m01"));
    await expect(page.locator("html")).toHaveAttribute("data-m01-chapter", "");

    // Each chapter's closing link opens the next, and re-themes the page for it.
    for (let i = 0; i < SLUGS.length - 1; i++) {
      const [from, to] = [SLUGS[i], SLUGS[i + 1]];
      await page.locator("#next a").first().click();
      await expect(page, `${from} to ${to}`).toHaveURL(new RegExp(`/research/${to}$`), { timeout: 15_000 });
      await expect(page.getByRole("heading", { level: 1 })).toHaveAccessibleName(heading(to));
      await expect(page.locator("html")).toHaveAttribute(`data-${to}-chapter`, "");
      await expect(page.locator("html")).not.toHaveAttribute(`data-${from}-chapter`, "");
    }

    // The last chapter returns to the Research Lab, not to a tenth chapter.
    await page.locator("#next a").first().click();
    await expect(page).toHaveURL(/\/research(#m01)?$/, { timeout: 15_000 });
    await page.waitForFunction(() => Boolean(window.__apexGallery02));
    await expect(page.locator("[data-slug]")).toHaveCount(9);
    await expect(page.locator("html")).not.toHaveAttribute("data-m09-chapter", "");

    // Back out through history: M09, then M08, each themed for itself.
    await page.goBack();
    await expect(page).toHaveURL(/\/research\/m09$/);
    await expect(page.getByRole("heading", { level: 1 })).toHaveAccessibleName(heading("m09"));
    await expect(page.locator("html")).toHaveAttribute("data-m09-chapter", "");
    await page.goBack();
    await expect(page).toHaveURL(/\/research\/m08$/);
    await expect(page.getByRole("heading", { level: 1 })).toHaveAccessibleName(heading("m08"));
    await expect(page.locator("html")).toHaveAttribute("data-m08-chapter", "");
    await expect(page.locator("html")).not.toHaveAttribute("data-m09-chapter", "");
  });

  test("global navigation: the site index reaches Trackside and Home, and returns to the Lab", async ({
    page,
  }) => {
    await page.addInitScript(() => sessionStorage.setItem("apex-research-intro", "1"));
    const indexSheet = () => page.getByRole("dialog", { name: "Site index" });
    const openIndex = async (onGallery = true) => {
      if (onGallery) await page.waitForFunction(() => Boolean(window.__apexGallery02));
      await page.locator("button[class*='menuTrigger']").click();
      await expect(indexSheet()).toBeVisible();
    };

    await page.goto("/research");
    await openIndex();
    await indexSheet().getByRole("link", { name: /Trackside/ }).click();
    await expect(page).toHaveURL(/\/trackside$/, { timeout: 15_000 });

    // Trackside carries the same permanent header and index; its Research Lab link returns to the gallery.
    await openIndex(false);
    await indexSheet().getByRole("navigation", { name: "Site" }).getByRole("link", { name: /Research Lab/ }).click();
    await expect(page).toHaveURL(/\/research(#m01)?$/, { timeout: 15_000 });

    await openIndex();
    await indexSheet().getByRole("link", { name: /Home/ }).click();
    await expect(page).toHaveURL(/\/$/, { timeout: 15_000 });
    await expect(page.getByRole("navigation", { name: "Destinations" })).toBeAttached();
  });

  test("the homepage Research Lab object lists all nine chapters", async ({ page }) => {
    await page.goto("/");
    // Since the visual refinement the destination carries no status line: its sheets show the
    // nine chapters by code and title, and nothing implies a chapter in preparation.
    const card = page.locator("a[data-panel]", { hasText: "Research Lab" });
    for (let i = 1; i <= 9; i++) await expect(card).toContainText(`M0${i}`);
    await expect(card).toContainText("First telemetry comparison");
    await expect(card).toContainText("Advanced corner analysis");
    await expect(card).not.toContainText("M01 is open");
  });

  test("M08A is read inside M08, and M10 says it is the website; neither claims a chapter in preparation", async ({
    page,
  }) => {
    await page.addInitScript(() => sessionStorage.setItem("apex-lab-m08-intro", "1"));
    await page.goto("/research/m08a");
    await expect(page.getByRole("heading", { level: 1 })).toContainText("Qualifying every claim");
    await expect(page.locator("body")).not.toContainText(/in preparation/i);
    const toM08 = page.getByRole("link", { name: "M08 chapter" });
    await expect(toM08).toHaveAttribute("href", "/research/m08");
    await toM08.click();
    await expect(page).toHaveURL(/\/research\/m08$/, { timeout: 15_000 });
    await expect(page.getByRole("heading", { level: 1 })).toHaveAccessibleName(heading("m08"));

    await page.goto("/research/m10");
    await expect(page.locator("body")).toContainText("This is the website you are using.");
    await expect(page.locator("body")).not.toContainText(/in preparation/i);
    await expect(page.locator("body")).not.toContainText("—");
  });
});
