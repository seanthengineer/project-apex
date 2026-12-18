import { expect, test } from "@playwright/test";
import { CHAPTERS } from "../lib/milestones";
import { EXHIBITS } from "../components/research-lab/content";

const FULL_CHAPTERS = new Set(["m01", "m02", "m03", "m04", "m05", "m06", "m07", "m08", "m09"]);

const ROUTES = [
  { path: "/", h1: "APEX" },
  { path: "/trackside", h1: "Trackside" },
  // The Research Lab gallery (Stage 3B): its heading is the approved introduction.
  { path: "/research", h1: "Nine chapters exploring the science of Formula 1 qualifying performance." },
  // Full chapters (M01 to M09, added one by one) carry their codes in the heading, with the
  // title of the gallery plate the visitor opened (components/research-lab/content.ts). For
  // M01 to M05 it equals the milestone register's title; from M06 the gallery's is shorter.
  ...CHAPTERS.map((c) => ({
    path: `/research/${c.slug}`,
    h1: FULL_CHAPTERS.has(c.slug)
      ? `${c.slug.toUpperCase()} ${EXHIBITS.find((e) => e.slug === c.slug)!.title}`
      : c.title,
  })),
];

test.describe("routes", () => {
  for (const route of ROUTES) {
    test(`direct navigation renders ${route.path}`, async ({ page }) => {
      const response = await page.goto(route.path);
      expect(response?.status()).toBe(200);
      await expect(page.getByRole("heading", { level: 1 })).toHaveAccessibleName(
        route.h1,
      );
    });
  }

  test("the retired M10 website page is gone", async ({ page }) => {
    const response = await page.goto("/research/m10");
    expect(response?.status()).toBe(404);
    await expect(page.getByRole("heading", { level: 1, name: "Nothing at this address" })).toBeVisible();
    expect(CHAPTERS.some((c) => c.slug === "m10")).toBe(false);
  });

  test("not-found addresses under /research hydrate cleanly, without research chrome", async ({ page }) => {
    const errors: string[] = [];
    page.on("pageerror", (error) => errors.push(String(error)));
    page.on("console", (message) => {
      if (message.type() === "error" && !message.text().startsWith("Failed to load resource")) errors.push(message.text());
    });
    for (const path of ["/research/m10", "/research/m01/nope"]) {
      const response = await page.goto(path);
      expect(response?.status()).toBe(404);
      await expect(page.getByRole("heading", { level: 1, name: "Nothing at this address" })).toBeVisible();
      await page.waitForLoadState("networkidle");
      await expect(page.locator("body > header")).not.toHaveAttribute("data-research");
    }
    expect(errors).toEqual([]);
  });

  test("unknown chapter shows the not-found page", async ({ page }) => {
    await page.goto("/research/m99");
    await expect(
      page.getByRole("heading", { level: 1, name: "Nothing at this address" }),
    ).toBeVisible();
  });

  test("non-canonical chapter case redirects before rendering", async ({
    request,
  }) => {
    // Rendering /research/M04 would write a fallback cache entry that, on a
    // case-insensitive file system, overwrites the prerendered m04 page.
    const response = await request.get("/research/M08A", { maxRedirects: 0 });
    expect(response.status()).toBe(308);
    expect(response.headers()["location"]).toMatch(/\/research\/m08a$/);
  });

  test("unknown path returns 404", async ({ page }) => {
    const response = await page.goto("/does-not-exist");
    expect(response?.status()).toBe(404);
  });
});

