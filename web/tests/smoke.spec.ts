import { expect, test } from "@playwright/test";
import { CHAPTERS } from "../lib/milestones";

const ROUTES = [
  { path: "/", h1: "APEX" },
  { path: "/trackside", h1: "Trackside" },
  { path: "/research", h1: "Research Lab" },
  ...CHAPTERS.map((c) => ({ path: `/research/${c.slug}`, h1: c.title })),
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
  test("two equal destination panels wait one scroll below the car", async ({ page }) => {
    await page.goto("/");
    const nav = page.getByRole("navigation", { name: "Destinations" });
    const trackside = nav.getByRole("link", { name: "Trackside", exact: true });
    const research = nav.getByRole("link", { name: "Research Lab", exact: true });
    await expect(trackside).not.toBeInViewport();
    await trackside.scrollIntoViewIfNeeded();
    await expect(trackside).toBeInViewport();
    await expect(research).toBeVisible();

    const cards = nav.locator("article");
    await expect(cards).toHaveCount(2);
    const [a, b] = await Promise.all([
      cards.nth(0).boundingBox(),
      cards.nth(1).boundingBox(),
    ]);
    expect(Math.abs(a!.width - b!.width)).toBeLessThanOrEqual(1);
  });

  test("destination cards are side by side on desktop", async ({ page }, info) => {
    test.skip(info.project.name !== "desktop", "desktop layout only");
    await page.goto("/");
    const cards = page.getByRole("navigation", { name: "Destinations" }).locator("article");
    const [a, b] = await Promise.all([
      cards.nth(0).boundingBox(),
      cards.nth(1).boundingBox(),
    ]);
    expect(Math.abs(a!.height - b!.height)).toBeLessThanOrEqual(1);
    expect(Math.abs(a!.y - b!.y)).toBeLessThanOrEqual(1);
    // Both panels sit inside the second viewport (the first is the car).
    expect(a!.y).toBeGreaterThanOrEqual(900);
    expect(a!.y + a!.height).toBeLessThanOrEqual(1800);
  });

  test("whole card navigates to its destination", async ({ page }) => {
    await page.goto("/");
    await page
      .getByRole("navigation", { name: "Destinations" })
      .getByRole("link", { name: "Research Lab", exact: true })
      .click();
    await expect(page).toHaveURL(/\/research$/);
  });
});

test.describe("primary navigation", () => {
  test("header links navigate, mark the current page and support back", async ({
    page,
  }) => {
    // The landing page has no navigation bar (Stage 2e); every other page has the header.
    await page.goto("/research");
    const primary = page.getByRole("navigation", { name: "Primary" });

    await primary.getByRole("link", { name: "Trackside" }).click();
    await expect(page).toHaveURL(/\/trackside$/);
    await expect(primary.getByRole("link", { name: "Trackside" })).toHaveAttribute(
      "aria-current",
      "page",
    );

    await primary.getByRole("link", { name: "Research Lab" }).click();
    await expect(page).toHaveURL(/\/research$/);
    await expect(
      primary.getByRole("link", { name: "Research Lab" }),
    ).toHaveAttribute("aria-current", "page");

    await page.goBack();
    await expect(page).toHaveURL(/\/trackside$/);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("Trackside");

    await page.getByRole("link", { name: "APEX home" }).click();
    await expect(page).toHaveURL(/\/$/);
    await expect(page.getByRole("navigation", { name: "Primary" })).toHaveCount(0);
  });

  test("keyboard: skip link first, then header links in order", async ({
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
    await page.keyboard.press("Tab");
    await expect(
      page.getByRole("navigation", { name: "Primary" }).getByRole("link", { name: "Trackside" }),
    ).toBeFocused();
    await page.keyboard.press("Tab");
    const research = page
      .getByRole("navigation", { name: "Primary" })
      .getByRole("link", { name: "Research Lab" });
    await expect(research).toBeFocused();
    await page.keyboard.press("Enter");
    await expect(page).toHaveURL(/\/research$/);
  });
});

test.describe("research chapters", () => {
  test("index links every chapter, with M08A nested under M08", async ({ page }) => {
    await page.goto("/research");
    const nav = page.getByRole("navigation", { name: "Research chapters" });
    for (const c of CHAPTERS) {
      await expect(nav.getByRole("link", { name: c.title, exact: true })).toHaveAttribute(
        "href",
        `/research/${c.slug}`,
      );
    }
    const m08Item = nav.locator("ol > li").filter({ hasText: "M08A" });
    await expect(m08Item).toHaveCount(1);
    await expect(m08Item.getByRole("list", { name: "Supplements to M08" })).toBeVisible();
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
    await pager.getByRole("link", { name: /Previous/ }).click();
    await expect(page).toHaveURL(/\/research\/m08a$/);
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
    await expect(page.getByText("Nothing on this page is sample data.")).toBeVisible();
    for (const label of ["Season", "Grand Prix", "Session", "Battle"]) {
      await expect(page.getByLabel(label)).toBeDisabled();
    }
  });
});
