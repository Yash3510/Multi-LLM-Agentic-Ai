import { defineConfig, devices } from '@playwright/test';
import { ACCOUNTS, SETUP_CODE_FILE } from './e2e/account';

const port = 4310;
// The sign-in, sign-up, waiting-page, approval, people, ended-session, model-list and collections
// tests, and the verification page signed out, run on the dev server, the build that signs in on the
// 4CE server (ADR-0046), which sends /api to a throwaway 4CE server.
const devPort = 4311;
const serverPort = 4312;
// First-run setup needs a server with no account, so it gets its own, behind its own dev server.
const firstRunPort = 4314;
const emptyServerPort = 4315;
const desktop = { ...devices['Desktop Chrome'], viewport: { width: 1440, height: 900 } };
const signIn =
  /(approve|knowledge-server|models|people-server|session-end|sign-in|sign-up|verify-signed-out|waiting)\.spec\.ts$/;
const firstRun = /first-run\.spec\.ts$/;

export default defineConfig({
  testDir: 'e2e',
  forbidOnly: !!process.env.CI,
  use: { baseURL: `http://localhost:${port}` },
  projects: [
    { name: 'desktop', testIgnore: [signIn, firstRun], use: desktop },
    {
      name: 'tablet',
      testIgnore: [signIn, firstRun],
      use: { ...devices['Desktop Chrome'], viewport: { width: 820, height: 1180 }, hasTouch: true },
    },
    {
      name: 'server',
      testMatch: signIn,
      use: { ...desktop, baseURL: `http://localhost:${devPort}` },
    },
    {
      name: 'first-run',
      testMatch: firstRun,
      use: { ...desktop, baseURL: `http://localhost:${firstRunPort}` },
    },
  ],
  webServer: [
    // Tests run against the production build, the same files 4ce-server serves.
    {
      // A demo build: until the 4CE API serves every screen the app runs on the fake data source,
      // which a plain production build refuses (src/lib/data/source.ts).
      // VITE_4CE_DEMO goes through env, not a VAR=value prefix, which cmd.exe on Windows can't run.
      command: `npm run build && npm run preview -- --port ${port} --strictPort`,
      env: { VITE_4CE_DEMO: '1' },
      port,
      reuseExistingServer: !process.env.CI,
    },
    {
      command: `node e2e/server.ts ${serverPort}`,
      env: { E2E_ACCOUNTS: JSON.stringify(ACCOUNTS) },
      url: `http://127.0.0.1:${serverPort}/api/health`,
      timeout: 120_000,
      reuseExistingServer: false,
    },
    {
      command: `npm run dev -- --port ${devPort} --strictPort`,
      env: { API_TARGET: `http://127.0.0.1:${serverPort}`, VITE_4CE_DEMO: '' },
      port: devPort,
      reuseExistingServer: false,
    },
    {
      command: `node e2e/server.ts ${emptyServerPort}`,
      env: { E2E_ACCOUNTS: '[]', E2E_SETUP_CODE_FILE: SETUP_CODE_FILE },
      url: `http://127.0.0.1:${emptyServerPort}/api/health`,
      timeout: 120_000,
      reuseExistingServer: false,
    },
    {
      command: `npm run dev -- --port ${firstRunPort} --strictPort`,
      env: { API_TARGET: `http://127.0.0.1:${emptyServerPort}`, VITE_4CE_DEMO: '' },
      port: firstRunPort,
      reuseExistingServer: false,
    },
  ],
});
