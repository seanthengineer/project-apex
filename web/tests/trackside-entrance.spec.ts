import { expect, test } from "@playwright/test";
import { mockTrackside } from "./trackside-helpers";

test("the metallic flag transition covers the swap, moves the logo and reveals Trackside", async ({ page }) => {
  await mockTrackside(page);
  await page.goto("/");
  await page.getByRole("navigation", { name: "Destinations" }).getByRole("link", { name: "Trackside", exact: true }).click();

  const flagOverlay = page.getByTestId("trackside-flag-transition");
  await expect(flagOverlay).toBeVisible();
  await expect(page).toHaveURL(/\/trackside(?:\?.*)?$/, { timeout: 15_000 });
  await expect(flagOverlay).toBeHidden({ timeout: 6_000 });
  await expect(page.getByRole("heading", { name: "Trackside", exact: true })).toBeVisible();
});

test("direct and stale arrivals leave the entrance overlay hidden", async ({ page }) => {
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

test("reduced motion navigates to Trackside without showing the flag transition overlay", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await mockTrackside(page);
  await page.goto("/");
  await page.getByRole("navigation", { name: "Destinations" }).getByRole("link", { name: "Trackside", exact: true }).click();
  await expect(page).toHaveURL(/\/trackside(?:\?.*)?$/, { timeout: 10_000 });
  await expect(page.getByTestId("trackside-flag-transition")).toHaveCount(0);
  await expect(page.getByTestId("telemetry-chart")).toBeVisible();
});

test("leaving a running flag transition via browser back hides its overlay", async ({ page }) => {
  await mockTrackside(page);
  await page.goto("/");
  await page.getByRole("navigation", { name: "Destinations" }).getByRole("link", { name: "Trackside", exact: true }).click();
  await expect(page.getByTestId("trackside-flag-transition")).toBeVisible();
  await expect(page).toHaveURL(/\/trackside(?:\?.*)?$/, { timeout: 15_000 });
  await page.goBack();
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByTestId("trackside-flag-transition")).toHaveCount(0);
});
