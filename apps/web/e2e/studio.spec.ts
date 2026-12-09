// Pack Studio on the demo build (web-screens.md, /studio): given the Pack Author role in People,
// the studio starts a draft of Core from its signed version, with its tests passing; then R2's limit
// changes in the rule editor, and the tests say which pass; then the draft is signed as a version,
// which waits for an approver other than its author: a second person signs in and approves it.
import { expect, test, type Page } from '@playwright/test';

// Pack Author given in People, then Pack Studio through the shell: the demo's data lives in the page.
async function draftOfCore(page: Page, roles = ['Pack Author']) {
  await page.goto('/admin/users/access');
  await page.getByRole('button', { name: 'Edit roles for Asha Rao' }).click();
  for (const role of roles) await page.getByRole('checkbox', { name: role }).click();
  await page.getByRole('button', { name: 'Save roles' }).click();
  await expect(page.getByText(/^Asha Rao's access roles are saved/)).toBeVisible();
  await page.getByRole('link', { name: 'Packs', exact: true }).click();
  await page.getByRole('link', { name: 'Pack Studio' }).click();
  await page.getByRole('button', { name: 'Start a draft of Core from version 1.0.0' }).click();
  await expect(page).toHaveURL(/\/studio\/core$/);
}

test('given Pack Author, Pack Studio starts a draft of Core with its tests passing', async ({
  page,
}) => {
  await draftOfCore(page);
  await expect(page.getByText('Draft from version 1.0.0')).toBeVisible();
  await expect(page.getByRole('complementary', { name: 'Tests' })).toContainText(
    '6 of 6 tests pass',
  );
  await expect(page.getByText('No changes yet.')).toBeVisible();
});

test("R2's limit changes in the rule editor, and its tests say which pass", async ({ page }) => {
  await draftOfCore(page);
  await page.getByRole('link', { name: 'R2' }).click();
  const limit = page.getByRole('textbox', { name: "Band 1's limit (%)" });
  const tests = page.getByRole('complementary', { name: 'Tests of R2' });
  await limit.fill('90');
  await page.getByRole('button', { name: "Apply band 1's limit" }).click();
  await expect(tests).toContainText('3 of 3 tests pass');
  await expect(page.getByText("Band 1's limit: 85 % → 90 %")).toBeVisible();
  await limit.fill('75');
  await page.getByRole('button', { name: "Apply band 1's limit" }).click();
  await expect(tests).toContainText('1 of 3 tests pass');
  await expect(tests).toContainText('R2 passes at 80 %');
  await expect(tests).toContainText('Fails: expected Pass, got Fail');
});

test('a changed draft is signed as version 1.1.0, into the ledger', async ({ page }) => {
  await draftOfCore(page);
  await page.getByRole('link', { name: 'R2' }).click();
  await page.getByRole('textbox', { name: "Band 1's limit (%)" }).fill('90');
  await page.getByRole('button', { name: "Apply band 1's limit" }).click();
  await expect(page.getByText("Band 1's limit: 85 % → 90 %")).toBeVisible();
  await page.getByRole('link', { name: 'Back to the draft' }).click();
  await page.getByRole('link', { name: 'Save and sign' }).click();
  await expect(page.getByRole('textbox', { name: 'New version' })).toHaveValue('1.1.0');
  await page.getByRole('button', { name: 'Sign as author' }).click();
  await expect(page.getByText('Signed version 1.1.0 as its author.')).toBeVisible();
  await page.getByRole('link', { name: 'Ledger entry 1044' }).click();
  await expect(page.getByRole('row', { name: /^1044/ })).toContainText('pack.sign');
});

test('a signed version waits for an approver: its author is refused, a second person approves', async ({
  page,
}) => {
  await draftOfCore(page, ['Pack Author', 'Pack Approver']);
  await page.getByRole('link', { name: 'R2' }).click();
  await page.getByRole('textbox', { name: "Band 1's limit (%)" }).fill('90');
  await page.getByRole('button', { name: "Apply band 1's limit" }).click();
  await page.getByRole('link', { name: 'Back to the draft' }).click();
  await page.getByRole('link', { name: 'Save and sign' }).click();
  await page.getByRole('button', { name: 'Sign as author' }).click();
  await expect(page.getByText('Signed version 1.1.0 as its author.')).toBeVisible();
  await page.getByRole('link', { name: 'Packs', exact: true }).click();
  await page.getByRole('link', { name: 'Pack Studio' }).click();
  await page.getByRole('button', { name: 'Approve Core 1.1.0' }).click();
  const dialog = page.getByRole('dialog', { name: 'Approve Core 1.1.0' });
  await dialog.getByRole('textbox', { name: 'Type approve to sign' }).fill('approve');
  await dialog.getByRole('button', { name: 'Approve', exact: true }).click();
  await expect(dialog.getByRole('alert')).toHaveText("Its author can't also approve it.");
  await dialog.getByRole('button', { name: 'Close' }).click();
  // The second person is one of the demo's own people, the 4CE Administrator, made a Pack Approver.
  await page.getByRole('button', { name: 'User menu: Asha Rao' }).click();
  await page.getByRole('menuitem', { name: 'Admin Panel' }).click();
  await page.getByRole('link', { name: 'Access roles' }).click();
  await page.getByRole('button', { name: 'Edit roles for 4CE Administrator' }).click();
  await page.getByRole('checkbox', { name: 'Pack Approver' }).click();
  await page.getByRole('button', { name: 'Save roles' }).click();
  await expect(page.getByRole('row', { name: /^4CE Administrator/ })).toContainText(
    'Pack Approver',
  );
  // Asha signs out, and the 4CE Administrator signs in and approves the version.
  await page.getByRole('button', { name: 'User menu: Asha Rao' }).click();
  await page.getByRole('menuitem', { name: 'Sign Out' }).click();
  await page.getByLabel('Email').fill('admin@4ce.local');
  await page.getByLabel('Password', { exact: true }).fill('demo-only-3');
  await page.getByRole('button', { name: 'Sign in' }).click();
  await expect(page.getByRole('button', { name: 'User menu: 4CE Administrator' })).toBeVisible();
  await page.getByRole('link', { name: 'Packs', exact: true }).click();
  await page.getByRole('link', { name: 'Pack Studio' }).click();
  await page.getByRole('button', { name: 'Approve Core 1.1.0' }).click();
  const second = page.getByRole('dialog', { name: 'Approve Core 1.1.0' });
  await second.getByRole('textbox', { name: 'Type approve to sign' }).fill('approve');
  await second.getByRole('button', { name: 'Approve', exact: true }).click();
  await expect(second.getByRole('status')).toHaveText(/^Approved: ledger entry \d+\.$/);
});
