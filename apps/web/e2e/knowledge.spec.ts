// Collections on the demo build (web-screens.md, /knowledge): reached from the shell, with the
// stand-in collections; a collection made from New collection joins the list first.
import { expect, test } from '@playwright/test';

test("the shell's Knowledge opens the collections, and New collection adds one first", async ({
  page,
}) => {
  await page.goto('/');
  await page.getByRole('link', { name: 'Knowledge', exact: true }).click();
  await expect(page).toHaveURL(/\/knowledge$/);
  await expect(page.getByRole('row', { name: /^Batch reports/ })).toContainText(
    '4CE Administrator',
  );
  await page.getByRole('button', { name: 'New collection' }).click();
  const dialog = page.getByRole('dialog', { name: 'New collection' });
  await dialog.getByLabel('Name').fill('Supplier audits');
  await dialog.getByRole('button', { name: 'Create' }).click();
  await expect(dialog).toBeHidden();
  await expect(page.getByRole('row').nth(1)).toContainText('Supplier audits');
});
