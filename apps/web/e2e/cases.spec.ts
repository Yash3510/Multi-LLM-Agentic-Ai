// The case list on the demo build (web-screens.md, /cases): reached from the shell, narrowed to
// the cases awaiting sign-off.
import { expect, test } from '@playwright/test';

test("the shell's Cases opens the list, and the filter narrows it to those awaiting sign-off", async ({
  page,
}) => {
  await page.goto('/');
  await page.getByRole('link', { name: 'Cases' }).click();
  await expect(page).toHaveURL(/\/cases$/);
  await expect(page.getByRole('row', { name: /^CASE-0142/ })).toContainText('Review');
  await page.getByRole('radio', { name: 'Awaiting sign-off' }).click();
  await expect(page.getByRole('row', { name: /^CASE-0143/ })).toBeVisible();
  await expect(page.getByRole('row', { name: /^CASE-0142/ })).toHaveCount(0);
});

test('a case opens from the list, and its Runs tab opens the run view', async ({ page }) => {
  await page.goto('/cases');
  await page.getByRole('link', { name: 'CASE-0142' }).click();
  await expect(page).toHaveURL(/\/cases\/case-0142$/);
  await expect(page.getByRole('heading', { level: 1, name: 'CASE-0142' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Released by Asha Rao' })).toBeVisible();
  await page.getByRole('tab', { name: /^Runs/ }).click();
  await page
    .getByRole('tabpanel')
    .getByRole('link', { name: 'Is R2 · Ratio within the limit for CASE-0142?' })
    .click();
  await expect(page).toHaveURL(/\/runs\/run-0142$/);
});
