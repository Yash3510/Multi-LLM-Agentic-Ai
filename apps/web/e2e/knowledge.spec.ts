// Collections on the demo build (web-screens.md, /knowledge and /knowledge/[collectionId]): reached
// from the shell, with the stand-in collections, each opening from its name; a collection made
// from New collection opens at once, and joins the list first.
import { expect, test } from '@playwright/test';

test("the shell's Knowledge opens the collections, and each opens from its name", async ({
  page,
}) => {
  await page.goto('/');
  await page.getByRole('link', { name: 'Knowledge', exact: true }).click();
  await expect(page).toHaveURL(/\/knowledge$/);
  await expect(page.getByRole('row', { name: /^Batch reports/ })).toContainText(
    '4CE Administrator',
  );
  await page.getByRole('link', { name: 'Batch reports' }).click();
  await expect(page).toHaveURL(/\/knowledge\/batch-reports$/);
  await expect(page.getByRole('heading', { level: 1, name: 'Batch reports' })).toBeVisible();
  await expect(page.getByRole('row', { name: /^CASE-0142 first batch report\.pdf/ })).toContainText(
    'Indexed',
  );
});

test('New collection opens the new collection, which then heads the list', async ({ page }) => {
  await page.goto('/knowledge');
  await page.getByRole('button', { name: 'New collection' }).click();
  const dialog = page.getByRole('dialog', { name: 'New collection' });
  await dialog.getByLabel('Name').fill('Supplier audits');
  await dialog.getByRole('button', { name: 'Create' }).click();
  await expect(page).toHaveURL(/\/knowledge\/collection-1$/);
  await expect(page.getByRole('heading', { level: 1, name: 'Supplier audits' })).toBeVisible();
  await expect(page.getByText('No documents yet')).toBeVisible();
  await page.getByRole('link', { name: 'Back to Knowledge' }).click();
  await expect(page.getByRole('row').nth(1)).toContainText('Supplier audits');
});
