// The pitch demo script as a browser test (ADR-0035 §13; web-screens.md, demo steps). It grows one
// step at a time as each step's screens are built; step 1 is the Sovereignty page.
import { expect, test } from '@playwright/test';

test.describe('the pitch demo', () => {
  test('step 1: the Sovereignty page shows nothing leaving the building', async ({ page }) => {
    await page.goto('/');
    await expect(page.getByRole('link', { name: /^Egress: 0 external connections/ })).toBeVisible();
    await page.getByRole('link', { name: 'Sovereignty', exact: true }).click();
    const view = page.getByRole('region', { name: 'Sovereignty view' });
    await expect(view).toContainText('0 external connections');
    await expect(view).toContainText('Canary blocked');
    for (const surface of [
      "4CE's configuration",
      'Connectors',
      'Installed packs',
      "Bundled services' silence settings",
    ])
      await expect(page.getByRole('listitem', { name: surface })).toContainText('Pass');
    await expect(page.getByText(/Default deny/)).toContainText('on');
  });
});
