// First-run setup needs a server with no account yet: e2e/server.ts on port 4315, behind the dev
// server on 4314, with its setup code in SETUP_CODE_FILE. The Admin made here then turns the
// server's sign-up switch, so no other spec's sign-ups are closed under it.
import { readFileSync } from 'node:fs';
import { expect, type Page, test } from '@playwright/test';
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

/** The sign-in page as a signed-out visitor has it, and what the server told it. */
async function visit(page: Page) {
  const asked = page.waitForResponse('**/api/setup');
  await page.goto('/auth');
  return (await asked).json();
}

async function openAuthentication(page: Page) {
  await page.getByRole('button', { name: `User menu: ${ada.name}` }).click();
  await page.getByRole('menuitem', { name: 'Settings' }).click();
  const nav = page.getByRole('navigation', { name: 'Settings' });
  await nav.getByRole('radio', { name: 'Admin' }).click();
  await nav.getByRole('button', { name: 'Authentication' }).click();
}

/** Saves the Authentication panel and waits for the server to have taken the switch. */
async function save(page: Page) {
  const saved = page.waitForResponse(
    (response) => response.request().method() === 'PATCH' && response.ok(),
  );
  await page.getByRole('button', { name: 'Save' }).click();
  await saved;
}

test('the Admin turns sign-up off and on again', async ({ page, browser }) => {
  await page.goto('/auth');
  await page.getByLabel('Email').fill(ada.email);
  await page.getByLabel('Password', { exact: true }).fill(ada.password);
  await page.getByRole('button', { name: 'Sign in' }).click();
  await openAuthentication(page);
  const signUps = page.getByRole('switch', { name: 'New Sign Ups' });
  await expect(signUps).toBeChecked();
  await signUps.click();
  await save(page);

  const visitor = await browser.newPage();
  const offer = visitor.getByRole('button', { name: 'Create an account' });
  expect(await visit(visitor)).toMatchObject({ sign_up: false });
  await expect(offer).toHaveCount(0);

  // Read again from the server, not from what the form still holds.
  await page.reload();
  await openAuthentication(page);
  await expect(signUps).not.toBeChecked();
  await signUps.click();
  await save(page);
  expect(await visit(visitor)).toMatchObject({ sign_up: true });
  await expect(offer).toBeVisible();
  await visitor.close();
});
