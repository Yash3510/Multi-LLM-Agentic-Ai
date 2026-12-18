import { defineConfig, devices } from '@playwright/test';

// The pitch demo's reference images (ADR-0035 §13): a set of its own, `npm run e2e:snapshots`, kept
// out of `npm run e2e` and `just check` (owner, 2026-12-10). The images are macOS's, named by
// platform and stored through Git LFS; Linux's and Windows's wait for a CI job a person adds.
// Its own port, and never a server already running, so every image comes from this checkout's build.
const port = 4313;

export default defineConfig({
  testDir: 'snapshots',
  // The repository's folder names are kebab-case, which Playwright's own `<file>.spec.ts-snapshots`
  // folder is not, so the images sit in `snapshots/images/`, named by screen, mode and platform.
  snapshotPathTemplate: '{testDir}/images/{arg}{-projectName}{-platform}{ext}',
  forbidOnly: !!process.env.CI,
  use: {
    ...devices['Desktop Chrome'],
    viewport: { width: 1440, height: 900 },
    // The same language tags and clock zone on every machine, so dates and numbers draw alike.
    locale: 'en-IN',
    timezoneId: 'Asia/Kolkata',
    baseURL: `http://localhost:${port}`,
  },
  projects: [{ name: 'desktop' }],
  webServer: {
    command: `npm run build && npm run preview -- --port ${port} --strictPort`,
    env: { VITE_4CE_DEMO: '1' },
    port,
    reuseExistingServer: false,
  },
});
