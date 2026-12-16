// The pitch demo's screens as reference images (ADR-0035 §13; web-screens.md, demo steps): a screen
// for each of the six steps, and the audit sheet that prints the record, each in light, dark,
// reduced motion, Hindi and print. Run with `npm run e2e:snapshots`; after a change that is meant to
// show, `npm run e2e:snapshots -- --update-snapshots`, then look at every image that changed.
import { expect, test, type Page } from '@playwright/test';

const fingerprint = '0604685d984d94b44870bea051662d5c981671e220f8073eae5ab3c26543b5f7';

// Each screen as the demo shows it, opened and waited for until what it shows is there, so no
// image catches a screen still loading. The page content is in English in Hindi too (only the shell,
// the composer and a few controls are translated so far), which the waits rely on.
const screens: { name: string; open: (page: Page) => Promise<void> }[] = [
  {
    name: 'sovereignty', // step 1
    async open(page) {
      await page.goto('/sovereignty');
      await expect(page.getByRole('region', { name: 'Sovereignty view' })).toContainText(
        'Canary blocked',
      );
    },
  },
  {
    name: 'assessment', // step 2
    async open(page) {
      await page.goto('/runs/run-0142/assessment');
      await expect(page.getByRole('region', { name: 'Duration in minutes' })).toContainText(
        'minutes = 42 s ÷ 60 s/min',
      );
    },
  },
  {
    name: 'packs', // step 3
    async open(page) {
      await page.goto('/packs');
      await expect(page.getByRole('button', { name: 'Activate Batch checks' })).toBeVisible();
    },
  },
  {
    name: 'gate', // step 4
    async open(page) {
      // The run plays at the demo's pace, about fifteen seconds to the gate.
      test.slow();
      await page.goto('/c/c-0143');
      // The composer by its place, the main area's one text box: its name is translated.
      const message = page.getByRole('main').getByRole('textbox');
      await message.fill('Is the batch size within the limit?');
      await message.press('Enter');
      await expect(
        page
          .getByRole('region', { name: 'Review before release' })
          .getByText('This needs a higher role: Approver (Admin).'),
      ).toBeVisible({ timeout: 45_000 });
    },
  },
  {
    name: 'verify', // step 5
    async open(page) {
      await page.goto(`/verify/${fingerprint}?at=1042`);
      await expect(
        page.getByRole('heading', { level: 1, name: 'Released, unchanged' }),
      ).toBeVisible();
    },
  },
  {
    name: 'studio', // step 6
    async open(page) {
      // Pack Studio is for Pack Authors: as in step 6, the demo's person becomes one first, and goes
      // there through the shell, as loading an address would reset the demo's data.
      await page.goto('/admin/users/access');
      await page.getByRole('button', { name: 'Edit roles for Asha Rao' }).click();
      await page.getByRole('checkbox', { name: 'Pack Author' }).click();
      await page.getByRole('button', { name: 'Save roles' }).click();
      await page.getByRole('navigation').locator('a[href$="/packs"]').click();
      await page.getByRole('link', { name: 'Pack Studio' }).click();
      await expect(
        page.getByRole('button', { name: 'Start a draft of Core from version 1.0.0' }),
      ).toBeVisible();
    },
  },
  {
    name: 'audit', // the record, as it prints
    async open(page) {
      await page.goto('/runs/run-0142/audit');
      await expect(
        page
          .getByRole('article', { name: 'Audit sheet' })
          .getByRole('img', { name: "QR code for this record's verification page" }),
      ).toBeVisible();
    },
  },
];

// The app scrolls inside its own frame, so a picture of the page stops at the window's height. The
// window grows until nothing in it scrolls, so each image holds the whole screen.
async function fitWindow(page: Page) {
  const size = page.viewportSize();
  if (!size) return;
  for (let tries = 0; tries < 3; tries++) {
    const hidden = await page.evaluate(() =>
      Array.from(document.querySelectorAll('*')).reduce((most, element) => {
        const scrolls = ['auto', 'scroll'].includes(getComputedStyle(element).overflowY);
        return scrolls ? Math.max(most, element.scrollHeight - element.clientHeight) : most;
      }, 0),
    );
    if (hidden <= 0) return;
    size.height += hidden;
    await page.setViewportSize(size);
  }
}

const modes = [
  { name: 'light', theme: 'light', locale: 'en' },
  { name: 'dark', theme: 'dark', locale: 'en' },
  { name: 'reduced-motion', theme: 'light', locale: 'en', reducedMotion: 'reduce' as const },
  { name: 'hindi', theme: 'light', locale: 'hi' },
  { name: 'print', theme: 'light', locale: 'en', media: 'print' as const },
];

for (const mode of modes)
  for (const screen of screens)
    test(`${screen.name} in ${mode.name}`, async ({ page }) => {
      // The same moment every time, so times and ages on the screens don't move.
      await page.clock.setFixedTime(new Date('2026-12-10T10:00:00+05:30'));
      await page.addInitScript(
        ({ theme, locale }) => {
          localStorage.setItem('4ce.theme', theme);
          localStorage.setItem('4ce.locale', locale);
        },
        { theme: mode.theme, locale: mode.locale },
      );
      await page.emulateMedia({
        reducedMotion: mode.reducedMotion ?? null,
        media: mode.media ?? null,
      });
      await screen.open(page);
      await page.evaluate(async () => {
        await document.fonts.ready;
      });
      await fitWindow(page);
      await expect(page).toHaveScreenshot(`${screen.name}-${mode.name}.png`);
    });
