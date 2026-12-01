// The pack registry on the demo build (web-screens.md, /packs): reached from the shell, a ready
// pack activated after the question, with the ledger entry it wrote.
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
