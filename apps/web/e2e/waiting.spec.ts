// An account with no role gets no app (web-screens.md, /waiting): against a real 4CE server, it
// signs in to the waiting page, stays there wherever it goes, and signs out.
import { expect, test } from '@playwright/test';
import { ACCOUNTS } from './account';

const [, , alan] = ACCOUNTS;

// As in sign-in.spec.ts: the dev server compiles the app's modules on the first page it serves,
// which on the Windows CI runner takes longer than an assertion's 5 s.
test.beforeAll(async ({ browser }) => {
  const page = await browser.newPage();
  await page.goto('/auth');
  await page.getByRole('button', { name: 'Sign in' }).waitFor();
  await page.close();
});

test('a waiting account gets the waiting page and nothing else', async ({ page }) => {
  await page.goto('/auth');
  await page.getByLabel('Email').fill(alan.email);
  await page.getByLabel('Password', { exact: true }).fill(alan.password);
  await page.getByRole('button', { name: 'Sign in' }).click();

  const heading = page.getByRole('heading', { name: 'Waiting for approval' });
  await expect(heading).toBeVisible();
  await expect(page).toHaveURL(/\/waiting$/);
  await expect(page.getByRole('button', { name: /^User menu:/ })).toHaveCount(0);

  await page.reload();
  await expect(heading).toBeVisible();
  // Nobody has approved it since, so checking again stays here.
  const asked = page.waitForResponse('**/api/auth/session');
  await page.getByRole('button', { name: 'Check again' }).click();
  await asked;
  await expect(heading).toBeVisible();

  await page.goto('/ledger');
  await expect(page).toHaveURL(/\/waiting$/);

  await page.getByRole('button', { name: 'Sign out' }).click();
  await expect(page).toHaveURL(/\/auth$/);
  await page.goto('/waiting');
  await expect(page).toHaveURL(/\/auth$/);
});
