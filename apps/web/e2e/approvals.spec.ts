// The approval queue on the demo build (web-screens.md, /approvals): a run that reaches the gate
// shows in the shell's Approvals, asked for by whoever started it, and opens its sign-off page;
// under a pack that needs a second person, its starter can't approve it; and an authority rule
// routes one to a higher role.
import { expect, test } from '@playwright/test';

test("a run at the gate shows in the shell's Approvals and opens its sign-off page", async ({
  page,
}) => {
  // The fake plays the run at real pace: about fifteen seconds to the gate.
  test.slow();
  await page.goto('/c/c-0143');
  const message = page.getByRole('textbox', { name: 'Message' });
  await message.fill('Is the ratio within the limit?');
  await message.press('Enter');
  await page.getByRole('link', { name: 'View run' }).click();
  await expect(page.getByRole('link', { name: 'Review and decide' })).toBeVisible({
    timeout: 45_000,
  });
  // Through the shell, not a reload: the demo's run lives in the page.
  await page.getByRole('link', { name: 'Approvals', exact: true }).click();
  await expect(page).toHaveURL(/\/approvals$/);
  const row = page.getByRole('row', { name: /^Is the ratio within the limit/ });
  await expect(row).toContainText('Asha Rao');
  await expect(row).toContainText('Pending');
  await page.getByRole('radio', { name: 'I asked for' }).click();
  await row.getByRole('link').click();
  await expect(page).toHaveURL(/\/runs\/[\w-]+\/sign-off$/);
  await expect(page.getByRole('region', { name: 'Review before release' })).toBeVisible();
});

test("under a pack that needs a second person, the run's starter can't approve it", async ({
  page,
}) => {
  test.slow();
  await page.goto('/packs');
  await page.getByRole('button', { name: 'Activate Batch checks' }).click();
  await page.getByRole('button', { name: 'Activate', exact: true }).click();
  await expect(page.getByText(/^Batch checks is active/)).toBeVisible();
  // Through the shell, not a reload: the demo's data lives in the page.
  await page.getByRole('button', { name: 'Open Sidebar' }).click();
  await page.getByRole('button', { name: 'Core · tier 1' }).click();
  await page.getByRole('menuitemradio', { name: 'Batch checks · tier 2' }).click();
  await page.getByRole('link', { name: 'Review the duration readings for CASE-0143' }).click();
  const message = page.getByRole('textbox', { name: 'Message' });
  await message.fill('Is the ratio within the limit?');
  await message.press('Enter');
  const review = page.getByRole('region', { name: 'Review before release' });
  await expect(
    review.getByText('You started this run, so someone else must approve it.'),
  ).toBeVisible({ timeout: 45_000 });
  await expect(review.getByRole('button', { name: 'Approve' })).toBeDisabled();
});

test('a question about the batch size waits at the gate for a higher role', async ({ page }) => {
  test.slow();
  await page.goto('/c/c-0143');
  const message = page.getByRole('textbox', { name: 'Message' });
  await message.fill('Is the batch size within the limit?');
  await message.press('Enter');
  const review = page.getByRole('region', { name: 'Review before release' });
  await expect(review.getByText('This needs a higher role: Approver (Admin).')).toBeVisible({
    timeout: 45_000,
  });
  await page.getByRole('link', { name: 'Approvals', exact: true }).click();
  const row = page.getByRole('row', { name: /^Is the batch size/ });
  await expect(row).toContainText('Needs a higher role: Approver');
  // Its pack's Approver role is held by Admins, so it's for the demo's person to decide.
  await expect(row).toContainText('Admin');
  await page.getByRole('radio', { name: 'For me to decide' }).click();
  await expect(page.getByRole('row', { name: /^Is the batch size/ })).toBeVisible();
});
