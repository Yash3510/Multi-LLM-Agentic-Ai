import { fireEvent, render } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { data, FieldError, type Draft } from '$lib/data';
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
  ],
  tests: [
    { id: 'T1', name: 'R2 passes at 80 %', rule: 'R2', value: 80, expect: 'PASS', got: 'PASS' },
    { id: 'T3', name: 'R2 fails at 95 %', rule: 'R2', value: 95, expect: 'FAIL', got: 'FAIL' },
  ],
  changes: [],
};
const page = (shown: Draft) =>
  render(Page, {
    props: {
      data: { draft: shown, ruleId: 'R2', user: undefined, chats: [] },
      params: { packId: 'core', ruleId: 'R2' },
    },
  });

describe('the rule editor', () => {
  afterEach(() => vi.restoreAllMocks());

  it('shows the rule and each band, with its verdict, clause and disposition', () => {
    const { getByRole } = page(draft);
    expect(getByRole('heading', { level: 1, name: 'R2 · Ratio' })).toBeTruthy();
    expect(getByRole('textbox', { name: "Band 1's limit (%)" })).toHaveProperty('value', '85');
    const bands = getByRole('list', { name: 'Bands' }).textContent;
    for (const part of ['Pass', 'clause 2.1 · ACCEPT', 'Above the band before', 'Fail'])
      expect(bands).toContain(part);
  });

  it("applies a band's limit, then shows its tests and the change", async () => {
    const raised: Draft = {
      ...draft,
      rules: [
        {
          ...draft.rules[0],
          bands: [
            { upTo: 90, verdict: 'PASS', clause: '2.1', disposition: 'ACCEPT' },
            { verdict: 'FAIL', clause: '2.1' },
          ],
        },
      ],
      changes: [{ rule: 'R2', what: "Band 1's limit", before: '85 %', after: '90 %' }],
    };
    const applied = vi.spyOn(data, 'setBandLimit').mockResolvedValue(raised);
    const { findByText, getByRole } = page(draft);
    await fireEvent.input(getByRole('textbox', { name: "Band 1's limit (%)" }), {
      target: { value: '90' },
    });
    await fireEvent.click(getByRole('button', { name: "Apply band 1's limit" }));
    expect(applied).toHaveBeenCalledWith('core', 'R2', 0, 90);
    expect(await findByText('90 %')).toBeTruthy();
    const tests = getByRole('complementary', { name: 'Tests of R2' }).textContent;
    expect(tests).toContain('2 of 2 tests pass');
    expect(tests).toMatch(/Passes: expected Fail, got\s+Fail/);
  });

  it('says why a limit is refused, on its field', async () => {
    vi.spyOn(data, 'setBandLimit').mockRejectedValue(
      new FieldError('upTo', "A limit must be below the next band's, 45 s."),
    );
    const { findByText, getByRole } = page(draft);
    await fireEvent.input(getByRole('textbox', { name: "Band 1's limit (%)" }), {
      target: { value: '50' },
    });
    await fireEvent.click(getByRole('button', { name: "Apply band 1's limit" }));
    expect(await findByText("A limit must be below the next band's, 45 s.")).toBeTruthy();
    expect(getByRole('textbox', { name: "Band 1's limit (%)" }).getAttribute('aria-invalid')).toBe(
      'true',
    );
  });
});
