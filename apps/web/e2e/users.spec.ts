// Users and roles on the demo build (web-screens.md, /admin/users): from People to the access
// roles, giving a person the Reviewer role, with the config.change entry it wrote; and an
// activated pack's names for the roles.
import { expect, test } from '@playwright/test';

test('giving a person the Reviewer role shows it in their row, with the ledger entry', async ({
  page,
}) => {
  await page.goto('/admin/users');
  await page.getByRole('link', { name: 'Access roles' }).click();
  await expect(page).toHaveURL(/\/admin\/users\/access$/);
  await page.getByRole('button', { name: 'Edit roles for 4CE Administrator' }).click();
  await page.getByRole('checkbox', { name: 'Reviewer' }).click();
  await page.getByRole('button', { name: 'Save roles' }).click();
  await expect(
    page.getByText(
      "4CE Administrator's access roles are saved: ledger entry 1043 (config.change).",
    ),
  ).toBeVisible();
  await expect(page.getByRole('row', { name: /^4CE Administrator/ })).toContainText(
    'Admin, Reviewer',
  );
});

test("an activated pack's name for the Reviewer shows on People's Role names", async ({ page }) => {
  await page.goto('/packs');
  await page.getByRole('button', { name: 'Activate Batch checks' }).click();
  await page.getByRole('button', { name: 'Activate', exact: true }).click();
  await expect(page.getByText(/^Batch checks is active/)).toBeVisible();
  // Through the shell, not a reload: the demo's data lives in the page.
  await page.getByRole('button', { name: 'User menu: Asha Rao' }).click();
  await page.getByRole('menuitem', { name: 'Admin Panel' }).click();
  await page.getByRole('link', { name: 'Role names' }).click();
  await expect(page.getByRole('row', { name: /^Reviewer/ })).toContainText('Release reviewer');
});