test.describe("landing", () => {
  // Since Stage 2e the first screen is the car alone; the destinations wait one scroll below it.
  test("two equal destination objects wait one scroll below the car", async ({ page }) => {
    await page.goto("/");
    const nav = page.getByRole("navigation", { name: "Destinations" });
    const trackside = nav.getByRole("link", { name: "Trackside", exact: true });
    const research = nav.getByRole("link", { name: "Research Lab", exact: true });
    await expect(trackside).not.toBeInViewport();
    await trackside.scrollIntoViewIfNeeded();
    await expect(trackside).toBeInViewport();
    await expect(research).toBeVisible();

    // Since the visual refinement each destination is one link named by its label alone.
    const cards = nav.getByRole("link");
    await expect(cards).toHaveCount(2);
    await expect(cards.nth(0)).toHaveAccessibleName("Trackside");
    await expect(cards.nth(1)).toHaveAccessibleName("Research Lab");
    // The Research Lab object's sheets list the gallery's nine chapters (Stage 3C correction).
    await expect(research).toContainText("Nine chapters");
    for (const code of ["M01", "M05", "M09"]) await expect(research).toContainText(code);
    await expect(research).not.toContainText("M10");
    const [a, b] = await Promise.all([
      cards.nth(0).boundingBox(),
      cards.nth(1).boundingBox(),
    ]);
    expect(Math.abs(a!.width - b!.width)).toBeLessThanOrEqual(1);
  });

  test("destination objects are side by side on desktop", async ({ page }, info) => {
    test.skip(info.project.name !== "desktop", "desktop layout only");
    await page.goto("/");
    const cards = page.getByRole("navigation", { name: "Destinations" }).getByRole("link");
    const [a, b] = await Promise.all([
      cards.nth(0).boundingBox(),
      cards.nth(1).boundingBox(),
    ]);
    expect(Math.abs(a!.height - b!.height)).toBeLessThanOrEqual(1);
    expect(Math.abs(a!.y - b!.y)).toBeLessThanOrEqual(1);
    // Both destinations sit inside the second viewport (the first is the car).
    expect(a!.y).toBeGreaterThanOrEqual(900);
    expect(a!.y + a!.height).toBeLessThanOrEqual(1800);
  });

  test("the whole object navigates to its destination", async ({ page }) => {
    await page.goto("/");
    await page
      .getByRole("navigation", { name: "Destinations" })
      .getByRole("link", { name: "Research Lab", exact: true })
      .click();
    await expect(page).toHaveURL(/\/research$/);
  });
});

test.describe("primary navigation", () => {
  test("header menu links navigate, mark the current page and support back", async ({
    page,
  }) => {
    // Since the visual refinement (10 Dec 2026) every route carries the permanent header; its
    // site links live in the menu sheet (the adopted Research Lab index). The remaining generic
    // chapter route, M08A, starts the walk.
    await page.goto("/research/m08a");
    const menu = page.getByRole("button", { name: "Menu" });
    const site = page.getByRole("dialog", { name: "Site index" }).getByRole("navigation", { name: "Site" });
    await menu.click();
    await expect(site.getByRole("link", { name: /Research Lab/ })).toHaveAttribute(
      "aria-current",
      "location",
    );

    await site.getByRole("link", { name: /Trackside/ }).click();
    await expect(page).toHaveURL(/\/trackside$/);
    await menu.click();
    await expect(site.getByRole("link", { name: /Trackside/ })).toHaveAttribute(
      "aria-current",
      "page",
    );

    await site.getByRole("link", { name: /Research Lab/ }).click();
    await expect(page).toHaveURL(/\/research$/);
    await expect(page.locator("[data-immersive]")).toBeVisible();

    await page.goBack();
    await expect(page).toHaveURL(/\/trackside$/);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("Trackside");
    // Next keeps the gallery in the DOM, hidden, after Back: its paper must not stay.
    await expect(page.getByRole("banner")).toBeVisible();
    await expect(page.getByRole("dialog", { name: "Site index" })).toBeHidden();
    for (const paper of ["rgb(237, 235, 229)", "rgb(245, 241, 235)"]) {
      expect(await page.evaluate(() => getComputedStyle(document.body).backgroundColor)).not.toBe(paper);
    }

    await page.getByRole("link", { name: "APEX home" }).click();
    await expect(page).toHaveURL(/\/$/);
    await expect(page.getByRole("navigation", { name: "Primary" })).toHaveCount(0);
  });

  test("keyboard: skip link first, then the header's controls in order", async ({
    page,
  }, info) => {
    test.skip(info.project.name !== "desktop", "keyboard path checked on desktop");
    await page.goto("/");
    await page.keyboard.press("Tab");
    const skip = page.getByRole("link", { name: "Skip to content" });
    await expect(skip).toBeFocused();
    await page.keyboard.press("Enter");
    await expect(page.locator("#main")).toBeFocused();

    await page.goto("/trackside");
    await page.keyboard.press("Tab"); // skip link
    await page.keyboard.press("Tab");
    await expect(page.getByRole("link", { name: "APEX home" })).toBeFocused();
    // Desktop Trackside header renders its primary nav links before the right-hand rod.
    const primary = page.getByRole("banner").getByRole("navigation", { name: "Primary" });
    await page.keyboard.press("Tab");
    await expect(primary.getByRole("link", { name: "Home" })).toBeFocused();
    await page.keyboard.press("Tab");
    await expect(primary.getByRole("link", { name: "Research Lab" })).toBeFocused();
    await page.keyboard.press("Tab");
    await expect(primary.getByRole("link", { name: "Trackside" })).toBeFocused();
    // Then, along the right-hand rod: GitHub, LinkedIn, menu.
    await page.keyboard.press("Tab");
    const github = page.getByRole("link", { name: /Project APEX on GitHub/ });
    await expect(github).toBeFocused();
    await expect(github).toHaveAttribute("href", "https://github.com/seanthengineer/project-apex");
    await page.keyboard.press("Tab");
    const linkedIn = page.getByRole("banner").getByRole("link", { name: /LinkedIn/ });
    await expect(linkedIn).toBeFocused();
    await expect(linkedIn).toHaveAttribute("href", "https://www.linkedin.com/in/seanthengineer");
    await page.keyboard.press("Tab");
    await expect(page.getByRole("button", { name: "Menu" })).toBeFocused();
    await page.keyboard.press("Enter");
    // The sheet opens with Home focused; Tab moves on through the site links.
    const site = page.getByRole("dialog", { name: "Site index" }).getByRole("navigation", { name: "Site" });
    await expect(site.getByRole("link", { name: /Home/ })).toBeFocused();
    await page.keyboard.press("Tab");
    await expect(site.getByRole("link", { name: /Trackside/ })).toBeFocused();
    await page.keyboard.press("Tab");
    const research = site.getByRole("link", { name: /Research Lab/ });
    await expect(research).toBeFocused();
    await page.keyboard.press("Enter");
    await expect(page).toHaveURL(/\/research$/);
  });
});

