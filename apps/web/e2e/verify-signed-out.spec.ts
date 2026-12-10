// The verification page signed out, on the dev build, which takes its session from a real 4CE
// server (web-screens.md, /verify/[fingerprint], open question 4): anyone sees whether the release
// is in the ledger, unchanged, where and when; the run, its subject and its approver need signing in.
import { expect, test } from '@playwright/test';
import { ACCOUNTS } from './account';

const [ada] = ACCOUNTS;
// The stored run's release (e2e/verify.spec.ts), at its ledger entry.
const address = '/verify/0604685d984d94b44870bea051662d5c981671e220f8073eae5ab3c26543b5f7?at=1042';

// As in sign-in.spec.ts: the dev server compiles the page's modules on its first visit, which takes
// the Windows CI runner longer than an assertion's 5 s, so the hook loads it once first.
test.beforeAll(async ({ browser }) => {
  const page = await browser.newPage();
  await page.goto(address);
  await page.getByRole('heading', { level: 1 }).waitFor();
  await page.close();
});

test('signed out, it shows the result without the run, subject or approver; signed in, with them', async ({
  page,
}) => {
  await page.goto(address);
  await expect(page.getByRole('heading', { level: 1, name: 'Released, unchanged' })).toBeVisible();
  await expect(page).toHaveURL(address);
  await expect(page.getByText('Ledger entry 1042')).toBeVisible();
  await expect(
    page.getByText('The chain is intact from entry 1042 through entry 1042.'),
  ).toBeVisible();
  await expect(page.getByText('Released', { exact: true })).toBeVisible();
  await expect(page.getByRole('link', { name: 'run-0142' })).toHaveCount(0);
  await expect(page.getByText('Approved by')).toHaveCount(0);
  // No app shell around it: the sidebar's user menu is for a signed-in person.
  await expect(page.getByRole('button', { name: /^User menu/ })).toHaveCount(0);

  await page.getByRole('link', { name: 'Sign in' }).click();
  await expect(page).toHaveURL(/\/auth$/);
  await page.getByLabel('Email').fill(ada.email);
  await page.getByLabel('Password', { exact: true }).fill(ada.password);
  await page.getByRole('button', { name: 'Sign in' }).click();
  await expect(page.getByRole('button', { name: `User menu: ${ada.name}` })).toBeVisible();

  await page.goto(address);
  await expect(page.getByRole('heading', { level: 1, name: 'Released, unchanged' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'run-0142' })).toBeVisible();
  await expect(page.getByText('Approved by')).toBeVisible();
});
