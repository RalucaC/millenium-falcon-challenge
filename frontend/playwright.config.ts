import { defineConfig, devices } from '@playwright/test';

/**
 * End-to-end tests against the full stack: the built SSR server, its `/api/` proxy and Django.
 * By default the stack is started with Docker Compose (and reused if it is already running);
 * set E2E_BASE_URL to test a server that is already up instead (e.g. a deployment).
 */
const externalBaseUrl = process.env['E2E_BASE_URL'];
const baseURL = externalBaseUrl ?? 'http://localhost:4000';
const isCI = Boolean(process.env['CI']);

export default defineConfig({
  testDir: './e2e',
  // `.e2e.ts`, so the unit test runner (`src/**/*.spec.ts`) never picks these up.
  testMatch: '**/*.e2e.ts',
  fullyParallel: true,
  forbidOnly: isCI,
  retries: isCI ? 1 : 0,
  reporter: isCI ? [['github'], ['html', { open: 'never' }]] : 'list',
  use: {
    baseURL,
    trace: 'retain-on-failure',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: externalBaseUrl
    ? undefined
    : {
        command: 'docker compose up --build backend frontend',
        cwd: '..',
        url: `${baseURL}/healthz`,
        reuseExistingServer: !isCI,
        timeout: 5 * 60_000,
        // `docker compose up` stops the containers on SIGTERM.
        gracefulShutdown: { signal: 'SIGTERM', timeout: 30_000 },
      },
});
