// Approving an account (web-screens.md, /admin/users/access), against a real 4CE server: a new
// sign-up waits, an Admin gives it a role on the access roles tab, and it gets the app.
import { expect, test } from '@playwright/test';
import { ACCOUNTS } from './account';

const [ada] = ACCOUNTS;
const hedy = {
  name: 'Hedy Lamarr',
  email: 'hedy@example.com',
  password: 'a fifth horse battery staple',
};

// As in sign-in.spec.ts: the dev server compiles the app's modules on the first page it serves,
// which on the Windows CI runner takes longer than an assertion's 5 s. The tab is asked for too.
test.beforeAll(async ({ browser }) => {
  const page = await browser.newPage();
  await page.goto('/admin/users/access');
  await page.getByRole('button', { name: 'Sign in' }).waitFor();
  await page.close();
});

test('an Admin lets a new sign-up in by giving it a role', async ({ page, browser }) => {
  await page.goto('/auth');
  await page.getByRole('button', { name: 'Create an account' }).click();
  await page.getByLabel('Name').fill(hedy.name);
  await page.getByLabel('Email').fill(hedy.email);
  await page.getByLabel('Password', { exact: true }).fill(hedy.password);
  await page.getByRole('button', { name: 'Create account' }).click();
  const waiting = page.getByRole('heading', { name: 'Waiting for approval' });
  await expect(waiting).toBeVisible();

  // The Admin, in a browser of their own.
  const admins = await browser.newContext();
  const admin = await admins.newPage();
  await admin.goto('/auth');
  await admin.getByLabel('Email').fill(ada.email);
  await admin.getByLabel('Password', { exact: true }).fill(ada.password);
  await admin.getByRole('button', { name: 'Sign in' }).click();
  await expect(admin.getByRole('button', { name: `User menu: ${ada.name}` })).toBeVisible();
  await admin.goto('/admin/users/access');
  const row = admin.getByRole('row', { name: new RegExp(`^${hedy.name}`) });
  await expect(row).toContainText('Waiting for approval');
  await admin.getByRole('button', { name: `Edit roles for ${hedy.name}` }).click();
  await admin.getByRole('checkbox', { name: 'Viewer', exact: true }).click();
  await admin.getByRole('button', { name: 'Save roles' }).click();
  // The number is the server's ledger's, which the other tests on this server write to as well.
  await expect(admin.getByRole('status')).toHaveText(
    /^Hedy Lamarr's access roles are saved: ledger entry \d+ \(config\.change\)\.$/,
  );
  await expect(row).toContainText('Viewer');
  await admins.close();

  await page.getByRole('button', { name: 'Check again' }).click();
  await expect(page.getByRole('button', { name: `User menu: ${hedy.name}` })).toBeVisible();
  await expect(waiting).toHaveCount(0);
});
