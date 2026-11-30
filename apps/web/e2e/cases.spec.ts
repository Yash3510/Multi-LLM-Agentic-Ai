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
