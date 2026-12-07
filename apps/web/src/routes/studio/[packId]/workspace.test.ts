import { fireEvent, render } from '@testing-library/svelte';
import { describe, expect, it } from 'vitest';
import type { Draft } from '$lib/data';
import Page from './+page.svelte';

const draft: Draft = {
  packId: 'core',
  title: 'Core',
  base: { version: '1.0.0', hash: '3'.repeat(64) },
  rules: [
    {
      id: 'R2',
      parameter: 'Ratio',
      type: 'band',
      unit: '%',
      limits: 'Up to 85 %',
      bands: [
        { upTo: 85, verdict: 'PASS', clause: '2.1', disposition: 'ACCEPT' },
        { verdict: 'FAIL', clause: '2.1' },
      ],
    },
    { id: 'R5', parameter: 'Checked on', type: 'date', limits: 'On or before the run date' },
    { id: 'R6', parameter: 'Signature', type: 'presence', limits: '' },
  ],
  tests: [
    { id: 'T1', name: 'R2 passes at 80 %', rule: 'R2', value: 80, expect: 'PASS', got: 'PASS' },
    { id: 'T3', name: 'R2 fails at 95 %', rule: 'R2', value: 95, expect: 'FAIL', got: 'PASS' },
  ],
  changes: [],
};
const page = (shown: Draft) =>
  render(Page, {
    props: { data: { draft: shown, user: undefined, chats: [] }, params: { packId: shown.packId } },
  });

describe("Pack Studio's draft workspace", () => {
  it('shows the rules, with a band rule read from its bands and opening its editor', () => {
    const { getByRole, getByText, queryByRole } = page(draft);
    expect(getByRole('heading', { level: 1, name: 'Core' })).toBeTruthy();
    expect(getByText('Draft from version 1.0.0')).toBeTruthy();
    expect(getByRole('row', { name: /^R2/ }).textContent).toContain(
      'Up to 85 %: PASS; above: FAIL',
    );
    expect(getByRole('row', { name: /^R5/ }).textContent).toContain('On or before the run date');
    expect(getByRole('row', { name: /^R6/ }).textContent).toContain('—');
    expect(getByRole('link', { name: 'R2' }).getAttribute('href')).toBe('/studio/core/rules/R2');
    expect(queryByRole('link', { name: 'R5' })).toBeNull();
  });

  it('keeps the tests in view, each with the verdict it got and whether it passes', () => {
    const { getByRole } = page(draft);
    const panel = getByRole('complementary', { name: 'Tests' });
    expect(panel.textContent).toContain('1 of 2 tests pass');
    expect(panel.textContent).toContain('R2 fails at 95 %');
    expect(panel.textContent).toMatch(/Fails: expected Fail, got\s+Pass/);
    expect(panel.textContent).toMatch(/Passes: expected Pass, got\s+Pass/);
  });

  it('lists the tests on their tab, and says there are no changes yet', async () => {
    const { getByRole, getByText } = page(draft);
    expect(getByText('No changes yet.')).toBeTruthy();
    await fireEvent.click(getByRole('tab', { name: /^Tests/ }));
    expect(getByRole('row', { name: /^R2 passes at 80 %/ }).textContent).toContain('80 %');
  });
});
