// First-run setup needs a server with no account yet: e2e/server.ts on port 4315, behind the dev
// server on 4314, with its setup code in SETUP_CODE_FILE.
import { readFileSync } from 'node:fs';
import { expect, test } from '@playwright/test';
import { ACCOUNTS, SETUP_CODE_FILE } from './account';

// Four groups of four characters of Crockford's base32, which has no I, L, O or U (core/identity).
const SETUP_CODE = /^[0-9A-HJKMNP-TV-Z]{4}(-[0-9A-HJKMNP-TV-Z]{4}){3}$/;
const setupCode = () => readFileSync(SETUP_CODE_FILE, 'utf8').trim();
// This server has no accounts, so these details are free for its first one.
const [ada] = ACCOUNTS;

// In order: the server has no account until a test here makes it.
test.describe.configure({ mode: 'serial' });

// As in sign-in.spec.ts: the dev server compiles the app's modules on the first page it serves,
// which on the Windows CI runner takes longer than an assertion's 5 s.
test.beforeAll(async ({ browser }) => {
  const page = await browser.newPage();
  await page.goto('/auth');
  await page.getByLabel('Password', { exact: true }).waitFor();
  await page.close();
});

test('the server starts with no account and leaves its setup code in a file', async ({
  request,
}) => {
  // A true or false check, so a failure never prints what the file holds.
  expect(SETUP_CODE.test(setupCode()), 'the file holds a setup code').toBe(true);
  // Asked through the dev server, so this also shows that its app talks to the empty server.
  const setup = await request.get('/api/setup');
  expect(await setup.json()).toMatchObject({ first_account: true });
});

test('a wrong setup code says so, and the right one makes the admin', async ({ page }) => {
  await page.goto('/auth');
  const field = page.getByLabel('Setup code');
  const password = page.getByLabel('Password', { exact: true });
  const create = page.getByRole('button', { name: 'Create admin account' });
  await expect(field).toBeFocused();
  // Well formed, and not the server's but for a one in 32 to the 16th chance.
  await field.fill('0000-0000-0000-0000');
  await page.getByLabel('Name').fill(ada.name);
  await page.getByLabel('Email').fill(ada.email);
  await password.fill(ada.password);
  await create.click();
  await expect(page.getByRole('alert')).toHaveText(
    "That setup code is wrong. Copy it again from the server's console.",
  );
  await expect(field).toHaveAttribute('aria-invalid', 'true');

  await field.fill(setupCode());
  await password.fill(ada.password);
  await create.click();
  await page.getByRole('button', { name: `User menu: ${ada.name}` }).click();
  await expect(page.getByRole('menuitem', { name: 'Admin Panel' })).toBeVisible();

  await page.getByRole('menuitem', { name: 'Sign Out' }).click();
  await expect(page).toHaveURL(/\/auth$/);
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Sign in to 4CE' })).toBeVisible();
  await expect(field).toHaveCount(0);
});
