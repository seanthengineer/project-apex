import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

// Unit tests live next to their modules under lib/. Playwright specs in tests/ are not collected.
export default defineConfig({
  resolve: {
    alias: { "@": fileURLToPath(new URL(".", import.meta.url)) },
  },
  test: {
    environment: "node",
    include: ["lib/**/*.test.ts", "components/**/*.test.ts"],
  },
});
