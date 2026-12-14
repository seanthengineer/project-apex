import { expect, test } from "@playwright/test";
import type { Page } from "@playwright/test";
import type { ZoneObservations } from "../lib/trackside/contract";
import { measurement } from "../lib/trackside/format";
import { takeaway } from "../lib/trackside/takeaway";
import { fixtureComparison, loadFixture, mockTrackside } from "./trackside-helpers";

const ZONE = "/comparisons/synthetic-comparison-v1/zones/1";
const table = (page: Page) => page.getByTestId("corner-observations");

async function chooseCorner(page: Page) {
  await page.goto("/trackside");
  await page.getByLabel("Analysis zone", { exact: true }).selectOption("1");
  await expect(table(page)).toBeVisible();
}

test("inspector uses the zone response and preserves withheld observations", async ({ page }) => {
  const data = (loadFixture().responses[ZONE] as { data: ZoneObservations }).data;
  const speed = data.observations.find((m) => m.quantity === "min_speed_kmh" && m.scope === "A")!;
  await mockTrackside(page, { transform: (fixture) => {
    const { data } = fixture.responses[ZONE] as { data: ZoneObservations };
    data.observations = data.observations.filter((item) => item.quantity !== "corner_time");
    return fixture;
  } });
  await chooseCorner(page);
  await expect(table(page).getByRole("row", { name: /^Sampled minimum speed/ }).getByRole("cell").first())
    .toHaveText(measurement(speed.value, speed.unit, speed.resolution));
  for (const label of ["Brake onset", "Zone time", "+800 m"]) {
    await expect(table(page).getByRole("row", { name: new RegExp(label.replace("+", "\\+")) }).getByRole("cell").last())
      .toHaveText("Unavailable");
  }
  const fixture = loadFixture();
  const expected = takeaway(fixtureComparison(fixture, "official-A"), {
    A: { name: "", code: "TSA" }, B: { name: "", code: "TSB" },
  }, data, "Zone 1");
  await expect(page.getByTestId("takeaway-headline")).toHaveText(`${expected.headline}.`);
});

test("a pair within resolution carries no direction", async ({ page }) => {
  await mockTrackside(page, { transform: (fixture) => {
    const { data } = fixture.responses[ZONE] as { data: ZoneObservations };
    data.observations = data.observations.map((item) =>
      item.quantity === "min_speed_kmh" && item.scope === "pair"
        ? { ...item, value: null, limitations: ["No resolved difference."] } : item,
    );
    return fixture;
  } });
  await chooseCorner(page);
  const difference = table(page).getByRole("row", { name: /^Sampled minimum speed/ }).getByRole("cell").last();
  await expect(difference).toHaveAttribute("data-reading", "within");
  await expect(difference).toContainText("Within resolution");
});

test("Find Out More and Return to Circuit preserve the selected zone and replay", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await mockTrackside(page);
  await chooseCorner(page);
  await page.getByTestId("replay-slider").fill("1600");
  const replay = await page.getByTestId("replay-readout").innerText();
  const zone = page.locator('[data-slot="circuit"] [data-zone="1"]');
  await page.getByRole("button", { name: "Find Out More" }).click();
  await expect(page.getByRole("heading", { name: "Technical detail · Zone 1" })).toBeFocused();
  await expect(page.getByRole("heading", { name: "Measurement uncertainty" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Provenance" })).toBeVisible();
  await page.getByRole("button", { name: "Return to Circuit" }).click();
  await expect(zone).toBeFocused();
  await expect(zone).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByTestId("replay-readout")).toHaveText(replay);
});

test("exploratory measurements show their values with a quiet Approx. mark and the backend label", async ({ page }) => {
  await mockTrackside(page, { transform: (fixture) => {
    const { data } = fixture.responses[ZONE] as { data: ZoneObservations };
    const base = data.observations.find((item) => item.quantity === "min_speed_kmh" && item.scope === "A")!;
    const zoneTime = (scope: "A" | "B" | "pair", value: number) => ({
      ...base,
      quantity: "corner_time",
      label: "Zone time (approximate)",
      phase: "corner",
      unit: "ms",
      scope,
      value,
      range_low: null,
      range_high: null,
      resolution: 1,
      evidence_level: "exploratory" as const,
      limitations: [],
      missing: [],
    });
    data.observations = [
      ...data.observations.filter((item) => item.quantity !== "corner_time"),
      zoneTime("A", 4210), zoneTime("B", 4290), zoneTime("pair", -80),
    ];
    return fixture;
  } });
  await chooseCorner(page);
  // The row is named exactly as the backend names it, and shows A, B and the difference.
  const row = table(page).getByRole("row", { name: /^Zone time \(approximate\)/ });
  await expect(row.getByRole("cell").nth(0)).toContainText("4210 ms");
  await expect(row.getByRole("cell").nth(1)).toContainText("4290 ms");
  await expect(row.getByRole("cell").nth(2)).toContainText("−80 ms");
  // Every approximate value carries the quiet mark; measured values in the same table carry none.
  await expect(row.getByText("Approx.")).toHaveCount(3);
  await expect(table(page).getByRole("row", { name: /^Sampled minimum speed/ })
    .getByRole("cell").first().getByText("Approx.")).toHaveCount(0);
  // It is a mark, not a warning block: no alert role anywhere in the inspector.
  await expect(page.locator('[data-slot="inspector"] [role="alert"]')).toHaveCount(0);
});
