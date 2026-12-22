import { defineConfig, devices } from "@playwright/test";

/** Runs the real frontend against the real backend on a throwaway database (see e2e/start-backend.mjs). */
export default defineConfig({
  testDir: "./e2e", workers: 6, timeout: 30_000, retries: 0, reporter: [["list"]],
  use: { baseURL: "http://localhost:3000", trace: "retain-on-failure", ...devices["Desktop Chrome"], channel: "chrome", viewport: { width: 1440, height: 900 }, contextOptions: { reducedMotion: "reduce" } },
  projects: [
    { name: "sign-in", testMatch: /sign-in\.setup\.ts/ },
    { name: "read-only", fullyParallel: true, testMatch: /(contract|layout|browse|account)\.spec\.ts/, dependencies: ["sign-in"], use: { storageState: ".e2e/signed-in.json" } },
    // These change data, so they run after the read-only checks and one at a time.
    { name: "mutating", workers: 1, testMatch: /journey\.spec\.ts/, dependencies: ["read-only"], use: { storageState: ".e2e/signed-in.json" } },
  ],
  webServer: [
    { command: "node e2e/start-backend.mjs", url: "http://localhost:8099/ready", timeout: 90_000, reuseExistingServer: false, gracefulShutdown: { signal: "SIGTERM", timeout: 5000 } },
    { command: "npx vite build --outDir .e2e-dist --emptyOutDir && npx vite preview --outDir .e2e-dist --port 3000", url: "http://localhost:3000", timeout: 90_000, reuseExistingServer: false, env: { VITE_API_BASE_URL: "http://localhost:8099" } },
  ],
});
