// A session that ends under an open screen (web-screens.md, sign-in), against a real 4CE server:
// signed out in another tab, the next change goes to sign-in, and signing in returns to the screen.
import { expect, type Page, test } from '@playwright/test';
import { ACCOUNTS } from './account';

const [ada, , alan] = ACCOUNTS;
const access = /\/admin\/users\/access$/;
const signInFirst = /\/auth\?return=%2Fadmin%2Fusers%2Faccess$/;

async function signIn(page: Page) {
  await page.getByLabel('Email').fill(ada.email);
  await page.getByLabel('Password', { exact: true }).fill(ada.password);
  await page.getByRole('button', { name: 'Sign in' }).click();
}

// As in sign-in.spec.ts: the dev server compiles the app's modules on the first page it serves,
// which on the Windows CI runner takes longer than an assertion's 5 s. The tab is asked for too.
test.beforeAll(async ({ browser }) => {
  const page = await browser.newPage();
  await page.goto('/admin/users/access');
  await page.getByRole('button', { name: 'Sign in' }).waitFor();
  await page.close();
});

test('a change after signing out elsewhere goes to sign-in and back', async ({ page, context }) => {
  await page.goto('/admin/users/access');
  await expect(page).toHaveURL(signInFirst);
  await signIn(page);
  await expect(page).toHaveURL(access);
  // The waiting account of the tests' server: the refused save leaves it waiting.
  const row = page.getByRole('row', { name: new RegExp(`^${alan.name}`) });
  await expect(row).toContainText('Waiting for approval');

  // Another tab of the same browser signs out, which ends this session on the server.
  const other = await context.newPage();
  await other.goto('/');
  await other.getByRole('button', { name: `User menu: ${ada.name}` }).click();
  await other.getByRole('menuitem', { name: 'Sign Out' }).click();
  await expect(other).toHaveURL(/\/auth$/);

  await page.getByRole('button', { name: `Edit roles for ${alan.name}` }).click();
  await page.getByRole('checkbox', { name: 'Viewer', exact: true }).click();
  await page.getByRole('button', { name: 'Save roles' }).click();
  await expect(page).toHaveURL(signInFirst);

  await signIn(page);
  await expect(page).toHaveURL(access);
  await expect(row).toContainText('Waiting for approval');
});
