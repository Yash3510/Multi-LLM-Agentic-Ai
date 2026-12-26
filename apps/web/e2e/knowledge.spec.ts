// Collections on the demo build (web-screens.md, /knowledge and /knowledge/[collectionId]): reached
// from the shell, with the stand-in collections, each opening from its name; a collection made
// from New collection opens at once, and joins the list by name; a file uploaded into one is
// followed on its card until it is indexed, and the same content again is recognised. The
// workspace's old knowledge addresses come here, and the model editor offers the collections.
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

test('New collection opens the new collection, which the list then holds by name', async ({
  page,
}) => {
  await page.goto('/knowledge');
  await page.getByRole('button', { name: 'New collection' }).click();
  const dialog = page.getByRole('dialog', { name: 'New collection' });
  await dialog.getByLabel('Name').fill('Supplier audits');
  await dialog.getByRole('button', { name: 'Create' }).click();
  await expect(page).toHaveURL(/\/knowledge\/collection-1$/);
  await expect(page.getByRole('heading', { level: 1, name: 'Supplier audits' })).toBeVisible();
  await expect(page.getByText('No documents yet')).toBeVisible();
  await page.getByRole('link', { name: 'Back to Knowledge' }).click();
  // After Batch reports and Plant notes, under the heading row.
  await expect(page.getByRole('row').nth(3)).toContainText('Supplier audits');
});

test('a file uploaded is followed to Indexed, and the same content again is recognised', async ({
  page,
}) => {
  await page.goto('/knowledge/batch-reports');
  const file = {
    name: 'Weekly checks.txt',
    mimeType: 'text/plain',
    buffer: Buffer.from('Weekly checks of the line.'),
  };
  const picker = page.getByLabel('Documents to upload');
  await picker.setInputFiles(file);
  const uploads = page.getByRole('list', { name: 'Uploads' });
  await expect(uploads).toContainText('Indexed');
  await expect(page.getByRole('row', { name: /^Weekly checks\.txt/ })).toContainText('Indexed');
  await picker.setInputFiles({ ...file, name: 'Copy.txt' });
  await expect(uploads).toContainText('Already here as Weekly checks.txt');
});

test("the workspace's old knowledge addresses open Knowledge", async ({ page }) => {
  for (const old of [
    '/workspace/knowledge',
    '/workspace/knowledge/create',
    '/workspace/knowledge/plant-notes-1',
  ]) {
    await page.goto(old);
    // The path itself, not one ending in it: the old address ends in /knowledge too.
    await expect(page).toHaveURL(/^https?:\/\/[^/]+\/knowledge$/);
    await expect(page.getByRole('heading', { level: 1, name: 'Knowledge' })).toBeAttached();
  }
});

test("the model editor's knowledge picker offers the collections", async ({ page }) => {
  await page.goto('/workspace/models/create');
  await page.getByRole('button', { name: 'Select Knowledge' }).click();
  await expect(page.getByRole('button', { name: 'Batch reports' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Plant notes' })).toBeVisible();
});
