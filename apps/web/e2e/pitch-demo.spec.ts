// The pitch demo script as a browser test (ADR-0035 §13; web-screens.md, demo steps), against the
// demo build: each of the six steps through the screens it shows. Steps that need the demo's data
// to carry over move through the shell, not by loading an address, as a reload would reset it.
import { expect, test, type Page } from '@playwright/test';

const fingerprint = '0604685d984d94b44870bea051662d5c981671e220f8073eae5ab3c26543b5f7';

async function ask(page: Page, question: string) {
  await page.goto('/c/c-0143');
  const message = page.getByRole('textbox', { name: 'Message' });
  await message.fill(question);
  await message.press('Enter');
  return page.getByRole('region', { name: 'Review before release' });
}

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

  test('step 2: evidence read into boxes, verdicts with clauses, and a run replanned, then approved', async ({
    page,
  }) => {
    // The fake plays the run at real pace: about fifteen seconds to the gate.
    test.slow();
    await page.goto('/evidence/ev-0142-2');
    await expect(page.getByRole('button', { name: 'Box 2: Ratio, 82.5 %' })).toBeVisible();
    await page.goto('/runs/run-0142/assessment');
    await expect(page.getByRole('row', { name: /^R3 Duration/ })).toContainText('3.2');
    await expect(page.getByRole('region', { name: 'Duration in minutes' })).toContainText(
      'minutes = 42 s ÷ 60 s/min',
    );
    // The Challenger catches the rounded ratio and the run goes round again.
    const review = await ask(page, 'Is the ratio rounded correctly?');
    await expect(review.getByRole('button', { name: 'Show what changed since try 1' })).toBeVisible(
      { timeout: 45_000 },
    );
    await review.getByRole('textbox', { name: 'Type approve to release' }).fill('approve');
    await review.getByRole('button', { name: 'Approve' }).click();
    await expect(review).toBeHidden();
  });

  test('step 3: the second sector pack, live, and a second person approves', async ({ page }) => {
    test.slow();
    await page.goto('/packs');
    await page.getByRole('button', { name: 'Activate Batch checks' }).click();
    await page.getByRole('button', { name: 'Activate', exact: true }).click();
    // The second person is one of the demo's own people, the 4CE Administrator, made a Reviewer.
    await page.getByRole('button', { name: 'User menu: Asha Rao' }).click();
    await page.getByRole('menuitem', { name: 'Admin Panel' }).click();
    await page.getByRole('link', { name: 'Access roles' }).click();
    await page.getByRole('button', { name: 'Edit roles for 4CE Administrator' }).click();
    await page.getByRole('checkbox', { name: 'Reviewer' }).click();
    await page.getByRole('button', { name: 'Save roles' }).click();
    await expect(page.getByRole('row', { name: /^4CE Administrator/ })).toContainText(
      'Admin, Reviewer',
    );
    await page.getByRole('button', { name: 'Open Sidebar' }).click();
    await page.getByRole('button', { name: 'Core · tier 1' }).click();
    await page.getByRole('menuitemradio', { name: 'Batch checks · tier 2' }).click();
    await expect(page.getByRole('link', { name: 'Batches', exact: true })).toBeVisible();
    await page.getByRole('link', { name: 'Review the duration readings for CASE-0143' }).click();
    const message = page.getByRole('textbox', { name: 'Message' });
    await message.fill('Is the ratio within the limit?');
    await message.press('Enter');
    const review = page.getByRole('region', { name: 'Review before release' });
    await expect(
      review.getByText('You started this run, so someone else must approve it.'),
    ).toBeVisible({ timeout: 45_000 });
    // Asha signs out, and the second person signs in on the sign-in page as themselves.
    await page.getByRole('button', { name: 'User menu: Asha Rao' }).click();
    await page.getByRole('menuitem', { name: 'Sign Out' }).click();
    await page.getByLabel('Email').fill('admin@4ce.local');
    await page.getByLabel('Password', { exact: true }).fill('demo-only-3');
    await page.getByRole('button', { name: 'Sign in' }).click();
    await expect(page.getByRole('button', { name: 'User menu: 4CE Administrator' })).toBeVisible();
    // The work waits in their queue; they open it and approve.
    await page.getByRole('link', { name: 'Approvals', exact: true }).click();
    await page.getByRole('radio', { name: 'For me to decide' }).click();
    const waiting = page.getByRole('row', { name: /^Is the ratio within the limit/ });
    await expect(waiting).toContainText('Batch checks@0.3.0');
    await waiting.getByRole('link').click();
    await expect(review).toContainText(
      'Who approves: Release reviewer, not Asha Rao, who started it',
    );
    await review.getByRole('textbox', { name: 'Type approve to release' }).fill('approve');
    await review.getByRole('button', { name: 'Approve' }).click();
    await expect(
      page
        .getByRole('tabpanel', { name: 'Sign-off details' })
        .getByText(/^Released by 4CE Administrator/),
    ).toBeVisible();
    // Its receipt names the pack it was asked under.
    await page.getByRole('tab', { name: 'Receipt' }).click();
    await expect(page.getByRole('tabpanel', { name: 'Receipt' })).toContainText(
      'Batch checks 0.3.0',
    );
    // So does its assessment, opened from its Analyst stage.
    await page.getByRole('tab', { name: /^Analyst/ }).click();
    await page.getByRole('link', { name: 'Open the assessment' }).click();
    await expect(page.locator('p', { hasText: 'Rules from' })).toContainText('Batch checks@0.3.0');
  });

  test('step 4: an authority rule routes the approval to a higher role', async ({ page }) => {
    test.slow();
    const review = await ask(page, 'Is the batch size within the limit?');
    await expect(review.getByText('This needs a higher role: Approver (Admin).')).toBeVisible({
      timeout: 45_000,
    });
    await expect(review.getByText('R7 · Batch size 1,200 units')).toBeVisible();
    // The stand-in packs give their Approver role to Admins, and the demo's person is one.
    await review.getByRole('textbox', { name: 'Type approve to release' }).fill('approve');
    await review.getByRole('button', { name: 'Approve' }).click();
    await expect(review).toBeHidden();
  });

  test('step 5: the release verifies, unchanged, and its evidence pack exports', async ({
    page,
  }) => {
    // The receipt's QR code carries the verification page's address, and its link opens the page.
    await page.goto('/runs/run-0142');
    await page.getByRole('tab', { name: 'Receipt' }).click();
    const record = page.getByRole('tabpanel', { name: 'Receipt' });
    await expect(
      record.getByRole('img', { name: "QR code for this record's verification page" }),
    ).toBeVisible();
    await record.getByRole('link', { name: 'Open the verification page' }).click();
    await expect(page).toHaveURL(new RegExp(`/verify/${fingerprint}\\?at=1042$`));
    await expect(
      page.getByRole('heading', { level: 1, name: 'Released, unchanged' }),
    ).toBeVisible();
    await page.getByRole('link', { name: 'run-0142' }).click();
    await page.getByRole('button', { name: 'Export evidence pack' }).click();
    const dialog = page.getByRole('dialog', { name: 'Export the evidence pack' });
    await dialog.getByRole('button', { name: 'Export', exact: true }).click();
    await expect(dialog.getByText('run-0142 evidence pack.zip')).toBeVisible();
  });

  test('step 6: a limit changes in Pack Studio, the tests run, and the version is signed', async ({
    page,
  }) => {
    await page.goto('/admin/users/access');
    await page.getByRole('button', { name: 'Edit roles for Asha Rao' }).click();
    await page.getByRole('checkbox', { name: 'Pack Author' }).click();
    await page.getByRole('button', { name: 'Save roles' }).click();
    await page.getByRole('link', { name: 'Packs', exact: true }).click();
    await page.getByRole('link', { name: 'Pack Studio' }).click();
    await page.getByRole('button', { name: 'Start a draft of Core from version 1.0.0' }).click();
    await page.getByRole('link', { name: 'R2' }).click();
    await page.getByRole('textbox', { name: "Band 1's limit (%)" }).fill('90');
    await page.getByRole('button', { name: "Apply band 1's limit" }).click();
    await expect(page.getByRole('complementary', { name: 'Tests of R2' })).toContainText(
      '3 of 3 tests pass',
    );
    await page.getByRole('link', { name: 'Back to the draft' }).click();
    await page.getByRole('link', { name: 'Save and sign' }).click();
    await page.getByRole('button', { name: 'Sign as author' }).click();
    await expect(page.getByText('Signed version 1.1.0 as its author.')).toBeVisible();
    await page.getByRole('link', { name: 'Ledger entry 1044' }).click();
    await expect(page.getByRole('row', { name: /^1044/ })).toContainText('pack.sign');
  });
});
