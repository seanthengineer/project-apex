import { defineConfig } from "@playwright/test";

/**
 * Smoke tests for routes, navigation and accessibility basics.
 * Uses the locally installed Google Chrome (channel "chrome"), so no
 * browser download is needed. Runs against a production build.
 */
const PORT = 3100;

export default defineConfig({
  testDir: "./tests",
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: 0,
  reporter: [["list"]],
  use: {
    baseURL: `http://localhost:${PORT}`,
    channel: "chrome",
    trace: "retain-on-failure",
  },
  projects: [
    { name: "desktop", use: { viewport: { width: 1440, height: 900 } } },
    {
      name: "mobile",
      use: { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true },
    },
  ],
  webServer: {
    command: `npm run build && npx next start -p ${PORT}`,
    url: `http://localhost:${PORT}`,
    // Never test a stale server: a leftover process on the port fails the
    // run instead of silently serving an older build.
    reuseExistingServer: false,
    timeout: 180_000,
    // The prototype lab (/lab) is served in production builds only when
    // APEX_LAB=1; the suite tests it, the deployed site never sets it.
    // APEX_TEST_SITE_ONLY=1 builds without the lab, as deployed, for the
    // production specs (home, smoke, research-lab, research-m01).
    env: { APEX_LAB: process.env.APEX_TEST_SITE_ONLY === "1" ? "0" : "1" },
  },
});
