import { expect, test } from "@playwright/test";
import { mockTrackside } from "./trackside-helpers";

test("the landing hand-off plays once and settles", async ({ page }) => {
  await mockTrackside(page);
  await page.goto("/");
  await page.getByRole("navigation", { name: "Destinations" }).getByRole("link", { name: "Trackside", exact: true }).click();
  const overlay = page.getByTestId("trackside-entrance");
  await expect(overlay).toBeVisible();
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
