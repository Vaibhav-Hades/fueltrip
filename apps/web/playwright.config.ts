import { defineConfig, devices } from "@playwright/test";
import path from "node:path";

// End-to-end tests run the real frontend against the real FastAPI backend, using the PostGIS *test* database
// seeded with TEST-ONLY fixtures and fixture routing/geocoding providers (no public services needed).
const repo = path.resolve(__dirname, "../..");
const API_PORT = 8010;
const WEB_PORT = 3010;

export default defineConfig({
  testDir: "tests/e2e",
  timeout: 60_000,
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [["list"], ["html", { open: "never" }]],
  globalSetup: "./tests/e2e/global-setup.ts",
  use: {
    baseURL: `http://localhost:${WEB_PORT}`,
    trace: "retain-on-failure",
    locale: "en-IN",
    timezoneId: "Asia/Kolkata",
  },
  projects: [
    { name: "mobile-chrome", use: { ...devices["Pixel 7"] } },
  ],
  webServer: [
    {
      command: `uv run uvicorn fueltrip_api.main:app --port ${API_PORT}`,
      cwd: repo,
      url: `http://localhost:${API_PORT}/api/v1/health`,
      reuseExistingServer: false,
      timeout: 120_000,
      env: {
        FUELTRIP_APP_ENV: "test",
        FUELTRIP_DATABASE_URL: process.env.FUELTRIP_TEST_DATABASE_URL ?? "postgresql+psycopg://fueltrip:fueltrip@localhost:55432/fueltrip_test",
        FUELTRIP_ALLOW_TEST_FIXTURES: "true",
        FUELTRIP_ROUTING_PROVIDER: "fixture",
        FUELTRIP_GEOCODING_PROVIDER: "fixture",
        FUELTRIP_RATE_LIMIT_PER_MINUTE: "0",
        FUELTRIP_CORS_ORIGINS: `http://localhost:${WEB_PORT}`,
      },
    },
    {
      command: `pnpm exec next dev -p ${WEB_PORT}`,
      url: `http://localhost:${WEB_PORT}`,
      reuseExistingServer: false,
      timeout: 180_000,
      env: { NEXT_PUBLIC_API_BASE: `http://localhost:${API_PORT}`, NEXT_PUBLIC_TILE_URL: "http://localhost:9/{z}/{x}/{y}.png" },
    },
  ],
});
