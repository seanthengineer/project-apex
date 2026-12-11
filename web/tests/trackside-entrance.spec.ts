import { expect, test } from "@playwright/test";
import type { Page } from "@playwright/test";
import { mockTrackside } from "./trackside-helpers";

const ENTRANCE_STARTED = "test:trackside-entrance-started";

async function observeEntrance(page: Page, goBack = false) {
  await page.addInitScript(({ key, goBack }) => {
    const observer = new MutationObserver(() => {
      const overlay = document.querySelector<HTMLElement>('[data-testid="trackside-entrance"]');
      if (!overlay || getComputedStyle(overlay).visibility !== "visible") return;
      observer.disconnect();
      sessionStorage.setItem(key, "yes");
      if (goBack) history.back();
    });
    observer.observe(document, {
      subtree: true, childList: true, attributes: true, attributeFilter: ["style"],
    });
  }, { key: ENTRANCE_STARTED, goBack });
}

test("the landing hand-off plays once and settles", async ({ page }) => {
  await mockTrackside(page);
  await observeEntrance(page);
  await page.goto("/");
  await page.getByRole("navigation", { name: "Destinations" }).getByRole("link", { name: "Trackside", exact: true }).click();
  const overlay = page.getByTestId("trackside-entrance");
  await expect.poll(() => page.evaluate((key) => sessionStorage.getItem(key), ENTRANCE_STARTED)).toBe("yes");
  await expect(overlay).toBeHidden({ timeout: 2000 });
  await expect(page.getByRole("heading", { name: "Trackside", exact: true })).toBeVisible();
  expect(await page.evaluate(() => sessionStorage.getItem("apex:trackside-entrance"))).toBeNull();
});

test("direct and stale arrivals leave the physical overlay hidden", async ({ page }) => {
  await mockTrackside(page);
  await page.addInitScript(() => {
    sessionStorage.setItem("apex:trackside-entrance", JSON.stringify({
      t: Date.now() - 6000, rect: { x: 10, y: 10, width: 200, height: 200 },
    }));
  });
  await page.goto("/trackside");
  await expect(page.getByTestId("trackside-entrance")).toBeHidden();
  await expect(page.getByTestId("telemetry-chart")).toBeVisible();
});

test("reduced motion consumes a fresh hand-off without showing the overlay", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await mockTrackside(page);
  await page.addInitScript(() => {
    sessionStorage.setItem("apex:trackside-entrance", JSON.stringify({
      t: Date.now(), rect: { x: 10, y: 10, width: 200, height: 200 },
    }));
  });
  await page.goto("/trackside");
  await expect(page.getByTestId("telemetry-chart")).toBeVisible();
  await expect(page.getByTestId("trackside-entrance")).toBeHidden();
  expect(await page.evaluate(() => sessionStorage.getItem("apex:trackside-entrance"))).toBeNull();
});

test("leaving a running entrance hides its overlay and clears motion", async ({ page }) => {
  await mockTrackside(page);
  await observeEntrance(page, true);
  await page.goto("/");
  await page.getByRole("navigation", { name: "Destinations" }).getByRole("link", { name: "Trackside", exact: true }).click();
  await expect.poll(() => page.evaluate((key) => sessionStorage.getItem(key), ENTRANCE_STARTED)).toBe("yes");
  await expect(page).toHaveURL(/\/$/);
  const overlay = page.getByTestId("trackside-entrance");
  await expect(overlay).toBeHidden();
  // Next may keep the previous route mounted as a hidden Activity during Back.
  await expect.poll(() => overlay.evaluateAll((elements) => elements.every((element) =>
    (element as HTMLElement).style.transform === "",
  ))).toBe(true);
});
