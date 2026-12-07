// Pack Studio on the demo build (web-screens.md, /studio): given the Pack Author role in People,
// the studio starts a draft of Core from its signed version, with its tests passing.
import { expect, test } from '@playwright/test';

test('given Pack Author, Pack Studio starts a draft of Core with its tests passing', async ({
  page,
}) => {
  await page.goto('/admin/users/access');
  await page.getByRole('button', { name: 'Edit roles for Asha Rao' }).click();
  await page.getByRole('checkbox', { name: 'Pack Author' }).click();
  await page.getByRole('button', { name: 'Save roles' }).click();
  await expect(page.getByText(/^Asha Rao's access roles are saved/)).toBeVisible();
  // Through the shell, not a reload: the demo's data lives in the page.
  await page.getByRole('link', { name: 'Packs', exact: true }).click();
  await page.getByRole('link', { name: 'Pack Studio' }).click();
  await page.getByRole('button', { name: 'Start a draft of Core from version 1.0.0' }).click();
  await expect(page).toHaveURL(/\/studio\/core$/);
  await expect(page.getByText('Draft from version 1.0.0')).toBeVisible();
  await expect(page.getByRole('complementary', { name: 'Tests' })).toContainText(
    '6 of 6 tests pass',
  );
  await expect(page.getByText('No changes yet.')).toBeVisible();
});
