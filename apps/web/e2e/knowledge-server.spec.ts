// Collections and uploads against a real 4CE server (web-data-contract.md, collections): a new
// collection, its name refused the second time, a text file the server keeps across a reload, the
// same content again, and the server's refusals of a kind and a size.
import { expect, test } from '@playwright/test';
import { ACCOUNTS } from './account';

const [ada] = ACCOUNTS;

// As in sign-in.spec.ts: the dev server compiles the app's modules on the first page it serves,
// which on the Windows CI runner takes longer than an assertion's 5 s.
test.beforeAll(async ({ browser }) => {
  const page = await browser.newPage();
  await page.goto('/auth');
  await page.getByRole('button', { name: 'Sign in' }).waitFor();
  await page.close();
});

test('a new collection keeps the files uploaded into it', async ({ page }) => {
  await page.goto('/auth?return=%2Fknowledge');
  await page.getByLabel('Email').fill(ada.email);
  await page.getByLabel('Password', { exact: true }).fill(ada.password);
  await page.getByRole('button', { name: 'Sign in' }).click();

  const dialog = page.getByRole('dialog', { name: 'New collection' });
  const create = async () => {
    await page.getByRole('button', { name: 'New collection' }).click();
    await dialog.getByLabel('Name').fill('Handbooks');
    await dialog.getByRole('button', { name: 'Create' }).click();
  };
  await create();
  await expect(page.getByRole('heading', { level: 1, name: 'Handbooks' })).toBeVisible();
  await expect(page.getByText('No documents yet')).toBeVisible();
  const address = page.url();
  await page.getByRole('link', { name: 'Back to Knowledge' }).click();
  await create();
  await expect(dialog.getByLabel('Name')).toHaveAttribute('aria-invalid', 'true');
  await expect(dialog).toContainText('There is already a collection with that name.');

  await page.goto(address);
  const picker = page.getByLabel('Documents to upload');
  const uploads = page.getByRole('list', { name: 'Uploads' });
  const row = page.getByRole('row', { name: /^Leave\.txt/ });
  const file = {
    name: 'Leave.txt',
    mimeType: 'text/plain',
    buffer: Buffer.from('Twenty days a year.\n'),
  };
  await picker.setInputFiles(file);
  // Nothing on the server reads a document yet, so it stays here.
  await expect(uploads).toContainText('Scanning…');
  await expect(row).toContainText('Scanning…');
  await page.reload();
  await expect(row).toContainText('Ada Lovelace');

  await picker.setInputFiles({ ...file, name: 'Copy.txt' });
  await expect(uploads).toContainText('Already here as Leave.txt');
  await picker.setInputFiles({ ...file, name: 'Tools.zip' });
  await expect(uploads).toContainText('A collection takes these files: .txt, .md, .csv.');
  // Over the tests' 1 MiB cap: refused from its length, before the server reads the body.
  const big = Buffer.alloc(2 * 1024 * 1024, 'a');
  await picker.setInputFiles({ ...file, name: 'Big.txt', buffer: big });
  await expect(uploads).toContainText('A document may be at most 1 MiB');
  await expect(page.getByRole('row')).toHaveCount(2);
});
