// The ledger on the demo build (web-screens.md, /ledger): reached from the shell, the chain intact,
// and the stored run's decision opening to its refs; then filtered by group, in the address.
import { expect, test } from '@playwright/test';

test("the shell's Ledger shows the chain intact, and the stored run's decision opens", async ({
  page,
}) => {
  await page.goto('/');
  await page.getByRole('link', { name: 'Ledger', exact: true }).click();
  await expect(page).toHaveURL(/\/ledger$/);
  await expect(page.getByText(/^The chain is intact through entry 1042/)).toBeVisible();
  await page.getByRole('button', { name: 'Open entry 1042' }).click();
  await expect(page.getByRole('row', { name: /^1042/ })).toContainText('approval.decision');
  await expect(page.getByText('released', { exact: true })).toBeVisible();
});

test("choosing the Sign-off group leaves the stored run's decision, with the filter in the address", async ({
  page,
}) => {
  await page.goto('/ledger');
  await page.getByRole('combobox', { name: 'Group' }).click();
  await page.getByRole('option', { name: 'Sign-off' }).click();
  await expect(page).toHaveURL(/\/ledger\?group=sign-off$/);
  await expect(page.getByRole('row', { name: /^1042/ })).toBeVisible();
  await expect(page.getByRole('row', { name: /^1038/ })).toHaveCount(0);
});
