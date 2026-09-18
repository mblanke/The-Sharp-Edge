import { defineConfig, devices } from '@playwright/test';

// Full-stack e2e: sqlite-seeded FastAPI (api/scripts/e2e_server.py) + built web app.
export default defineConfig({
  testDir: 'e2e',
  snapshotPathTemplate: 'e2e/__screenshots__/{arg}{ext}',
  timeout: 30_000,
  retries: process.env.CI ? 2 : 0,
  // One worker, deliberately. Every project shares the *same* seeded FastAPI process
  // and its one sqlite file, so specs that write — settings, the plan, a new version —
  // race each other across workers. Run in parallel it failed a different spec on each
  // of two runs and none serially. 36 s serial is a fair price for a suite that is
  // about to run in CI for the first time, where a flaky debut gets a job switched off.
  workers: 1,
  use: {
    baseURL: 'http://127.0.0.1:4173',
    trace: 'retain-on-failure'
  },
  projects: [
    {
      name: 'iphone',
      use: { ...devices['iPhone 13'] },
      testIgnore: ['**/offline.spec.ts', '**/ipad.spec.ts', '**/design.spec.ts']
    },
    {
      name: 'ipad',
      use: { ...devices['iPad (gen 7) landscape'] },
      testIgnore: ['**/offline.spec.ts', '**/ipad.spec.ts', '**/design.spec.ts']
    },
    // the counter iPad with a keyboard: 1180 × 820 is an 11" in landscape, the width
    // where the recipe and cook pages lay out in two columns
    {
      name: 'ipad-landscape',
      use: { ...devices['iPad (gen 7) landscape'], viewport: { width: 1180, height: 820 } },
      testMatch: ['**/ipad.spec.ts', '**/design.spec.ts']
    },
    // service workers + setOffline are only reliable in chromium
    { name: 'offline', use: { ...devices['Desktop Chrome'] }, testMatch: '**/offline.spec.ts' }
  ],
  webServer: [
    {
      command: 'uv run --extra dev python scripts/e2e_server.py',
      cwd: '../api',
      url: 'http://127.0.0.1:8001/api/v1/healthz',
      reuseExistingServer: !process.env.CI,
      timeout: 60_000
    },
    {
      // --host 127.0.0.1: newer Node resolves `localhost` to ::1, which the url probe never reaches
      command: 'npm run build && npm run preview -- --host 127.0.0.1 --port 4173 --strictPort',
      url: 'http://127.0.0.1:4173',
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
      env: { API_URL: 'http://127.0.0.1:8001', API_TOKEN: 'e2e-token' }
    }
  ]
});
