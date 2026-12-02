// The pack registry on the demo build (web-screens.md, /packs): reached from the shell, a ready
// pack activated after the question, with the ledger entry it wrote; and a pack's detail opened
// from its title.
import { expect, test } from '@playwright/test';

test("the shell's Packs opens the registry, and activating the ready pack asks first", async ({
  page,
}) => {
  await page.goto('/');
  await page.getByRole('link', { name: 'Packs', exact: true }).click();
  await expect(page).toHaveURL(/\/packs$/);
  await expect(page.getByRole('row', { name: /^Dimension checks/ })).toContainText('1 failing');
  await page.getByRole('button', { name: 'Activate Batch checks' }).click();
  await expect(page.getByRole('alertdialog')).toContainText('pack.activate');
  await page.getByRole('button', { name: 'Activate', exact: true }).click();
  await expect(page.getByText(/^Batch checks is active: ledger entry 1043/)).toBeVisible();
  await expect(page.getByRole('row', { name: /^Batch checks/ })).toContainText('Active');
});

test("choosing an activated pack in the switcher turns the shell's Cases into its word", async ({
  page,
}) => {
  await page.goto('/packs');
  await page.getByRole('button', { name: 'Activate Batch checks' }).click();
  await page.getByRole('button', { name: 'Activate', exact: true }).click();
  await expect(page.getByText(/^Batch checks is active/)).toBeVisible();
  // The switcher sits in the open sidebar.
  await page.getByRole('button', { name: 'Open Sidebar' }).click();
  await page.getByRole('button', { name: 'Core · tier 1' }).click();
  await page.getByRole('menuitemradio', { name: 'Batch checks · tier 2' }).click();
  const batches = page.getByRole('link', { name: 'Batches', exact: true });
  await expect(batches).toBeVisible();
  await batches.click();
  await expect(page).toHaveURL(/\/cases$/);
  await expect(page.getByRole('heading', { level: 1, name: 'Batches' })).toBeAttached();
});

test("a pack's title opens its detail: its rules, then its signed versions", async ({ page }) => {
  await page.goto('/packs');
  await page.getByRole('link', { name: 'Core', exact: true }).click();
  await expect(page).toHaveURL(/\/packs\/core$/);
  await expect(page.getByRole('heading', { level: 1, name: 'Core' })).toBeVisible();
  await expect(page.getByRole('row', { name: /^R2/ })).toContainText('Core@1.0.0');
  await page.getByRole('tab', { name: /^Versions/ }).click();
  await expect(page.getByRole('row', { name: /^1\.0\.0/ })).toContainText('4CE, Asha Rao');
  await expect(page.getByRole('row', { name: /^0\.9\.0/ })).toContainText('980');
});
