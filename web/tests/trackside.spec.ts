import { expect, test as base } from "@playwright/test";
import type { Page } from "@playwright/test";

import { lapTime, sectorTime, signedMs } from "../lib/trackside/format";
import { resolveIdentity } from "../lib/trackside/identity/resolve";
import { battleLabel, sectorResult } from "../lib/trackside/workstation";
import {
  LAP_A,
  LAP_B,
  SESSION,
  fixtureComparison,
  fixtureSession,
  loadFixture,
  mockTrackside,
  withLapContext,
  withMixedSources,
  withRealTeams,
} from "./trackside-helpers";

// The workstation shell, driven by the synthetic fixture through /api/trackside/v1 interception.
// Everything here is synthetic development data; no test reads real telemetry. Expected values
// are read from the fixture and formatted with the app's own format helpers, not typed in.

const MINUS = "−";
const fx = loadFixture();
const session = fixtureSession(fx);
const officialA = fixtureComparison(fx, "official-A");
const officialB = fixtureComparison(fx, "official-B");
const free = fixtureComparison(fx, "free");
const swapped = fixtureComparison(fx, "swapped");

// Any console error or React hydration warning fails the test. Chrome reports the intercepted
// 403 and 503 responses (the disabled backend, an injected failure) as "Failed to load resource"
// errors; those are the point of those tests and are ignored, but only for /api/trackside/ URLs.
// A failed logo, font or script request still fails the test.
function injectedFailure(text: string, url: string): boolean {
  return /Failed to load resource/.test(text) && url.includes("/api/trackside/");
}

const test = base.extend<{ consoleGuard: void }>({
  consoleGuard: [
    async ({ page }, use) => {
      const problems: string[] = [];
      page.on("console", (message) => {
        const text = message.text();
        if (/hydrat/i.test(text)) problems.push(`hydration: ${text}`);
        else if (message.type() === "error" && !injectedFailure(text, message.location().url)) problems.push(text);
      });
      page.on("pageerror", (error) => problems.push(`pageerror: ${error.message}`));
      await use();
      expect(problems).toEqual([]);
    },
    { auto: true },
  ],
});

function timingTable(page: Page) {
  return page.getByRole("table", { name: /Official lap and sector times/ });
}

async function loaded(page: Page) {
  await expect(timingTable(page)).toBeVisible();
}

function rgb(hex: string): string {
  const n = (i: number) => parseInt(hex.slice(1 + i * 2, 3 + i * 2), 16);
  return `rgb(${n(0)}, ${n(1)}, ${n(2)})`;
}

const rolesA = officialA.roles.A!;
const rolesB = officialA.roles.B!;
// The drivers of roles A and B, resolved through the roles, not by position in the driver list.
const driverA = session.drivers.find((d) => d.driver_id === rolesA.driver_id)!;
const driverB = session.drivers.find((d) => d.driver_id === rolesB.driver_id)!;

// The distance series of the official battle A comparison: the highest sampled speed of a role is
// the maximum of its speed points (its coverage is read here too, so the test knows which role
// qualifies).
const distanceSeries = (
  fx.responses["/comparisons/synthetic-comparison-v1/series?axis=distance"] as {
    data: { roles: Record<"A" | "B", { coverage: Record<string, [number, number][]>; points: Array<{ values: { speed_kmh?: unknown } }> }> };
  }
).data;
const sampledMax = (role: "A" | "B") =>
  Math.max(...distanceSeries.roles[role].points.map((p) => p.values.speed_kmh).filter((v): v is number => typeof v === "number"));
const RETIRED_COPY = /provider timing|provider reported|provider classification|FIA verified|timing and coverage notes|measurement uncertainty|method version|samples are missing between retained points/i;

