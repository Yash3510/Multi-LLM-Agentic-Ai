// The Skills pages on the demo build (web-screens.md, /admin/skills): from the admin strip to the
// installed skills, each with its source, its status and what it may do in plain words; one more
// installed from its folder; a draft read in full, approved by two people, disabled and
// uninstalled; and a Skill Approver who isn't an Admin, who opens them and no other admin page.
// The workspace's old skill addresses come here, and the model editor offers the approved ones.
import { mkdir, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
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
  const draft = page.getByRole('row', { name: /^reference-lookup/ });
  for (const part of ['Third-party', 'Draft · needs two approvers', 'Reaches data.example.org'])
    await expect(draft).toContainText(part);
  await expect(page.getByRole('row', { name: /^cite-sources/ })).toContainText(
    'Reads documents its user can open',
  );
});

test('a skill is installed from its folder step by step, once the folder is a skill', async ({
  page,
}, info) => {
  const folder = info.outputPath('compare-bids');
  await mkdir(join(folder, 'scripts'), { recursive: true });
  await writeFile(join(folder, 'scripts', 'table.py'), 'print(1)\n');
  await page.goto('/admin/skills');
  const install = page.getByRole('button', { name: 'Install a skill' });
  const dialog = page.getByRole('dialog', { name: 'Install a skill' });
  const choice = dialog.getByRole('button', { name: 'Choose a folder' });
  const choose = async () => {
    const choosing = page.waitForEvent('filechooser');
    await choice.click();
    await (await choosing).setFiles(folder);
  };
  await install.click();
  await choose();
  await expect(dialog.getByRole('alert')).toHaveText(
    'There is no SKILL.md at the top of the skill. Nothing was installed.',
  );
  // Closing returns to where it was opened; opened again, it starts afresh.
  await page.keyboard.press('Escape');
  await expect(install).toBeFocused();
  await install.click();
  await expect(dialog.getByRole('alert')).toHaveCount(0);
  await writeFile(
    join(folder, 'SKILL.md'),
    '---\nname: compare-bids\ndescription: A table of bids.\n---\n\nCompare each bid.\n',
  );
  await choose();
  await expect(
    dialog.getByText(/^Installed as a draft: ledger entry \d+ \(skill\.install\)\./),
  ).toBeVisible();
  await expect(choice).toBeFocused();
  await dialog.getByRole('link', { name: 'Open compare-bids' }).click();
  await expect(page.getByRole('heading', { level: 1, name: 'compare-bids' })).toBeVisible();
  await expect(page.getByRole('region', { name: 'What the scan found' })).toContainText(
    'scripts/table.py',
  );
  await page.getByRole('link', { name: 'Back to Skills' }).click();
  await expect(page.getByRole('row', { name: /^compare-bids/ })).toContainText(
    'Draft · needs two approvers',
  );
});

test('a draft can be read in full: its flags, its files and its instructions as written', async ({
  page,
}) => {
  await page.goto('/admin/skills');
  await page.getByRole('link', { name: 'reference-lookup' }).click();
  await expect(page.getByRole('heading', { level: 1, name: 'reference-lookup' })).toBeVisible();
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
  await expect(page.getByRole('row', { name: /^reference-lookup/ })).toBeVisible();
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
    await page.getByRole('link', { name: 'reference-lookup' }).click();
  };
  const approve = page.getByRole('button', { name: 'Approve', exact: true });
  const dialog = page.getByRole('dialog', { name: 'Approve reference-lookup 0.3.0' });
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
  await expect(page.getByText(/^reference-lookup is approved: ledger entry \d+/)).toBeVisible();
  const question = page.getByRole('alertdialog');
  await page.getByRole('button', { name: 'Disable' }).click();
  await question.getByRole('button', { name: 'Disable' }).click();
  await expect(page.getByText(/^reference-lookup is disabled: ledger entry \d+/)).toBeVisible();
  await page.getByRole('button', { name: 'Uninstall' }).click();
  await question.getByRole('button', { name: 'Uninstall' }).click();
  await expect(page.getByText(/^reference-lookup is uninstalled: ledger entry \d+/)).toBeVisible();
  await page.getByRole('link', { name: 'Back to Skills' }).click();
  await expect(page.getByRole('row', { name: /^weekly-summary/ })).toBeVisible();
  await expect(page.getByRole('row', { name: /^reference-lookup/ })).toHaveCount(0);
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
  await expect(page.getByRole('row', { name: /^reference-lookup/ })).toBeVisible();
  const strip = page.getByRole('navigation', { name: 'Admin' });
  await expect(strip.getByRole('link')).toHaveText(['Skills']);
  await expect(strip.getByRole('button')).toHaveCount(0);
  // Back to the page the Admin had open shows them home instead. It's Back rather than a reload,
  // which would start the demo's data again.
  await page.evaluate(() => history.go(-3));
  await expect(page.getByRole('textbox', { name: 'Message' })).toBeVisible();
  await expect(strip).toHaveCount(0);
});

test("the workspace's old skill addresses open Skills", async ({ page }) => {
  for (const old of [
    '/workspace/skills',
    '/workspace/skills/create',
    '/workspace/skills/ratio-check',
  ]) {
    await page.goto(old);
    await expect(page).toHaveURL(/^https?:\/\/[^/]+\/admin\/skills$/);
    await expect(page.getByRole('heading', { level: 1, name: 'Skills' })).toBeVisible();
  }
});

test("the model editor's skill picker offers the approved skills alone", async ({ page }) => {
  await page.goto('/workspace/models/create');
  await page.getByRole('button', { name: 'Select Skill' }).click();
  await expect(page.getByRole('button', { name: 'cite-sources' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'summarise-document' })).toBeVisible();
  // One is a draft, the other disabled.
  await expect(page.getByRole('button', { name: 'reference-lookup' })).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'weekly-summary' })).toHaveCount(0);
});
