// The approval queue on the demo build (web-screens.md, /approvals): a run that reaches the gate
// shows in the shell's Approvals, asked for by whoever started it, and opens its sign-off page.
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