test.describe("trackside workstation", () => {
  test("unconnected state when backend disabled", async ({ page }) => {
    await mockTrackside(page, { disabled: true });
    await page.goto("/trackside");
    await expect(page.locator("main p").getByText("Trackside data is unavailable here.")).toBeVisible();
    for (const label of ["Season", "Grand Prix", "Session", "Battle"]) {
      await expect(page.getByLabel(label, { exact: true })).toBeDisabled();
    }
    await expect(page.getByRole("radio", { name: "Official battle" })).toBeDisabled();
    await expect(timingTable(page)).toHaveCount(0);
    await expect(page.getByTestId("synthetic-label")).toHaveCount(0);
    const text = await page.locator("main").innerText();
    expect(text).not.toMatch(/\d:\d\d\.\d{3}/);
    // Named slots reflect the state instead of showing values.
    for (const slot of ["overview", "circuit", "inspector", "telemetry", "takeaway", "detail"]) {
      await expect(page.locator(`[data-slot="${slot}"]`)).toBeVisible();
    }
    await expect(page.getByTestId("announcer")).toHaveText("Trackside data is unavailable here.");
  });

  test("synthetic label visible with fixture", async ({ page }) => {
    await mockTrackside(page);
    await page.goto("/trackside");
    await loaded(page);
    // The title block's label is first in the document (the circuit's expanded view has its own).
    const label = page.getByTestId("synthetic-label").first();
    await expect(label).toBeVisible();
    await expect(label).toHaveText("Simulated data");
    await page.getByRole("radio", { name: "Free comparison" }).click();
    await expect(label).toBeVisible();
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("Trackside");
  });

  test("official battle A renders identities, timing and deltas matching fixture", async ({ page }) => {
    const mock = await mockTrackside(page);
    await page.goto("/trackside");
    await loaded(page);

    // Selectors reflect the session and the default battle (labels built from the fixture battle).
    const battleA = session.battles[0];
    const ranks = battleA.classification.ranks;
    await expect(page.getByLabel("Season", { exact: true })).toHaveValue(String(session.session.season));
    await expect(page.getByLabel("Battle", { exact: true })).toHaveValue(battleA.code);
    await expect(page.getByLabel("Battle", { exact: true }).locator("option:checked")).toHaveText(
      `${battleA.code} · ${battleA.title}, P${ranks.A} vs P${ranks.B} (${battleA.segment})`,
    );

    // The Session select names the only supported kind and is not a control.
    const sessionSelect = page.getByLabel("Session", { exact: true });
    await expect(sessionSelect).toBeDisabled();
    await expect(sessionSelect).toHaveValue("Q");
    await expect(sessionSelect.locator("option:checked")).toHaveText("Qualifying");
    await expect(sessionSelect).toHaveAttribute("title", "Only qualifying sessions are supported");
    await expect(sessionSelect).toHaveAccessibleDescription("Only qualifying sessions are supported.");

    // Identities: name from the session record, number typographic, mirrored role B.
    const a = page.locator('section[data-role="A"]');
    const b = page.locator('section[data-role="B"]');
    await expect(
      a.getByRole("heading", {
        name: `Role A: ${driverA.name}, ${driverA.team}, lap ${rolesA.lap_number}`,
      }),
    ).toBeAttached();
    await expect(
      b.getByRole("heading", {
        name: `Role B: ${driverB.name}, ${driverB.team}, lap ${rolesB.lap_number}`,
      }),
    ).toBeAttached();
    await expect(a.getByText(driverA.car_number, { exact: true })).toHaveCount(0);
    await expect(b.getByText(driverB.car_number, { exact: true })).toHaveCount(0);
    await expect(a.getByText(driverA.code, { exact: true })).toBeVisible();
    await expect(a.getByText(driverA.team!, { exact: true })).toBeVisible();
    await expect(a.locator("img")).toHaveCount(0);
    await expect(b.locator("img")).toHaveCount(0);
    if ((page.viewportSize()?.width ?? 0) >= 768) {
      expect(await b.evaluate((el) => getComputedStyle(el).textAlign)).toBe("right");
      expect(await a.evaluate((el) => getComputedStyle(el).textAlign)).not.toBe("right");
    }
    // Unknown teams share one colour, so role B is dashed and outlined; role A is solid.
    await expect(a.locator("svg line[stroke-dasharray]")).toHaveCount(0);
    expect(await b.locator("svg line[stroke-dasharray]").count()).toBeGreaterThan(0);

    // Timing: values, ranks and the backend's signed differences (A minus B, U+2212 minus).
    const delta = officialA.timing_delta!;
    expect(delta.lap_ms).toBeLessThan(0);
    const table = timingTable(page);
    await expect(table.getByRole("columnheader")).toHaveCount(4);
    const lap = table.getByRole("row", { name: /^Lap/ });
    await expect(lap.getByRole("cell").nth(0)).toContainText(lapTime(rolesA.timing.lap.value_ms));
    await expect(lap.getByRole("cell").nth(1)).toContainText(signedMs(delta.lap_ms));
    expect(signedMs(delta.lap_ms)).toContain(MINUS);
    await expect(lap.getByRole("cell").nth(2)).toContainText(lapTime(rolesB.timing.lap.value_ms));
    for (let i = 0; i < 3; i++) {
      const row = table.getByRole("row", { name: new RegExp(`^S${i + 1}`) });
      await expect(row.getByRole("cell").nth(0)).toContainText(sectorTime(rolesA.timing.sectors[i].value_ms));
      await expect(row.getByRole("cell").nth(1)).toHaveText(signedMs(delta.sector_ms[i]));
      await expect(row.getByRole("cell").nth(2)).toContainText(sectorTime(rolesB.timing.sectors[i].value_ms));
      for (const [cellIndex, value, other] of [[0, rolesA, rolesB], [2, rolesB, rolesA]] as const) {
        const result = sectorResult(value.timing.sectors[i].value_ms, other.timing.sectors[i].value_ms);
        if (result) await expect(row.getByRole("cell").nth(cellIndex).locator(`[data-result="${result}"]`))
          .toHaveCSS("color", result === "faster" ? "rgb(130, 228, 162)" : "rgb(242, 212, 109)");
      }
    }
    const classification = officialA.classification!;
    await expect(table.getByRole("columnheader", { name: new RegExp(driverA.code) })).toContainText(`P${classification.ranks.A}`);
    await expect(table.getByRole("columnheader", { name: new RegExp(driverB.code) })).toContainText(`P${classification.ranks.B}`);
    await expect(table.getByText(`${driverA.code} faster`)).toBeVisible();

    await expect(page.locator("main")).not.toContainText(RETIRED_COPY);

    // The browser asked only for relative API paths.
    expect(mock.calls.every((c) => !c.includes("http"))).toBe(true);
    await expect(page.getByTestId("announcer")).toHaveText("Comparison ready.");
  });

  test("equal and missing sector results stay neutral with mixed timing sources", async ({ page }) => {
    await mockTrackside(page, { transform: (fixture) => {
      const mixed = withMixedSources(fixture);
      const comparison = fixtureComparison(mixed, "official-A");
      const a = comparison.roles.A!;
      const b = comparison.roles.B!;
      a.timing.sectors[0].value_ms = b.timing.sectors[0].value_ms;
      a.timing.sectors[1].value_ms = null;
      comparison.timing_delta!.sector_ms[0] = 0;
      comparison.timing_delta!.sector_ms[1] = null;
      return mixed;
    } });
    await page.goto("/trackside");
    await loaded(page);
    const table = timingTable(page);
    const tie = table.getByRole("row", { name: /^S1/ });
    const missing = table.getByRole("row", { name: /^S2/ });
    await expect(tie.locator("[data-result]")).toHaveCount(0);
    await expect(missing.locator("[data-result]")).toHaveCount(0);
    await expect(missing.getByRole("cell").first()).toHaveText("–");
    await expect(page.locator("main")).not.toContainText(RETIRED_COPY);
  });

  test("lap overview, identity colours and logos from the registry", async ({ page }) => {
    await mockTrackside(page, { transform: (f) => withLapContext(withRealTeams(f)) });
    await page.goto("/trackside");
    await loaded(page);

    const realA = { driver_id: "x", car_number: "91", code: "TSA", name: "Max Verstappen", team: "Red Bull Racing" };
    const realB = { driver_id: "y", car_number: "92", code: "TSB", name: "Lando Norris", team: "McLaren" };
    const idA = resolveIdentity(2025, realA, { sessionId: SESSION });
    const idB = resolveIdentity(2025, realB, { sessionId: SESSION });

    const a = page.locator('section[data-role="A"]');
    const b = page.locator('section[data-role="B"]');
    await expect(a.getByText("Max", { exact: true })).toBeVisible();
    await expect(a.getByText("Verstappen", { exact: true })).toBeVisible();
    await expect(a.getByText("Red Bull Racing", { exact: true })).toBeVisible();
    await expect(a.getByText("91", { exact: true })).toHaveCount(0);
    await expect(b.getByText("92", { exact: true })).toHaveCount(0);
    for (const [plate, identity] of [[a, idA], [b, idB]] as const) {
      expect(identity.artwork).toBeTruthy();
      const logo = plate.getByRole("img", { name: `${identity.artwork!.displayName} logo` });
      await expect(logo).toHaveAttribute("src", `/trackside/identity/prepared/${identity.artwork!.id}.svg`);
      await expect.poll(() => logo.evaluate((image: HTMLImageElement) => image.naturalWidth)).toBeGreaterThan(0);
      expect(await plate.evaluate((element) => getComputedStyle(element, "::after").backgroundImage)).toContain(rgb(identity.identityColour));
    }
    await expect(b.getByText("McLaren", { exact: true })).toBeVisible();
    await page.evaluate(() => document.fonts.ready);
    await expect(page.getByRole("heading", { level: 1 })).toHaveCSS("font-family", /^"Faster One"/);
    await expect(a.getByText("Verstappen", { exact: true })).toHaveCSS("font-family", /^"IBM Plex Sans Condensed"/);
    await expect(a.getByText("Verstappen", { exact: true })).toHaveCSS("font-weight", "700");
    await expect(a.getByText("Red Bull Racing", { exact: true })).toHaveCSS("font-family", /^"IBM Plex Sans Condensed"/);
    await expect(a.getByText("Red Bull Racing", { exact: true })).toHaveCSS("font-weight", "500");
    const lap = timingTable(page).getByRole("row", { name: /^Lap/ });
    const axes = await timingTable(page).evaluate((table) => {
      const centre = (element: Element) => { const rect = element.getBoundingClientRect(); return rect.left + rect.width / 2; };
      return [
        [...table.querySelectorAll("thead th")].slice(1),
        [...table.querySelectorAll("tbody tr:first-child td")],
        [...table.querySelectorAll("tbody tr")].slice(1),
      ].map((row) => row.map(centre));
    });
    for (const row of axes.slice(0, 2)) row.forEach((centre, column) => expect(Math.abs(centre - axes[2][column])).toBeLessThan(1));
    await expect(timingTable(page).getByText("Δ A − B", { exact: true })).toHaveCount(0);
    for (const [index, identity] of [[0, idA], [2, idB]] as const) {
      await expect(lap.getByRole("cell").nth(index).locator("span span").first()).toHaveCSS("color", rgb(identity.identityColour));
    }

    // Each analytical view shares the same panel, including official lap and sector times.
    const overview = page.locator('[data-slot="overview"]');
    const facts = overview.getByRole("table");
    await expect(overview.getByRole("row", { name: /^Sector 1/ })).toContainText(sectorTime(rolesA.timing.sectors[0].value_ms));
    await expect(overview.getByRole("row", { name: /^Lap time/ })).toContainText(lapTime(rolesA.timing.lap.value_ms));
    const battle = session.battles[0];
    const ranks = battle.classification.ranks;
    await expect(facts.getByRole("row", { name: /^Battle/ })).toContainText(
      `${battle.code} · ${battle.title}, P${ranks.A} vs P${ranks.B} (${battle.segment})`,
    );
    await expect(facts.getByRole("row", { name: /^Classified/ })).toContainText(`P${ranks.A}`);
    await expect(facts.getByRole("row", { name: /^Classified/ })).toContainText(`P${ranks.B}`);
    await expect(facts.getByRole("row", { name: /^Battle/ })).not.toContainText(RETIRED_COPY);
    await expect(facts.getByRole("row", { name: /Tyre/ })).toContainText("Soft, 3 laps");
    await expect(facts.getByRole("row", { name: /Tyre/ })).toContainText("Medium, 1 lap");
    await expect(facts.getByRole("row", { name: /Lap, segment/ })).toContainText(`${rolesA.lap_number} · ${rolesA.segment}`);
    // Role A's distance coverage spans the whole lap; role B's has gaps.
    expect(distanceSeries.roles.A.coverage.speed_kmh).toHaveLength(1);
    expect(distanceSeries.roles.B.coverage.speed_kmh.length).toBeGreaterThan(1);
    const speed = facts.getByRole("row", { name: /^Top speed/ });
    await expect(speed).toContainText(`${sampledMax("A")} km/h`);
    await expect(speed.getByRole("cell").last()).toHaveText("–");
    await overview.getByRole("tab", { name: "Comparison" }).click();
    await expect(facts.getByRole("row", { name: /^Mean sampled speed/ })).toBeVisible();
    await expect(facts).not.toContainText("Available samples only");
    await overview.getByRole("tab", { name: "Conditions" }).click();
    const expectWeather = async (label: string, left: string, right: string) => {
      const row = facts.getByRole("row", { name: new RegExp(`^${label}`) });
      await expect(row.getByRole("cell").nth(0)).toHaveText(left);
      await expect(row.getByRole("cell").nth(1)).toHaveText(right);
    };
    await expectWeather("Air temperature", "21.4 °C", "20.8 °C");
    await expectWeather("Track temperature", "31.0 °C", "29.6 °C");
    await expectWeather("Humidity", "58.0 %", "64.5 %");
    await expectWeather("Atmospheric pressure", "1012.6 mbar", "–");
    await expect(
      facts.getByRole("row", { name: /^Atmospheric pressure/ }).getByRole("cell").nth(1),
    ).toHaveAttribute("aria-label", "Unavailable");
    await expectWeather("Wind speed", "2.4 m/s", "3.1 m/s");
    await expectWeather("Wind direction", "145°", "162°");
    await expectWeather("Rainfall", "No", "Yes");
    await expect(facts.getByRole("row", { name: /Track status/ })).toContainText("Track clear");
    await expect(facts.getByRole("row", { name: /Track status/ })).toContainText(
      "Safety car, Track clear, Yellow flag",
    );
    await expect(facts.getByRole("row", { name: /Flag notes/ })).toContainText("None reported");
    await expect(facts.getByRole("row", { name: /Flag notes/ })).toContainText("Yellow flag in sector 2");
    await expect(facts.getByRole("row", { name: /^Conditions/ })).toContainText("Track temperature 31 C");
  });

  test("conditions tab displays dashes when weather data is absent and swaps with free pair roles", async ({ page }) => {
    await mockTrackside(page, { transform: withLapContext });
    await page.goto("/trackside");
    await loaded(page);

    const overview = page.locator('[data-slot="overview"]');
    const facts = overview.getByRole("table");
    await page.getByRole("radio", { name: "Free comparison" }).click();
    await overview.getByRole("tab", { name: "Conditions" }).click();
    await expect(facts.getByRole("row", { name: /^Air temperature/ }).getByRole("cell").nth(0)).toHaveText("21.4 °C");
    await expect(facts.getByRole("row", { name: /^Air temperature/ }).getByRole("cell").nth(1)).toHaveText("20.8 °C");

    // Swap roles: weather measurements swap columns with their laps (including the unavailable pressure dash).
    await page.getByRole("button", { name: /Swap/ }).click();
    await overview.getByRole("tab", { name: "Conditions" }).click();
    await expect(facts.getByRole("row", { name: /^Air temperature/ }).getByRole("cell").nth(0)).toHaveText("20.8 °C");
    await expect(facts.getByRole("row", { name: /^Air temperature/ }).getByRole("cell").nth(1)).toHaveText("21.4 °C");
    await expect(facts.getByRole("row", { name: /^Atmospheric pressure/ }).getByRole("cell").nth(0)).toHaveText("–");
    await expect(facts.getByRole("row", { name: /^Atmospheric pressure/ }).getByRole("cell").nth(1)).toHaveText("1012.6 mbar");

    // Select out lap (Lap 7, which has weather: null in the synthetic fixture) vs Lap 8.
    await page.getByRole("button", { name: /Swap/ }).click();
    await page.getByLabel("Lap A", { exact: true }).selectOption(`${SESSION}:91:7`);
    await overview.getByRole("tab", { name: "Conditions" }).click();
    for (const label of [
      "Air temperature",
      "Track temperature",
      "Humidity",
      "Atmospheric pressure",
      "Wind speed",
      "Wind direction",
      "Rainfall",
    ]) {
      await expect(facts.getByRole("row", { name: new RegExp(`^${label}`) }).getByRole("cell").nth(0)).toHaveText("–");
    }
  });

  test("rejected battle", async ({ page }) => {
    await mockTrackside(page);
    await page.goto("/trackside");
    await loaded(page);

    const battleB = session.battles[1];
    const battle = page.getByLabel("Battle", { exact: true });
    await expect(battle.locator('option[value="B"]')).toHaveText(`${battleLabel(battleB)} · Not identified`);
    await battle.selectOption("B");

    // Every pane shows only its own short state. The one sentence is in the status area.
    const reason = officialB.reasons[0].message;
    const board = page.locator('section[data-state="rejected"]');
    await expect(board).toBeVisible();
    await expect(board).toContainText("Unavailable");
    await expect(board).not.toContainText(reason);
    await expect(timingTable(page)).toHaveCount(0);
    await expect(page.locator('section[data-role="A"]')).toContainText("Unavailable");
    await expect(page.locator('section[data-role="A"]')).not.toContainText(reason);
    await expect(page.locator('[data-slot="circuit"] [data-status="unavailable"]')).toBeVisible();
    await expect(page.locator('[data-slot="circuit"] [data-status="unavailable"]')).not.toContainText(reason);
    await expect(page.getByTestId("status-area")).toContainText("This battle could not be identified.");
    await expect(page.locator("main").getByText(reason, { exact: true })).toHaveCount(0);
    await expect(page.getByTestId("announcer")).toContainText("This battle could not be identified.");
    // Rejected battles stay selectable; going back to A restores the comparison.
    await battle.selectOption("A");
    await loaded(page);
    await expect(page.getByTestId("status-area")).toHaveCount(0);
  });

  test("a battle that cannot be identified offers Free Comparison with the session kept", async ({ page }) => {
    await mockTrackside(page, { transform: withLapContext });
    await page.goto("/trackside");
    await loaded(page);
    await page.getByLabel("Battle", { exact: true }).selectOption("B");
    const status = page.getByTestId("status-area");
    await expect(status).toContainText("This battle could not be identified.");
    await status.getByRole("button", { name: "Open Free Comparison" }).click();

    // Free Comparison is open for the same session, with the drivers to choose from.
    await expect(page.getByRole("radio", { name: "Free comparison" })).toHaveAttribute("aria-checked", "true");
    await expect(page.getByLabel("Season", { exact: true })).toHaveValue(String(session.session.season));
    await expect(page.getByLabel("Driver A", { exact: true })).toBeEnabled();
    await expect(page.getByLabel("Battle", { exact: true })).toHaveCount(0);
    // The battle's sentence and its button are gone; nothing repeats it.
    await expect(status).toHaveCount(0);
    await expect(page.locator("main").getByText(officialB.reasons[0].message, { exact: true })).toHaveCount(0);

    // A pair can be chosen with no regard to the battle.
    await page.getByLabel("Driver A", { exact: true }).selectOption(driverA.driver_id);
    await page.getByLabel("Driver B", { exact: true }).selectOption(driverB.driver_id);
    await loaded(page);
    await expect(page).toHaveURL(/mode=free/);
  });

  test("battles with timing from different sources remain usable without internal labels", async ({ page }) => {
    await mockTrackside(page);
    await page.goto("/trackside");
    await loaded(page);
    await page.getByLabel("Battle", { exact: true }).selectOption("C");
    await loaded(page);
    await expect(page.getByTestId("status-area")).toHaveCount(0);
    await expect(page.locator("main")).not.toContainText(RETIRED_COPY);
  });

  test("free comparison and swap reverse signed deltas", async ({ page }) => {
    await mockTrackside(page, { transform: withLapContext });
    await page.goto("/trackside");
    await loaded(page);
    const lap = timingTable(page).getByRole("row", { name: /^Lap/ });
    await expect(lap.getByRole("cell").nth(1)).toContainText(signedMs(officialA.timing_delta!.lap_ms));

    await page.getByRole("radio", { name: "Free comparison" }).click();
    await expect(page.getByRole("radio", { name: "Free comparison" })).toHaveAttribute("aria-checked", "true");
    await expect(page.getByLabel("Battle", { exact: true })).toHaveCount(0);
    const driverASelect = page.getByLabel("Driver A", { exact: true });
    const lapA = page.getByLabel("Lap A", { exact: true });
    const driverBSelect = page.getByLabel("Driver B", { exact: true });
    const lapB = page.getByLabel("Lap B", { exact: true });
    await expect(driverASelect).toContainText(`${driverA.code} · ${driverA.name}`);
    await expect(driverBSelect).toContainText(`${driverB.code} · ${driverB.name}`);
    await expect(lapA.locator("option:checked")).toHaveText(`Lap ${rolesA.lap_number} · ${lapTime(rolesA.timing.lap.value_ms)} · Soft, 3 laps`);
    await expect(lapB.locator("option:checked")).toHaveText(`Lap ${rolesB.lap_number} · ${lapTime(rolesB.timing.lap.value_ms)} · Medium, 1 lap`);
    await expect(page).toHaveURL(/mode=free/);
    await expect(page).toHaveURL(/lapA=/);
    await expect(lap.getByRole("cell").nth(1)).toContainText(signedMs(free.timing_delta!.lap_ms));

    // Laps are grouped by segment. Deleted and out laps with usable samples stay enabled.
    await expect(lapA.locator("optgroup")).toHaveCount(3);
    expect(await lapA.locator("optgroup").evaluateAll((els) => els.map((e) => e.getAttribute("label")))).toEqual(["Q1", "Q2", "Q3"]);
    const deleted = lapA.locator("option", { hasText: "Lap 6" });
    await expect(deleted).toBeEnabled();
    await expect(deleted).toHaveText("Lap 6 · 9.900 · Soft, 3 laps · Deleted");
    const outLap = lapA.locator("option", { hasText: "Lap 7" });
    await expect(outLap).toBeEnabled();
    await expect(outLap).toHaveText("Lap 7 · No time · Out lap");
    // A valid timed lap carries no tag.
    await expect(lapA.locator("option", { hasText: "Lap 5" })).toHaveText("Lap 5 · 9.900 · Soft, 3 laps");
    await expect(lapA.locator("option", { hasText: /not selectable/ })).toHaveCount(0);
    await expect(lapA.locator("option:disabled")).toHaveCount(0);
    const missingLap = lapB.locator("option", { hasText: "Lap 1 · No time · Source data unavailable" });
    await expect(missingLap).toBeDisabled();
    // Driver B's unverified lap is listed as unverified, never as invalid.
    await expect(lapB.locator("option", { hasText: "Unverified" })).toHaveCount(1);
    await expect(lapB.locator("option", { hasText: /invalid/i })).toHaveCount(0);

    // The two drivers must differ.
    await expect(driverBSelect.locator("option", { hasText: driverA.code })).toBeDisabled();
    await expect(driverASelect.locator("option", { hasText: driverB.code })).toBeDisabled();

    // Swap reverses the roles and the sign of every difference.
    await page.getByRole("button", { name: /Swap/ }).click();
    const reversed = swapped.timing_delta!;
    expect(Math.sign(reversed.lap_ms!)).toBe(-Math.sign(free.timing_delta!.lap_ms!));
    await expect(lap.getByRole("cell").nth(1)).toContainText(signedMs(reversed.lap_ms), { timeout: 10_000 });
    await expect(lap.getByRole("cell").nth(0)).toContainText(lapTime(swapped.roles.A!.timing.lap.value_ms));
    await expect(lap.getByRole("cell").nth(2)).toContainText(lapTime(swapped.roles.B!.timing.lap.value_ms));
    await expect(page.getByRole("heading", { name: new RegExp(`Role A: ${driverB.name}`) })).toBeAttached();
    await expect(page.getByRole("heading", { name: new RegExp(`Role B: ${driverA.name}`) })).toBeAttached();
    await expect(driverASelect).toContainText(`${driverB.code} · ${driverB.name}`);
    const s3 = timingTable(page).getByRole("row", { name: /^S3/ });
    await expect(s3.getByRole("cell").nth(1)).toHaveText(signedMs(reversed.sector_ms[2]));
    await expect(timingTable(page).getByText(`${driverA.code} faster`)).toBeVisible();

    // And back to the official battle.
    await page.getByRole("radio", { name: "Official battle" }).click();
    await expect(page.getByLabel("Battle", { exact: true })).toHaveValue("A");
    await expect(lap.getByRole("cell").nth(1)).toContainText(signedMs(officialA.timing_delta!.lap_ms));
  });

  test("a free pick keeps its values while loading and after a failure", async ({ page }) => {
    await mockTrackside(page, {
      latencyMs: 300,
      fail: (r) => r.method === "POST" && (r.body as { mode?: string } | undefined)?.mode === "free",
      transform: withLapContext,
    });
    await page.goto("/trackside");
    await loaded(page);

    await page.getByRole("radio", { name: "Free comparison" }).click();
    const driverASelect = page.getByLabel("Driver A", { exact: true });
    const lapA = page.getByLabel("Lap A", { exact: true });
    const driverBSelect = page.getByLabel("Driver B", { exact: true });
    const lapB = page.getByLabel("Lap B", { exact: true });
    const expectKept = async () => {
      await expect(driverASelect).toHaveValue(driverA.driver_id);
      await expect(lapA).toHaveValue(LAP_A);
      await expect(driverBSelect).toHaveValue(driverB.driver_id);
      await expect(lapB).toHaveValue(LAP_B);
    };
    // While the free comparison is loading the four selects hold the requested pair.
    await expectKept();
    // The request fails (retryable 503): the pair stays selected, with an error and a retry.
    const board = page.locator('section[data-state="error"]');
    await expect(board).toBeVisible();
    // The pane says only its state; the failure sentence is in the status area, once.
    await expect(board).toContainText("Temporarily unavailable");
    await expect(board).not.toContainText("Synthetic temporary provider failure.");
    await expect(page.getByTestId("status-area")).toContainText("This comparison could not be loaded.");
    // Visible text only: the visually hidden live region is the screen-reader copy of the same status.
    await expect(page.locator("main").getByText("Synthetic temporary provider failure.", { exact: true })).toHaveCount(0);
    await expectKept();
    await expect(board.getByRole("button", { name: "Retry" })).toBeVisible();
    await expect(page).toHaveURL(/mode=free/);
  });

  test("the URL restores a free pair, a swapped pair and an official battle", async ({ page }) => {
    await mockTrackside(page, { transform: withLapContext });
    const url = (query: string) => `/trackside?session=${encodeURIComponent(SESSION)}&${query}`;
    const lap = () => timingTable(page).getByRole("row", { name: /^Lap/ });

    await page.goto(url(`mode=free&lapA=${encodeURIComponent(LAP_A)}&lapB=${encodeURIComponent(LAP_B)}`));
    await loaded(page);
    await expect(page.getByRole("radio", { name: "Free comparison" })).toHaveAttribute("aria-checked", "true");
    await expect(page.getByLabel("Lap A", { exact: true })).toHaveValue(LAP_A);
    await expect(page.getByLabel("Lap B", { exact: true })).toHaveValue(LAP_B);
    await expect(page.getByLabel("Driver A", { exact: true })).toHaveValue(driverA.driver_id);
    await expect(lap().getByRole("cell").nth(1)).toContainText(signedMs(free.timing_delta!.lap_ms));
    await expect(page.getByRole("heading", { name: new RegExp(`Role A: ${driverA.name}`) })).toBeAttached();

    await page.goto(url(`mode=free&lapA=${encodeURIComponent(LAP_B)}&lapB=${encodeURIComponent(LAP_A)}`));
    await loaded(page);
    await expect(page.getByLabel("Lap A", { exact: true })).toHaveValue(LAP_B);
    await expect(page.getByLabel("Driver A", { exact: true })).toHaveValue(driverB.driver_id);
    await expect(lap().getByRole("cell").nth(1)).toContainText(signedMs(swapped.timing_delta!.lap_ms));
    await expect(page.getByRole("heading", { name: new RegExp(`Role A: ${driverB.name}`) })).toBeAttached();

    await page.goto(url("mode=official&battle=B"));
    await expect(page.locator('section[data-state="rejected"]')).toBeVisible();
    await expect(page.getByRole("radio", { name: "Official battle" })).toHaveAttribute("aria-checked", "true");
    await expect(page.getByLabel("Battle", { exact: true })).toHaveValue("B");

    await page.goto(url("mode=official&battle=A"));
    await loaded(page);
    await expect(page.getByLabel("Battle", { exact: true })).toHaveValue("A");
    await expect(lap().getByRole("cell").nth(1)).toContainText(signedMs(officialA.timing_delta!.lap_ms));
  });

  test("progressive panes", async ({ page }) => {
    await mockTrackside(page, { asJobs: true, latencyMs: 40 });
    await page.goto("/trackside");

    // The circuit slot shows a PaneState frame until the reference is ready, then the map replaces it.
    const circuit = page.locator('[data-slot="circuit"] [data-variant="well"]');
    const announcer = page.getByTestId("announcer");
    // Timing arrives first; the circuit reference is still being prepared, in the status vocabulary.
    await expect(timingTable(page)).toBeVisible();
    await expect(circuit).toHaveAttribute("data-status", "loading");
    await expect(circuit).toContainText("Processing comparison");
    await expect(circuit).not.toContainText("Preparing the circuit reference.");
    await expect(announcer).toHaveText("Processing comparison");
    await expect(page.locator('[data-slot="telemetry"] [data-status]')).toHaveAttribute("data-status", "loading");
    // Then each pane settles as its part becomes ready.
    await expect(circuit).toHaveCount(0, { timeout: 15_000 });
    await expect(page.locator('[data-slot="circuit"] svg').first()).toBeVisible();
    // Ready means the loading frame is gone and the graphs have replaced it.
    await expect(page.locator('[data-slot="telemetry"] [data-status]')).toHaveCount(0, { timeout: 15_000 });
    await expect(page.getByTestId("telemetry-chart")).toBeVisible();
    await expect(announcer).toHaveText("Comparison ready.", { timeout: 15_000 });
    // The inspector waits for a corner to be chosen.
    await expect(page.locator('[data-slot="inspector"] [data-status="idle"]')).toContainText("Select a corner");
  });

  test("retryable error then retry", async ({ page }) => {
    await mockTrackside(page, { failOnce: [`sessions/${SESSION}/comparison`] });
    await page.goto("/trackside");

    const board = page.locator('section[data-state="error"]');
    await expect(board).toBeVisible();
    await expect(page.getByTestId("status-area")).toContainText("This comparison could not be loaded.");
    await expect(page.locator("main").getByText("Synthetic temporary provider failure.", { exact: true })).toHaveCount(0);
    await expect(page.getByTestId("announcer")).toHaveText("This comparison could not be loaded.");
    await board.getByRole("button", { name: "Retry" }).click();
    await loaded(page);
    await expect(timingTable(page).getByRole("row", { name: /^Lap/ }).getByRole("cell").nth(1)).toContainText(
      signedMs(officialA.timing_delta!.lap_ms),
    );
    await expect(page.locator('section[data-state="error"]')).toHaveCount(0);
  });

  test("keyboard reaches every selector in order with visible unobscured focus", async ({ page }) => {
    await mockTrackside(page);
    await page.goto("/trackside");
    await loaded(page);
    await expect(page.getByLabel("Battle", { exact: true })).toBeEnabled();

    async function focused() {
      return page.evaluate(() => {
        const el = document.activeElement as HTMLElement;
        const r = el.getBoundingClientRect();
        const cs = getComputedStyle(el);
        const at = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
        const banner = document.querySelector("body > header, [role='banner']");
        const headerBottom = banner ? Math.max(0, banner.getBoundingClientRect().bottom) : 0;
        const label =
          el.getAttribute("role") === "radio"
            ? (el.textContent ?? "")
            : ((el as HTMLSelectElement).labels?.[0]?.textContent ?? el.textContent ?? "");
        return {
          label: label.trim(),
          outline: `${cs.outlineStyle} ${cs.outlineWidth}`,
          unobscured: at === el || el.contains(at),
          inView: r.top >= 0 && r.bottom <= window.innerHeight && r.left >= 0 && r.right <= window.innerWidth,
          top: r.top,
          headerBottom,
        };
      });
    }
    async function expectOrder(labels: string[]) {
      for (const label of labels) {
        await page.keyboard.press("Tab");
        const f = await focused();
        expect(f.label).toBe(label);
        expect(f.outline).toBe("solid 2px");
        expect(f.unobscured).toBe(true);
        expect(f.inView).toBe(true);
        expect(f.top).toBeGreaterThanOrEqual(f.headerBottom);
      }
    }

    // Official battle: the mode switch is one tab stop, then the selectors in visual order.
    // Session is shown but not a control, so it is not a tab stop.
    await page.locator("#main").focus();
    await expectOrder(["Official battle", "Season", "Grand Prix", "Battle"]);

    // Arrow keys move through the radio group.
    await page.getByRole("radio", { name: "Official battle" }).focus();
    await page.keyboard.press("ArrowRight");
    await expect(page.getByRole("radio", { name: "Free comparison" })).toBeFocused();
    await expect(page.getByRole("radio", { name: "Free comparison" })).toHaveAttribute("aria-checked", "true");
    await expect(page.getByLabel("Driver A", { exact: true })).toBeVisible();

    // Free comparison: the four pair selectors, with the swap button between A and B.
    await expectOrder(["Season", "Grand Prix", "Driver A", "Lap A"]);
    await page.keyboard.press("Tab");
    await expect(page.getByRole("button", { name: /Swap/ })).toBeFocused();
    await expectOrder(["Driver B", "Lap B"]);
  });

  test("no horizontal overflow at 390, 820, 1440", async ({ page }) => {
    await mockTrackside(page, { transform: (f) => withLapContext(withRealTeams(f)) });
    await page.goto("/trackside");
    await loaded(page);
    const overflow = () => page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    for (const width of [390, 820, 1440]) {
      await page.setViewportSize({ width, height: 900 });
      expect(await overflow(), `official at ${width}`).toBeLessThanOrEqual(0);
    }
    await page.getByRole("radio", { name: "Free comparison" }).click();
    await expect(page.getByLabel("Lap B", { exact: true })).toBeVisible();
    for (const width of [390, 820, 1440]) {
      await page.setViewportSize({ width, height: 900 });
      expect(await overflow(), `free at ${width}`).toBeLessThanOrEqual(0);
    }
  });

  test("1440x900: compact identity, timing band, and overview heights", async ({ page }, info) => {
    test.skip(info.project.name !== "desktop", "desktop geometry");
    await mockTrackside(page, { transform: (f) => withLapContext(withRealTeams(f)) });
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto("/trackside");
    await loaded(page);
    const a = (await page.locator('section[data-role="A"]').boundingBox())!;
    const b = (await page.locator('section[data-role="B"]').boundingBox())!;
    const timing = (await page.locator('section[data-state="limited"]').boundingBox())!;
    const top = Math.min(a.y, b.y, timing.y);
    const bottom = Math.max(a.y + a.height, b.y + b.height, timing.y + timing.height);
    expect(bottom - top, "identity and timing band height").toBeLessThanOrEqual(215);
    // The overview's own content is compact (the central row also holds the circuit map, whose
    // height is set by the map component).
    const facts = (await page.locator('[data-slot="overview"] table').boundingBox())!;
    // (About 316 px with single-code statuses; the variant's three-code status and the speed rule
    // note add the rest.)
    expect(facts.height, "lap overview table height").toBeLessThanOrEqual(400);
    const logo = (await page.getByRole("img", { name: "Red Bull Racing logo" }).boundingBox())!;
    expect(logo.height).toBeGreaterThanOrEqual(56);
    expect(logo.height).toBeLessThanOrEqual(96);
  });

  test("phone selectors: Season and Session side by side, Grand Prix and Battle full width", async ({ page }) => {
    await mockTrackside(page);
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto("/trackside");
    await loaded(page);
    const box = async (label: string) => (await page.getByLabel(label, { exact: true }).boundingBox())!;
    const season = await box("Season");
    const sessionBox = await box("Session");
    const gp = await box("Grand Prix");
    const battle = await box("Battle");
    expect(Math.abs(season.y - sessionBox.y)).toBeLessThan(2);
    expect(sessionBox.x).toBeGreaterThan(season.x + season.width - 1);
    expect(gp.width).toBeGreaterThan(season.width * 1.8);
    expect(battle.width).toBeGreaterThan(season.width * 1.8);
    expect(gp.y).toBeGreaterThan(season.y + season.height);
    expect(battle.y).toBeGreaterThan(gp.y + gp.height);
    expect(season.height).toBeGreaterThanOrEqual(44);
  });

  test("Trackside header scrolls away and the project disclaimer is centred", async ({ page }) => {
    await mockTrackside(page);
    await page.goto("/trackside");
    await loaded(page);
    const header = page.locator("body > header");
    await expect(header).toHaveCSS("position", "relative");
    await page.evaluate(() => window.scrollTo({ top: 200, behavior: "instant" }));
    await expect.poll(async () => (await header.boundingBox())!.y + (await header.boundingBox())!.height).toBeLessThan(0);
    const progress = page.getByTestId("site-scroll-progress");
    await expect.poll(async () => (await progress.boundingBox())!.y + (await progress.boundingBox())!.height).toBeLessThan(0);
    const disclaimer = page.getByRole("contentinfo").getByText(/^Project APEX\. Independent engineering research/);
    const centre = await disclaimer.evaluate((element) => {
      const rect = element.getBoundingClientRect();
      return Math.abs(rect.x + rect.width / 2 - innerWidth / 2);
    });
    expect(centre).toBeLessThan(1);
    await expect(disclaimer).toHaveCSS("text-align", "center");
    await page.evaluate(() => window.scrollTo({ top: 0, behavior: "instant" }));
    const menu = header.getByRole("button", { name: /menu/i });
    await menu.click();
    await expect(page.locator("html")).toHaveCSS("overflow", "hidden");
    await page.mouse.move(4, 450);
    await page.mouse.wheel(0, 400);
    await page.keyboard.press("Escape");
    await expect(menu).toBeFocused();
    await expect(menu).toBeInViewport();
  });

  test("no em dashes", async ({ page }) => {
    await mockTrackside(page, { transform: (f) => withLapContext(withRealTeams(f)) });
    await page.goto("/trackside");
    await loaded(page);
    const dash = String.fromCharCode(0x2014);
    expect(await page.locator("body").innerText()).not.toContain(dash);
    await page.getByRole("radio", { name: "Free comparison" }).click();
    await expect(page.getByLabel("Lap A", { exact: true })).toBeVisible();
    expect(await page.locator("body").innerText()).not.toContain(dash);
    await page.getByRole("radio", { name: "Official battle" }).click();
    await page.getByLabel("Battle", { exact: true }).selectOption("B");
    await expect(page.locator('section[data-state="rejected"]')).toBeVisible();
    expect(await page.locator("body").innerText()).not.toContain(dash);
    // Attribute text a screen reader or a tooltip would read.
    const attrs = await page.locator("[title],[alt],[aria-label]").evaluateAll((els) =>
      els.map((e) => `${e.getAttribute("title") ?? ""}${e.getAttribute("alt") ?? ""}${e.getAttribute("aria-label") ?? ""}`).join(" "),
    );
    expect(attrs).not.toContain(dash);
  });
});
