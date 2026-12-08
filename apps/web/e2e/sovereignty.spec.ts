// The Sovereignty page on the demo build (web-screens.md, /sovereignty): reached from the shell,
// it says nothing is leaving the building.
import { expect, test } from '@playwright/test';

test("the shell's Sovereignty opens the page: no external connections, the canary blocked", async ({
  page,
}) => {
  await page.goto('/');
  await page.getByRole('link', { name: 'Sovereignty', exact: true }).click();
  await expect(page).toHaveURL(/\/sovereignty$/);
  const view = page.getByRole('region', { name: 'Sovereignty view' });
  await expect(view).toContainText('0 external connections');
  await expect(view).toContainText('Canary blocked');
  await expect(page.getByText(/Default deny/)).toContainText('on');
});
