import { expect, test } from "@playwright/test";
import type { Page } from "@playwright/test";

import { resolveIdentity } from "../lib/trackside/identity/resolve";
import { mockTrackside, withLapContext, withRealTeams } from "./trackside-helpers";

// The workstation shell, driven by the synthetic fixture through /api/trackside/v1 interception.
// Everything here is synthetic development data; no test reads real telemetry.

const MINUS = "−";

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

test.describe("trackside workstation", () => {
  test("unconnected state when backend disabled", async ({ page }) => {
    await mockTrackside(page, { disabled: true });
    await page.goto("/trackside");
    await expect(page.getByText("Nothing on this page is sample data.")).toBeVisible();
    await expect(page.getByText(/private service that runs on the project owner's own computer/)).toBeVisible();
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
    await expect(page.getByTestId("announcer")).toHaveText("The private Trackside data service is not connected.");
  });

  test("synthetic label visible with fixture", async ({ page }) => {
    await mockTrackside(page);
    await page.goto("/trackside");
    await loaded(page);
    const label = page.getByTestId("synthetic-label");
    await expect(label).toBeVisible();
    await expect(label).toHaveText("Synthetic development data");
    await page.getByRole("radio", { name: "Free comparison" }).click();
    await expect(label).toBeVisible();
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("Trackside");
  });

  test("official battle A renders identities, timing and deltas matching fixture", async ({ page }) => {
    const mock = await mockTrackside(page);
    await page.goto("/trackside");
    await loaded(page);

    // Selectors reflect the session and the default battle.
    await expect(page.getByLabel("Season", { exact: true })).toHaveValue("2026");
    await expect(page.getByLabel("Session", { exact: true })).toHaveValue("Q");
    await expect(page.getByLabel("Session", { exact: true })).toContainText("Qualifying");
    await expect(page.getByLabel("Battle", { exact: true })).toHaveValue("A");
    await expect(page.getByLabel("Battle", { exact: true }).locator("option:checked")).toHaveText("A · Pole, P1 vs P2 (Q3)");

    // Identities: name from the session record, number typographic, mirrored role B.
    const a = page.locator('section[data-role="A"]');
    const b = page.locator('section[data-role="B"]');
    await expect(a.getByRole("heading", { name: /Role A: Test Driver A, Fixture Team A, number 91, lap 8/ })).toBeAttached();
    await expect(b.getByRole("heading", { name: /Role B: Test Driver B, Fixture Team B, number 92, lap 8/ })).toBeAttached();
    await expect(a.getByText("91", { exact: true })).toBeVisible();
    await expect(b.getByText("92", { exact: true })).toBeVisible();
    await expect(a.getByText("TSA", { exact: true })).toBeVisible();
    await expect(a.getByText("Fixture Team A", { exact: true })).toBeVisible();
    await expect(a.locator("img")).toHaveCount(0);
    await expect(b.locator("img")).toHaveCount(0);
    if ((page.viewportSize()?.width ?? 0) >= 768) {
      expect(await b.evaluate((el) => getComputedStyle(el).textAlign)).toBe("right");
      expect(await a.evaluate((el) => getComputedStyle(el).textAlign)).not.toBe("right");
    }
    // Unknown teams share one colour, so role B is dashed and outlined; role A is solid.
    await expect(a.locator("svg line[stroke-dasharray]")).toHaveCount(0);
    expect(await b.locator("svg line[stroke-dasharray]").count()).toBeGreaterThan(0);

    // Timing: values, ranks, signed differences (A minus B, U+2212 minus).
    const table = timingTable(page);
    const lap = table.getByRole("row", { name: /^Lap/ });
    await expect(lap.getByRole("cell").nth(0)).toContainText("9.600");
    await expect(lap.getByRole("cell").nth(1)).toContainText(`${MINUS}1.600`);
    await expect(lap.getByRole("cell").nth(2)).toContainText("11.200");
    const sectors: Array<[string, string, string, string]> = [
      ["S1", "3.000", "0.000", "3.000"],
      ["S2", "3.000", "0.000", "3.000"],
      ["S3", "3.600", `${MINUS}1.600`, "5.200"],
    ];
    for (const [name, va, delta, vb] of sectors) {
      const row = table.getByRole("row", { name: new RegExp(`^${name}`) });
      await expect(row.getByRole("cell").nth(0)).toContainText(va);
      await expect(row.getByRole("cell").nth(1)).toHaveText(delta);
      await expect(row.getByRole("cell").nth(2)).toContainText(vb);
    }
    await expect(table.getByRole("columnheader", { name: /TSA/ })).toContainText("P1");
    await expect(table.getByRole("columnheader", { name: /TSB/ })).toContainText("P2");
    await expect(table.getByText("A faster")).toBeVisible();

    // Provenance: eight provider-reported values, each with an accessible description.
    await expect(table.locator('[data-source="provider_reported"]')).toHaveCount(8);
    await expect(table.locator('[data-source="fia_verified"]')).toHaveCount(0);
    await expect(lap.getByRole("cell").nth(0)).toContainText("Provider reported, not FIA verified");
    await expect(page.getByText("Limited", { exact: true }).first()).toBeVisible();

    // The browser asked only for relative API paths and never computed a difference itself.
    expect(mock.calls.every((c) => !c.includes("http"))).toBe(true);
    await expect(page.getByTestId("announcer")).toHaveText("Comparison ready.");
  });

  test("lap overview, identity colours and logos from the registry", async ({ page }) => {
    await mockTrackside(page, { transform: (f) => withLapContext(withRealTeams(f)) });
    await page.goto("/trackside");
    await loaded(page);

    const driverA = { driver_id: "x", car_number: "91", code: "TSA", name: "Max Verstappen", team: "Red Bull Racing" };
    const driverB = { driver_id: "y", car_number: "92", code: "TSB", name: "Lando Norris", team: "McLaren" };
    const idA = resolveIdentity(2025, driverA, { sessionId: "2026_Synthetic_Grand_Prix" });
    const idB = resolveIdentity(2025, driverB, { sessionId: "2026_Synthetic_Grand_Prix" });

    const a = page.locator('section[data-role="A"]');
    const b = page.locator('section[data-role="B"]');
    await expect(a.getByText("Max", { exact: true })).toBeVisible();
    await expect(a.getByText("Verstappen", { exact: true })).toBeVisible();
    await expect(a.getByText("Red Bull Racing", { exact: true })).toBeVisible();
    await expect(a.getByText("91", { exact: true })).toHaveCSS("color", rgb(idA.identityColour));
    await expect(b.getByText("92", { exact: true })).toHaveCSS("color", rgb(idB.identityColour));

    // A logo sits on a porcelain plate with the registry's alt text; no plate when there is none.
    expect(idA.constructor?.logo ?? null).toBeNull();
    expect(idB.constructor?.logo).toBeTruthy();
    await expect(a.locator("img")).toHaveCount(0);
    const logo = b.locator("img");
    await expect(logo).toHaveCount(1);
    await expect(logo).toHaveAttribute("alt", idB.constructor!.logo!.alt);
    await expect(logo).toHaveAttribute("src", idB.constructor!.logo!.src);
    await expect(b.getByText("McLaren", { exact: true })).toBeVisible();

    // Lap overview: backend differences, tyre, lap, track status and notes, and the car-feed speed.
    const overview = page.locator('[data-slot="overview"]');
    await expect(overview.getByRole("row", { name: /^Lap\b/ }).first()).toContainText(`${MINUS}1.600`);
    const facts = overview.getByRole("table", { name: /Lap context recorded by the provider/ });
    await expect(facts.getByRole("row", { name: /Tyre/ })).toContainText("Soft, 3 laps");
    await expect(facts.getByRole("row", { name: /Tyre/ })).toContainText("Medium, 1 lap");
    await expect(facts.getByRole("row", { name: /Lap, segment/ })).toContainText("8 · Q3");
    await expect(facts.getByRole("row", { name: /Track status/ })).toContainText("1");
    await expect(facts.getByRole("row", { name: /Flag notes/ })).toContainText("None reported");
    await expect(facts.getByRole("row", { name: /Flag notes/ })).toContainText("Yellow flag in sector 2");
    await expect(facts.getByRole("row", { name: /Conditions/ })).toContainText("Track temperature 31 C");
    // Role A's speed coverage spans the whole lap; role B's has gaps, so it stays Unavailable.
    const speed = facts.getByRole("row", { name: /Highest sampled speed \(car feed\)/ });
    await expect(speed).toContainText("270 km/h");
    await expect(speed).toContainText("Unavailable");
  });

  test("rejected battle", async ({ page }) => {
    await mockTrackside(page);
    await page.goto("/trackside");
    await loaded(page);

    const battle = page.getByLabel("Battle", { exact: true });
    await expect(battle.locator('option[value="B"]')).toHaveText("B · Q3 advancement (Q2) · not comparable");
    await battle.selectOption("B");

    const board = page.locator('section[data-state="rejected"]');
    await expect(board).toBeVisible();
    await expect(board).toContainText("Not comparable");
    await expect(board).toContainText("Synthetic unusable qualifying battle.");
    await expect(timingTable(page)).toHaveCount(0);
    await expect(page.locator('section[data-role="A"]')).toContainText("No lap pair for this battle.");
    await expect(page.locator('[data-slot="circuit"] [data-status="unavailable"]')).toBeVisible();
    await expect(page.getByTestId("announcer")).toContainText("This battle cannot be compared.");
    // Rejected battles stay selectable; going back to A restores the comparison.
    await battle.selectOption("A");
    await loaded(page);
  });

  test("free comparison and swap reverse signed deltas", async ({ page }) => {
    await mockTrackside(page, { transform: withLapContext });
    await page.goto("/trackside");
    await loaded(page);
    const lap = timingTable(page).getByRole("row", { name: /^Lap/ });
    await expect(lap.getByRole("cell").nth(1)).toContainText(`${MINUS}1.600`);

    await page.getByRole("radio", { name: "Free comparison" }).click();
    await expect(page.getByRole("radio", { name: "Free comparison" })).toHaveAttribute("aria-checked", "true");
    await expect(page.getByLabel("Battle", { exact: true })).toHaveCount(0);
    const driverA = page.getByLabel("Driver A", { exact: true });
    const lapA = page.getByLabel("Lap A", { exact: true });
    const driverB = page.getByLabel("Driver B", { exact: true });
    const lapB = page.getByLabel("Lap B", { exact: true });
    await expect(driverA).toContainText("TSA · Test Driver A");
    await expect(driverB).toContainText("TSB · Test Driver B");
    await expect(lapA.locator("option:checked")).toHaveText("Lap 8 · 9.600 · Soft, 3 laps");
    await expect(lapB.locator("option:checked")).toHaveText("Lap 8 · 11.200 · Medium, 1 lap");
    await expect(page).toHaveURL(/mode=free/);
    await expect(page).toHaveURL(/lapA=/);

    // Laps are grouped by segment; an unselectable lap is disabled and says why.
    await expect(lapA.locator("optgroup")).toHaveCount(3);
    expect(await lapA.locator("optgroup").evaluateAll((els) => els.map((e) => e.getAttribute("label")))).toEqual(["Q1", "Q2", "Q3"]);
    const deleted = lapA.locator("option", { hasText: "Lap 6" });
    await expect(deleted).toBeDisabled();
    await expect(deleted).toHaveText("Lap 6 · 10.100 · Soft, 3 laps · not selectable: Lap time deleted for track limits");

    // The two drivers must differ.
    await expect(driverB.locator("option", { hasText: "TSA" })).toBeDisabled();
    await expect(driverA.locator("option", { hasText: "TSB" })).toBeDisabled();

    // Swap reverses the roles and the sign of every difference.
    await page.getByRole("button", { name: /Swap/ }).click();
    await expect(lap.getByRole("cell").nth(1)).toContainText("+1.600", { timeout: 10_000 });
    await expect(lap.getByRole("cell").nth(0)).toContainText("11.200");
    await expect(lap.getByRole("cell").nth(2)).toContainText("9.600");
    await expect(page.getByRole("heading", { name: /Role A: Test Driver B/ })).toBeAttached();
    await expect(page.getByRole("heading", { name: /Role B: Test Driver A/ })).toBeAttached();
    await expect(driverA).toContainText("TSB · Test Driver B");
    const s3 = timingTable(page).getByRole("row", { name: /^S3/ });
    await expect(s3.getByRole("cell").nth(1)).toHaveText("+1.600");
    await expect(timingTable(page).getByText("B faster")).toBeVisible();

    // And back to the official battle.
    await page.getByRole("radio", { name: "Official battle" }).click();
    await expect(page.getByLabel("Battle", { exact: true })).toHaveValue("A");
    await expect(lap.getByRole("cell").nth(1)).toContainText(`${MINUS}1.600`);
  });

  test("progressive panes", async ({ page }) => {
    await mockTrackside(page, { asJobs: true, latencyMs: 40 });
    await page.goto("/trackside");

    const circuit = page.locator('[data-slot="circuit"] [data-status]');
    const announcer = page.getByTestId("announcer");
    // Timing arrives first; the circuit reference is still being prepared, with its stage message.
    await expect(timingTable(page)).toBeVisible();
    await expect(circuit).toHaveAttribute("data-status", "loading");
    await expect(circuit).toContainText("Preparing the circuit reference.");
    await expect(announcer).toHaveText("Preparing the circuit reference.");
    await expect(page.locator('[data-slot="telemetry"] [data-status]')).toHaveAttribute("data-status", "loading");
    // Then each pane settles as its part becomes ready.
    await expect(circuit).toHaveAttribute("data-status", "ready", { timeout: 15_000 });
    await expect(page.locator('[data-slot="telemetry"] [data-status]')).toHaveAttribute("data-status", "ready", { timeout: 15_000 });
    await expect(announcer).toHaveText("Comparison ready.", { timeout: 15_000 });
    // The inspector waits for a corner to be chosen.
    await expect(page.locator('[data-slot="inspector"] [data-status="idle"]')).toContainText("Select a corner");
  });

  test("retryable error then retry", async ({ page }) => {
    await mockTrackside(page, { failOnce: ["sessions/2026_Synthetic_Grand_Prix/comparison"] });
    await page.goto("/trackside");

    const board = page.locator('section[data-state="error"]');
    await expect(board).toBeVisible();
    await expect(board).toContainText("Synthetic temporary provider failure.");
    await expect(page.getByTestId("announcer")).toContainText("Synthetic temporary provider failure.");
    await board.getByRole("button", { name: "Retry" }).click();
    await loaded(page);
    await expect(timingTable(page).getByRole("row", { name: /^Lap/ }).getByRole("cell").nth(1)).toContainText(`${MINUS}1.600`);
    await expect(page.locator('section[data-state="error"]')).toHaveCount(0);
  });

  test("keyboard reaches every selector in order with visible unobscured focus", async ({ page }) => {
    await mockTrackside(page);
    await page.goto("/trackside");
    await loaded(page);
    await expect(page.getByLabel("Battle", { exact: true })).toBeEnabled();

    const header = await page.getByRole("banner").boundingBox();
    async function focused() {
      return page.evaluate(() => {
        const el = document.activeElement as HTMLElement;
        const r = el.getBoundingClientRect();
        const cs = getComputedStyle(el);
        const at = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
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
        expect(f.top).toBeGreaterThanOrEqual((header?.y ?? 0) + (header?.height ?? 0));
      }
    }

    // Official battle: the mode switch is one tab stop, then the four selectors in visual order.
    await page.locator("#main").focus();
    await expectOrder(["Official battle", "Season", "Grand Prix", "Session", "Battle"]);

    // Arrow keys move through the radio group.
    await page.getByRole("radio", { name: "Official battle" }).focus();
    await page.keyboard.press("ArrowRight");
    await expect(page.getByRole("radio", { name: "Free comparison" })).toBeFocused();
    await expect(page.getByRole("radio", { name: "Free comparison" })).toHaveAttribute("aria-checked", "true");
    await expect(page.getByLabel("Driver A", { exact: true })).toBeVisible();

    // Free comparison: the four pair selectors, with the swap button between A and B.
    await expectOrder(["Season", "Grand Prix", "Session", "Driver A", "Lap A"]);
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
