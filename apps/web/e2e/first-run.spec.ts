// First-run setup needs a server with no account yet: e2e/server.ts on port 4315, behind the dev
// server on 4314, with its setup code in SETUP_CODE_FILE.
import { readFileSync } from 'node:fs';
import { expect, test } from '@playwright/test';
import { SETUP_CODE_FILE } from './account';

// Four groups of four characters of Crockford's base32, which has no I, L, O or U (core/identity).
const SETUP_CODE = /^[0-9A-HJKMNP-TV-Z]{4}(-[0-9A-HJKMNP-TV-Z]{4}){3}$/;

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
  const code = readFileSync(SETUP_CODE_FILE, 'utf8').trim();
  expect(SETUP_CODE.test(code), 'the file holds a setup code').toBe(true);
  // Asked through the dev server, so this also shows that its app talks to the empty server.
  const setup = await request.get('/api/setup');
  expect(await setup.json()).toMatchObject({ first_account: true });
});
