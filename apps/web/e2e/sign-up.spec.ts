// A new account from the sign-in page, against a real 4CE server: the link shows, the server's
// refusal marks its field, and the new account waits for approval (web-screens.md, /waiting).
import { expect, test } from '@playwright/test';

// As in sign-in.spec.ts: the dev server compiles the app's modules on the first page it serves,
// which on the Windows CI runner takes longer than an assertion's 5 s.
test.beforeAll(async ({ browser }) => {
  const page = await browser.newPage();
  await page.goto('/auth');
  await page.getByRole('button', { name: 'Sign in' }).waitFor();
  await page.close();
});

test('signs up from the sign-in page and waits for approval', async ({ page }) => {
  await page.goto('/auth');
  await page.getByRole('button', { name: 'Create an account' }).click();
  await page.getByLabel('Name').fill('Katherine Johnson');
  await page.getByLabel('Email').fill('katherine@example.com');
  const password = page.getByLabel('Password', { exact: true });
  const create = page.getByRole('button', { name: 'Create account' });
  await password.fill('too short');
  await create.click();
  await expect(page.getByRole('alert')).toHaveText('A password needs 12 to 1024 characters.');
  await expect(password).toHaveAttribute('aria-invalid', 'true');

  await password.fill('a fourth horse battery staple');
  await create.click();
  await expect(page.getByRole('heading', { name: 'Waiting for approval' })).toBeVisible();
  await expect(page).toHaveURL(/\/waiting$/);

  await page.getByRole('button', { name: 'Sign out' }).click();
  await expect(page).toHaveURL(/\/auth$/);
});
