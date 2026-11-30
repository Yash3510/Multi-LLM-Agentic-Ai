// The assessment on the demo build (web-screens.md, /runs/[runId]/assessment): how the rules
// decided the stored run, reached from its Analyst stage, each value opening its evidence box.
import { expect, test } from '@playwright/test';

test("the stored run's assessment opens from its Analyst stage, a value opening its box", async ({
  page,
}) => {
  await page.goto('/runs/run-0142');
  await page.getByRole('tab', { name: /^Analyst/ }).click();
  await page.getByRole('link', { name: 'Open the assessment' }).click();
  await expect(page).toHaveURL(/\/runs\/run-0142\/assessment$/);
  await expect(page.getByRole('row', { name: /^R3 Duration/ })).toContainText('Review');
  await expect(page.getByRole('row', { name: /^R6 Signature/ })).toContainText('Not read');
  await page.getByRole('link', { name: '82.5 %' }).click();
  await expect(page).toHaveURL(/\/evidence\/ev-0142-2\?box=2$/);
  await expect(page.getByRole('button', { name: 'Box 2: Ratio, 82.5 %' })).toHaveAttribute(
    'aria-pressed',
    'true',
  );
});

test("the stored run's assessment shows its calculations step by step and its authority result", async ({
  page,
}) => {
  await page.goto('/runs/run-0142/assessment');
  await expect(page.getByRole('region', { name: 'Duration in minutes' })).toContainText(
    'minutes = 42 s ÷ 60 s/min',
  );
  await expect(page.getByRole('region', { name: 'Authority result' })).toContainText(
    'Up to 10,000 units: Approver',
  );
});
