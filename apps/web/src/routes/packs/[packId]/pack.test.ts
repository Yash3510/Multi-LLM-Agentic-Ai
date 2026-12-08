import { fireEvent, render } from '@testing-library/svelte';
import { describe, expect, it } from 'vitest';
import type { PackDetail } from '$lib/data';
import { formatHashShort } from '$lib/ui/format';
import Page from './+page.svelte';

const hash = '3f9a21c07be4d8152c6a0d9e4b7f13a8c5e2d6f9a1b4c7e0d3f6a9b2c5e8d1f4';
const detail: PackDetail = {
  id: 'core',
  title: 'Core',
  kind: 'cross-sector',
  version: '1.0.0',
  tier: 1,
  signatures: { author: '4CE', approver: 'Asha Rao' },
  tests: { passed: 24, failed: [] },
  active: true,
  dependencies: [],
  vocabulary: { subject: { one: 'Case', many: 'Cases' } },
  locales: ['en', 'hi'],
  profile: 'Small',
  hash,
  rules: [
    {
      id: 'R2',
      parameter: 'Ratio',
      limits: 'Up to 85 %',
      clause: '2.1',
      effective: '2026-10-01',
      lastFired: '2026-12-01T08:00:00.000Z',
    },
  ],
  calculators: [],
  versions: [{ version: '1.0.0', hash, signers: ['4CE', 'Asha Rao'], ledger: 1001 }],
};
const page = (shown: PackDetail) =>
  render(Page, {
    props: { data: { pack: shown, user: undefined, chats: [] }, params: { packId: shown.id } },
  });

describe('the pack detail', () => {
  it('shows the header, and the rules with the pack, version and hash', () => {
    const { getByRole, getByText } = page(detail);
    expect(getByRole('heading', { level: 1, name: 'Core' })).toBeTruthy();
    const header = {
      Version: '1.0.0',
      'Risk tier': 'Tier 1',
      Locales: 'en, hi',
      'Minimum profile': 'Small',
    };
    for (const [label, value] of Object.entries(header))
      expect(getByText(label, { selector: 'dt' }).nextElementSibling?.textContent).toBe(value);
    const rule = getByRole('row', { name: /^R2/ });
    for (const part of ['Ratio', 'Up to 85 %', '2.1', 'Core@1.0.0', formatHashShort(hash)])
      expect(rule.textContent).toContain(part);
  });

  it('shows each tab, and says when one has nothing in it', async () => {
    const { getByRole, getByText } = page(detail);
    await fireEvent.click(getByRole('tab', { name: /^Vocabulary/ }));
    const subject = getByRole('row', { name: /^Subject/ });
    expect(subject.textContent).toContain('Case');
    expect(subject.textContent).toContain('Cases');
    await fireEvent.click(getByRole('tab', { name: /^Calculators/ }));
    expect(getByText('This pack has no calculators.')).toBeTruthy();
    await fireEvent.click(getByRole('tab', { name: /^Tests/ }));
    expect(getByText(/24 passed/)).toBeTruthy();
    await fireEvent.click(getByRole('tab', { name: /^Versions/ }));
    const version = getByRole('row', { name: /^1\.0\.0/ });
    expect(version.textContent).toContain('4CE, Asha Rao');
    expect(version.textContent).toContain('1001');
  });
});
