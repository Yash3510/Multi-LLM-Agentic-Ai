// The base models against a real 4CE server (web-data-contract.md, listBaseModels): the server
// reads them from the stand-in model server e2e/server.ts starts, and the model editor's picker
// offers the chat model and not the embedding one.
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

test("the model editor offers the model server's chat models", async ({ page }) => {
  await page.goto('/auth?return=%2Fworkspace%2Fmodels%2Fcreate');
  await page.getByLabel('Email').fill(ada.email);
  await page.getByLabel('Password', { exact: true }).fill(ada.password);
  await page.getByRole('button', { name: 'Sign in' }).click();

  await page.getByRole('button', { name: /Select a base model/ }).click();
  const options = page.getByRole('listbox', { name: 'Base Model' }).getByRole('option');
  // All of them: neither the stand-in's models nor the embedding one.
  await expect(options).toHaveText(['chat-model']);
});
