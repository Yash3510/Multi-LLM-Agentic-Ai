// People and their own roles against a real 4CE server (web-screens.md, /admin/users and
// /admin/skills): Overview lists the server's accounts and says why one can't be deleted; and an
// account that is only a Skill Approver opens Skills, may approve there, and gets no other admin
// page. Real emails are longer than the stand-in ones, so the lists are measured with one.
import { expect, type Page, test } from '@playwright/test';
import { ACCOUNTS } from './account';

const [ada, , alan, katherine] = ACCOUNTS;

// As in sign-in.spec.ts: the dev server compiles the app's modules on the first page it serves,
// which on the Windows CI runner takes longer than an assertion's 5 s. The tab is asked for too.
test.beforeAll(async ({ browser }) => {
  const page = await browser.newPage();
  await page.goto('/admin/users/overview');
  await page.getByRole('button', { name: 'Sign in' }).waitFor();
  await page.close();
});

async function signIn(page: Page, { email, password }: (typeof ACCOUNTS)[number]) {
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password', { exact: true }).fill(password);
  await page.getByRole('button', { name: 'Sign in' }).click();
}

test("Overview lists the server's accounts and says why one can't be deleted", async ({ page }) => {
  await page.goto('/admin/users/overview');
  await signIn(page, ada);
  const row = (name: string) => page.getByRole('row', { name: new RegExp(`^${name}`) });
  await expect(row(ada.name)).toContainText('Signed in a few seconds ago');
  await expect(row(alan.name)).toContainText('Pending');
  // The stand-in data's people are nobody on this server.
  await expect(row('Asha Rao')).toHaveCount(0);

  await row(alan.name).getByRole('button', { name: 'Delete User' }).click();
  const dialog = page.getByRole('alertdialog');
  await dialog.getByRole('textbox', { name: 'Email' }).fill(alan.email);
  await dialog.getByRole('button', { name: 'Delete' }).click();
  await expect(page.getByRole('alert')).toHaveText(
    "The server doesn't delete people. To end their access, remove their roles on Access roles.",
  );
  await expect(row(alan.name)).toBeVisible();
});

test('a Skill Approver who is not an Admin opens Skills, and no other admin page', async ({
  page,
}) => {
  await page.goto('/auth');
  await signIn(page, katherine);
  await page.getByRole('button', { name: `User menu: ${katherine.name}` }).click();
  await expect(page.getByRole('menuitem', { name: 'Admin Panel' })).toHaveCount(0);
  await page.getByRole('menuitem', { name: 'Skills' }).click();
  await page.getByRole('link', { name: 'reference-lookup' }).click();
  await expect(page.getByRole('button', { name: 'Approve' })).toBeVisible();

  await page.goto('/admin/users/overview');
  await expect(page).toHaveURL(/:\d+\/$/);
  await expect(page.getByRole('textbox', { name: 'Message' })).toBeVisible();
});

test('a long email stays in its column, and the lists keep the page to a tablet', async ({
  page,
}) => {
  const width = 820;
  await page.setViewportSize({ width, height: 1180 });
  await page.goto('/admin/users/overview');
  await signIn(page, ada);
  const cells = page.getByRole('row', { name: new RegExp(`^${katherine.name}`) }).getByRole('cell');
  const email = (await cells.nth(2).getByText(katherine.email).boundingBox())!;
  const lastActive = (await cells.nth(3).boundingBox())!;
  expect(email.x + email.width).toBeLessThanOrEqual(lastActive.x);

  // Each list scrolls sideways in its own box, never the page.
  const pageWidth = () => page.evaluate(() => document.documentElement.scrollWidth);
  expect(await pageWidth()).toBe(width);
  await page.getByRole('link', { name: 'Access roles' }).click();
  await expect(
    page.getByRole('button', { name: `Edit roles for ${katherine.name}` }),
  ).toBeAttached();
  expect(await pageWidth()).toBe(width);
});
