// An account with no role gets no app (web-screens.md, /waiting): against a real 4CE server, it
// signs in to the waiting page, stays there wherever it goes, and signs out.
import { expect, test } from '@playwright/test';
import { ACCOUNTS } from './account';

const [, , alan] = ACCOUNTS;
// The stored run's release, as in verify-signed-out.spec.ts.
const release = '/verify/0604685d984d94b44870bea051662d5c981671e220f8073eae5ab3c26543b5f7?at=1042';

// As in sign-in.spec.ts: the dev server compiles the app's modules on the first page it serves,
// which on the Windows CI runner takes longer than an assertion's 5 s.
test.beforeAll(async ({ browser }) => {
  const page = await browser.newPage();
  await page.goto(release);
  await page.getByRole('heading', { level: 1 }).waitFor();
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

  // The verification page is open to anyone, so it opens: with no app around it, and no more on it
  // than someone signed out gets, though with no offer to sign in.
  await page.goto(release);
  await expect(page.getByRole('heading', { level: 1, name: 'Released, unchanged' })).toBeVisible();
  await expect(page.getByRole('button', { name: /^User menu:/ })).toHaveCount(0);
  await expect(page.getByRole('link', { name: 'run-0142' })).toHaveCount(0);
  await expect(page.getByRole('link', { name: 'Sign in' })).toHaveCount(0);

  await page.goto('/ledger');
  await expect(page).toHaveURL(/\/waiting$/);

  await page.getByRole('button', { name: 'Sign out' }).click();
  await expect(page).toHaveURL(/\/auth$/);
  await page.goto('/waiting');
  await expect(page).toHaveURL(/\/auth$/);
});
