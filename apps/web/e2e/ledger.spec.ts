// The ledger on the demo build (web-screens.md, /ledger): reached from the shell, the chain intact,
// and the stored run's decision opening to its refs; then filtered by group, in the address; and
// the stored run's evidence pack exported from its receipt, writing an entry.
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

test("the stored run's receipt exports its evidence pack, and the ledger holds the export", async ({
  page,
}) => {
  await page.goto('/runs/run-0142');
  await page.getByRole('button', { name: 'Export evidence pack' }).click();
  const dialog = page.getByRole('dialog', { name: 'Export the evidence pack' });
  await expect(dialog.getByText('CASE-0142 answer.docx')).toBeVisible();
  await dialog.getByRole('button', { name: 'Export', exact: true }).click();
  await expect(dialog.getByText('run-0142 evidence pack.zip')).toBeVisible();
  await expect(dialog.getByText('Ledger entry 1043 (export).')).toBeVisible();
  await page.keyboard.press('Escape');
  // Through the shell, not a reload: the demo's ledger lives in the page.
  await page.getByRole('link', { name: 'Ledger', exact: true }).click();
  await expect(page.getByRole('row', { name: /^1043/ })).toContainText('export');
});