test.describe("research chapters", () => {
  test("the Research Lab links M01 to M09, with M08A reached from M08 and no M10 plate", async ({
    page,
  }) => {
    // Detailed gallery behaviour is in research-lab.spec.ts.
    await page.goto("/research");
    const plates = page.locator("[data-slug]");
    const gallery = CHAPTERS.filter((c) => c.slug !== "m08a");
    await expect(plates).toHaveCount(gallery.length);
    for (const [i, c] of gallery.entries()) {
      await expect(plates.nth(i)).toHaveAttribute("href", `/research/${c.slug}`);
    }
    await expect(page.locator("a[href='/research/m08a']")).toHaveCount(2); // M08's caption and the index
    await expect(page.locator("a[href='/research/m10']")).toHaveCount(0);
  });

  test("chapter rail marks the current chapter; pager moves between chapters", async ({
    page,
  }) => {
    await page.goto("/research/m08a");
    const rail = page.getByRole("navigation", { name: "All chapters" });
    await expect(rail.locator('a[aria-current="page"]')).toHaveAttribute(
      "href",
      "/research/m08a",
    );

    const pager = page.getByRole("navigation", { name: "Adjacent chapters" });
    await pager.getByRole("link", { name: /Next/ }).click();
    await expect(page).toHaveURL(/\/research\/m09$/);
    // M09 is a full chapter without the generic pager (M10 completion run): return to
    // M08A and take its Previous link instead, so both directions stay covered.
    await page.goBack();
    await expect(page).toHaveURL(/\/research\/m08a$/);
    await pager.getByRole("link", { name: /Previous/ }).click();
    await expect(page).toHaveURL(/\/research\/m08$/);
  });
});

test.describe("integrity and layout", () => {
  for (const route of ["/", "/trackside", "/research", "/research/m05"]) {
    test(`no em dashes and no horizontal overflow on ${route}`, async ({ page }) => {
      await page.goto(route);
      const text = await page.locator("body").innerText();
      expect(text).not.toContain("—");
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth - window.innerWidth,
      );
      expect(overflow).toBeLessThanOrEqual(0);
    });
  }

  test("trackside shows no telemetry values while unconnected", async ({ page }) => {
    await page.goto("/trackside");
    await expect(page.locator("main p").getByText("Trackside data is unavailable here.")).toBeVisible();
    for (const label of ["Season", "Grand Prix", "Session", "Battle"]) {
      await expect(page.getByLabel(label, { exact: true })).toBeDisabled();
    }
  });
});
