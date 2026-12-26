// The Skills pages on the demo build (web-screens.md, /admin/skills): from the admin strip to the
// installed skills, each with its source, its status and what it may do in plain words; a draft read
// in full, approved by two people, disabled and uninstalled; and a Skill Approver who isn't an
// Admin, who opens them and no other admin page.
import { expect, test, type Page } from '@playwright/test';

// An Admin gives a person Skill Approver, on People's Access roles tab.
async function makeApprover(page: Page, name: string) {
  await page.getByRole('button', { name: `Edit roles for ${name}` }).click();
  await page.getByRole('checkbox', { name: 'Skill Approver' }).click();
  await page.getByRole('button', { name: 'Save roles' }).click();
  await expect(page.getByRole('row', { name: new RegExp(`^${name}`) })).toContainText(
    'Skill Approver',
  );
}

// Asha signs out and another person signs in; a reload would start the demo's data again.
async function signInInstead(page: Page, email: string) {
  await page.getByRole('button', { name: 'User menu: Asha Rao' }).click();
  await page.getByRole('menuitem', { name: 'Sign Out' }).click();
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password', { exact: true }).fill('demo-only-4');
  await page.getByRole('button', { name: 'Sign in' }).click();
}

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

test('a draft can be read in full: its flags, its files and its instructions as written', async ({
  page,
}) => {
  await page.goto('/admin/skills');
  await page.getByRole('link', { name: 'Look up reference data' }).click();
  await expect(
    page.getByRole('heading', { level: 1, name: 'Look up reference data' }),
  ).toBeVisible();
  const scan = page.getByRole('region', { name: 'What the scan found' });
  await expect(scan.getByText('Flagged')).toHaveCount(2);
  const panel = page.getByRole('tabpanel');
  await expect(panel.getByRole('heading', { name: 'Look up reference data' })).toBeVisible();
  await page.getByRole('radio', { name: 'As written' }).click();
  await expect(panel).toContainText('# Look up reference data');
  await page.getByRole('tab', { name: /^Files/ }).click();
  await page.getByRole('button', { name: /^scripts\/lookup\.py/ }).click();
  await expect(panel.getByText('print(sys.argv[1])')).toBeVisible();
  await page.getByRole('link', { name: 'Back to Skills' }).click();
  await expect(page.getByRole('row', { name: /^Look up reference data/ })).toBeVisible();
});

test('two people approve a skill that runs a script, and it can be disabled and uninstalled', async ({
  page,
}) => {
  await page.goto('/admin/users/access');
  await makeApprover(page, 'Asha Rao');
  await makeApprover(page, '4CE Administrator');
  const openDraft = async () => {
    const strip = page.getByRole('navigation', { name: 'Admin' });
    await strip.getByRole('link', { name: 'Skills' }).click();
    await page.getByRole('link', { name: 'Look up reference data' }).click();
  };
  const approve = page.getByRole('button', { name: 'Approve', exact: true });
  const dialog = page.getByRole('dialog', { name: 'Approve Look up reference data 0.3.0' });
  await openDraft();
  // Leaving the question returns to where it was asked.
  await approve.click();
  await expect(dialog).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(approve).toBeFocused();
  await approve.click();
  await dialog.getByRole('radio', { name: 'The whole organisation' }).click();
  await dialog.getByRole('button', { name: 'Approve' }).click();
  await expect(
    page.getByText(/^Your approval is recorded: ledger entry \d+ .* It needs a second approver\.$/),
  ).toBeVisible();
  // The second person approves the same, which comes filled in.
  await signInInstead(page, 'admin@4ce.local');
  await page.getByRole('button', { name: 'User menu: 4CE Administrator' }).click();
  await page.getByRole('menuitem', { name: 'Admin Panel' }).click();
  await openDraft();
  await approve.click();
  await expect(dialog.getByText(/^Asha Rao approved it first/)).toBeVisible();
  await dialog.getByRole('button', { name: 'Approve' }).click();
  await expect(
    page.getByText(/^Look up reference data is approved: ledger entry \d+/),
  ).toBeVisible();
  const question = page.getByRole('alertdialog');
  await page.getByRole('button', { name: 'Disable' }).click();
  await question.getByRole('button', { name: 'Disable' }).click();
  await expect(
    page.getByText(/^Look up reference data is disabled: ledger entry \d+/),
  ).toBeVisible();
  await page.getByRole('button', { name: 'Uninstall' }).click();
  await question.getByRole('button', { name: 'Uninstall' }).click();
  await expect(
    page.getByText(/^Look up reference data is uninstalled: ledger entry \d+/),
  ).toBeVisible();
  await page.getByRole('link', { name: 'Back to Skills' }).click();
  await expect(page.getByRole('row', { name: /^Weekly summary/ })).toBeVisible();
  await expect(page.getByRole('row', { name: /^Look up reference data/ })).toHaveCount(0);
});

test('a Skill Approver who is not an Admin opens Skills, and no other admin page', async ({
  page,
}) => {
  // An Admin adds a person and makes them a Skill Approver.
  await page.goto('/admin/users');
  await page.getByRole('button', { name: 'Add User' }).click();
  const adding = page.getByRole('dialog', { name: 'Add User' });
  await adding.getByLabel('Name').fill('Meera Iyer');
  await adding.getByLabel('Email').fill('meera@example.test');
  await adding.getByLabel('Password', { exact: true }).fill('demo-only-4');
  await adding.getByRole('button', { name: 'Save' }).click();
  await page.getByRole('link', { name: 'Access roles' }).click();
  await makeApprover(page, 'Meera Iyer');
  await signInInstead(page, 'meera@example.test');
  // Their menu offers Skills, and the admin strip nothing else.
  await page.getByRole('button', { name: 'User menu: Meera Iyer' }).click();
  await expect(page.getByRole('menuitem', { name: 'Admin Panel' })).toHaveCount(0);
  await page.getByRole('menuitem', { name: 'Skills' }).click();
  await expect(page.getByRole('row', { name: /^Look up reference data/ })).toBeVisible();
  const strip = page.getByRole('navigation', { name: 'Admin' });
  await expect(strip.getByRole('link')).toHaveText(['Skills']);
  await expect(strip.getByRole('button')).toHaveCount(0);
  // Back to the page the Admin had open shows them home instead. It's Back rather than a reload,
  // which would start the demo's data again.
  await page.evaluate(() => history.go(-3));
  await expect(page.getByRole('textbox', { name: 'Message' })).toBeVisible();
  await expect(strip).toHaveCount(0);
});
