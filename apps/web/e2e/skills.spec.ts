// The Skills page on the demo build (web-screens.md, /admin/skills): from the admin strip to the
// installed skills, each with its source, its status and what it may do in plain words.
import { expect, test } from '@playwright/test';

test('an Admin opens Skills from the admin strip and sees what each skill may do', async ({
  page,
}) => {
  await page.goto('/admin/users');
  await page
    .getByRole('navigation', { name: 'Admin' })
    .getByRole('link', { name: 'Skills' })
    .click();
  await expect(page).toHaveURL(/\/admin\/skills$/);
  await expect(page.getByRole('heading', { level: 1, name: 'Skills' })).toBeVisible();
  const draft = page.getByRole('row', { name: /^Look up reference data/ });
  for (const part of ['Third-party', 'Draft · needs two approvers', 'Reaches data.example.org'])
    await expect(draft).toContainText(part);
  await expect(page.getByRole('row', { name: /^Cite sources/ })).toContainText('Instructions only');
});
