// The verification page on the demo build (web-screens.md, /verify/[fingerprint]): the stored run's
// fingerprint at its entry is released and unchanged, and links to its run; at another position
// there is no record. The receipt's link and QR code open it (the pitch demo's step 5).
import { expect, test } from '@playwright/test';

const fingerprint = '0604685d984d94b44870bea051662d5c981671e220f8073eae5ab3c26543b5f7';

test("the stored run's fingerprint at its entry is released, unchanged, and links to its run", async ({
  page,
}) => {
  await page.goto(`/verify/${fingerprint}?at=1042`);
  await expect(page.getByRole('heading', { level: 1, name: 'Released, unchanged' })).toBeVisible();
  await expect(
    page.getByText('The chain is intact from entry 1042 through entry 1042.'),
  ).toBeVisible();
  await page.getByRole('link', { name: 'run-0142' }).click();
  await expect(page).toHaveURL(/\/runs\/run-0142$/);
});

test('the same fingerprint at another position has no record', async ({ page }) => {
  await page.goto(`/verify/${fingerprint}?at=1041`);
  await expect(
    page.getByRole('heading', { level: 1, name: 'No record of this fingerprint' }),
  ).toBeVisible();
});
