// Users and roles on the demo build (web-screens.md, /admin/users): from People to the access
// roles, giving a person the Reviewer role, with the config.change entry it wrote.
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
