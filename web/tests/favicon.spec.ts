import { expect, test } from "@playwright/test";

/**
 * Production favicon (M10 Stage 2, owner direction 4 December 2026): the A with
 * its arc on a transparent background, no plate. Files come from
 * `npm run favicon` (scripts/favicon.mjs).
 */

test("the page links the SVG favicon and the Apple touch icon", async ({ page }) => {
  await page.goto("/");
  const icon = page.locator('head link[rel="icon"][type="image/svg+xml"]');
  await expect(icon).toHaveCount(1);
  expect(await icon.getAttribute("href")).toMatch(/^\/icon\.svg/);
  const apple = page.locator('head link[rel="apple-touch-icon"]');
  await expect(apple).toHaveCount(1);
  expect(await apple.getAttribute("href")).toMatch(/^\/apple-icon\.png/);
});

test("icon.svg is transparent and adapts to the colour scheme", async ({ request }) => {
  const res = await request.get("/icon.svg");
  expect(res.ok()).toBe(true);
  const svg = await res.text();
  expect(svg).toContain("prefers-color-scheme:dark");
  // No plate: nothing but the arc, the terminal and the A is drawn.
  expect(svg).not.toMatch(/<rect|<circle|<image/);
  expect(svg.match(/<path /g)).toHaveLength(3);
});

test("favicon.ico is served as an icon with 16, 32 and 48 px images", async ({ request }) => {
  const res = await request.get("/favicon.ico");
  expect(res.ok()).toBe(true);
  const buf = await res.body();
  expect(buf.readUInt16LE(2)).toBe(1); // type: icon
  const n = buf.readUInt16LE(4);
  const sizes = Array.from({ length: n }, (_, i) => buf.readUInt8(6 + 16 * i));
  expect(sizes).toEqual([16, 32, 48]);
});
