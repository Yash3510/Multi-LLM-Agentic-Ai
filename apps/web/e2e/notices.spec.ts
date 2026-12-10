// Third-party notices on the demo build (web-screens.md, /admin/notices): from the admin strip to
// the list the build wrote, a bundled service and a package, and a row opened to its text.
import { expect, test } from '@playwright/test';

test('the notices list the bundled services and packages, each opening to its text', async ({
  page,
}) => {
  await page.goto('/admin/users');
  await page
    .getByRole('navigation', { name: 'Admin' })
    .getByRole('link', { name: 'Notices' })
    .click();
  await expect(page).toHaveURL(/\/admin\/notices$/);
  const service = page.getByRole('row', { name: /^PostgreSQL/ });
  await expect(service).toContainText('In its notice');
  await expect(service).toContainText('Separate service, unmodified');
  await expect(page.getByRole('row', { name: /^dompurify/ })).toContainText('Imported');
  await page.getByRole('button', { name: /^Open PostgreSQL / }).click();
  await expect(page.locator('pre')).toContainText('used unmodified as a separate service');
});
